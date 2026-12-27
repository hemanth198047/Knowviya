import type { Message } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function send(path: string, method: string, body?: unknown): Promise<Response> {
  const headers: Record<string, string> = { "X-Knowviya": "1" };
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check that it is running.");
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail;
    const message = Array.isArray(detail)
      ? detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(". ")
      : (detail ?? "Something went wrong.");
    throw new ApiError(response.status, message);
  }
  return response;
}

export async function api<T = void>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await send(path, method, body);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Reads the server-sent events of an explanation; resolves with the saved message. */
export async function ask(highlightId: number, body: unknown, onText: (soFar: string) => void): Promise<Message> {
  const response = await send(`/highlights/${highlightId}/ask`, "POST", body);
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let text = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) throw new ApiError(0, "The answer was cut off. Try again.");
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop()!;
    for (const block of events) {
      const [head, data] = block.split("\n");
      const payload = JSON.parse(data.slice("data: ".length));
      if (head === "event: delta") onText((text += payload.text));
      else if (head === "event: error") throw new ApiError(503, payload.message);
      else if (head === "event: done") return payload as Message;
    }
  }
}
