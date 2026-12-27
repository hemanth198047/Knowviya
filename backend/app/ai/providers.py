"""Provider-independent chat interface. Add a provider by implementing `stream`, `complete`, `status`."""

import json
from collections.abc import Iterator
from urllib.parse import urlparse

import httpx

from ..config import Settings, get_settings

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}


class AIError(RuntimeError):
    pass


class Provider:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.model = settings.ai_model
        self.local = (urlparse(settings.ai_base_url).hostname or "") in LOCAL_HOSTS

    def _client(self) -> httpx.Client:
        if not self.local and not self.settings.allow_remote_ai:
            raise AIError(
                "The AI server is not on this computer. Set KNOWVIYA_ALLOW_REMOTE_AI=true to allow sending "
                "document passages to it."
            )
        headers = {"Authorization": f"Bearer {self.settings.ai_api_key}"} if self.settings.ai_api_key else {}
        # trust_env=False keeps local requests away from system proxies
        return httpx.Client(
            base_url=self.settings.ai_base_url.rstrip("/"),
            headers=headers,
            timeout=self.settings.ai_timeout_seconds,
            trust_env=not self.local,
        )

    def _lines(self, path: str, body: dict) -> Iterator[str]:
        try:
            with self._client() as client, client.stream("POST", path, json=body) as response:
                if response.status_code >= 400:
                    response.read()
                    raise AIError(f"The AI server returned {response.status_code}: {response.text[:200]}")
                yield from response.iter_lines()
        except httpx.HTTPError as exc:
            raise AIError(f"Cannot reach the AI server at {self.settings.ai_base_url}.") from exc

    def complete(self, messages: list[dict], schema: dict | None = None) -> str:
        return "".join(self.stream(messages, schema))


class Ollama(Provider):
    def stream(self, messages, schema=None):
        body = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {"num_ctx": self.settings.ai_context_tokens, "temperature": 0.3},
        }
        if schema:
            body["format"] = schema
        for line in self._lines("/api/chat", body):
            if not line:
                continue
            data = json.loads(line)
            if "error" in data:
                raise AIError(str(data["error"])[:200])
            yield data.get("message", {}).get("content", "")

    def status(self) -> str | None:
        """None when ready, otherwise what the user should do."""
        try:
            with self._client() as client:
                names = [m["name"] for m in client.get("/api/tags", timeout=4).raise_for_status().json()["models"]]
        except AIError as exc:
            return str(exc)
        except (httpx.HTTPError, KeyError, ValueError):
            return f"Ollama is not running at {self.settings.ai_base_url}. Start it, then reload."
        if self.model not in names and f"{self.model}:latest" not in names:
            return f"The model is not installed. Run: ollama pull {self.model}"
        return None


class OpenAICompatible(Provider):
    def stream(self, messages, schema=None):
        body = {"model": self.model, "messages": messages, "stream": True, "temperature": 0.3}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
        for line in self._lines("/chat/completions", body):
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            choices = json.loads(line[5:]).get("choices") or [{}]
            yield choices[0].get("delta", {}).get("content") or ""

    def status(self) -> str | None:
        try:
            with self._client() as client:
                client.get("/models", timeout=4).raise_for_status()
        except AIError as exc:
            return str(exc)
        except httpx.HTTPError:
            return f"Cannot reach the AI server at {self.settings.ai_base_url}."
        return None


def get_provider() -> Provider:
    settings = get_settings()
    kinds = {"ollama": Ollama, "openai_compatible": OpenAICompatible}
    if settings.ai_provider not in kinds:
        raise AIError(f"Unknown AI provider '{settings.ai_provider}'.")
    return kinds[settings.ai_provider](settings)
