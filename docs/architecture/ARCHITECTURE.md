# Architecture

Browser (React, pdf.js) -> FastAPI (one process) -> SQLite or PostgreSQL, files in `data/`, local AI server.

| Module (`backend/app`) | Does |
|---|---|
| `security.py`, `routes/auth.py` | Accounts, sessions, rate limits, ownership check (`owned`) |
| `parsing.py` | Content-based format detection; PDF/DOCX/TXT to blocks |
| `formats.py` | Markdown, code, CSV, HTML, PPTX, XLSX, EPUB to blocks |
| `ocr.py` | Scanned pages and images to searchable PDF and blocks (Tesseract) |
| `routes/documents.py` | Upload, dedupe, background processing, file access, deletion |
| `retrieval.py` | Selected block, neighbours and BM25 matches (max 7 passages) |
| `ai/providers.py` | Ollama and OpenAI-compatible chat |
| `ai/tutor.py` | Prompts, validated JSON for quizzes and diagrams, citation checking |
| `routes/tutor.py` | Highlights, streamed explanations (SSE), cache, diagrams |
| `routes/quizzes.py`, `routes/notes.py` | Server-side grading, notes |
| `mastery.py` | Mastery states from first-attempt evidence (recency and difficulty weighted) |
| `routes/learning.py` | Concepts, prerequisites, practice, FSRS flashcards, progress |

## Data
`concepts` n-n via `prerequisites`; `cards` 1-n `reviews`. Mastery is computed on read, never stored.
`users` 1-n `documents` 1-n `blocks`; `highlights` 1-n `messages`; `quizzes` 1-n `attempts`; `notes`.
Schema source: `app/models.py` and `migrations/`. Every user-owned row is reached through an ownership check.

## Security model
Uploaded text goes to the model inside a delimited data block. Model output renders as Markdown without raw HTML,
images or links; Mermaid runs in strict mode under a CSP. Quiz answers stay on the server until an attempt.
Prompt-injection defences reduce risk and cannot remove it; the model has no tools, so it can only produce text.

API reference: `/api/docs` (generated).
