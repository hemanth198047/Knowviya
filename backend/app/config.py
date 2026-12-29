from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KNOWVIYA_", env_file=ROOT / ".env", extra="ignore")

    app_name: str = "Knowviya"
    data_dir: Path = ROOT / "data"
    database_url: str = ""
    max_upload_mb: int = 50
    max_pdf_pages: int = 2000
    session_days: int = 14
    tesseract_cmd: str = "tesseract"  # optional; used to read scanned pages and images
    ocr_languages: str = "eng"  # Tesseract codes joined by +, for example eng+hin
    max_ocr_pages: int = 300
    cookie_secure: bool = False  # set true behind HTTPS

    ai_provider: str = "ollama"  # ollama | openai_compatible
    ai_base_url: str = "http://127.0.0.1:11434"
    ai_model: str = "qwen2.5:7b-instruct"
    ai_api_key: str = ""
    allow_remote_ai: bool = False
    ai_timeout_seconds: float = 180
    ai_context_tokens: int = 8192

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{(self.data_dir / 'knowviya.db').as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
