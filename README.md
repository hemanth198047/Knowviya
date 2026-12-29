# Knowviya

Read a document, mark what you don't understand, and get it explained, drawn and quizzed, with links back to the source.
"Knowviya" is a working name.

## Run (Windows PowerShell)

Needs Python 3.11+, Node 20.19+ and [Ollama](https://ollama.com/download).

```powershell
ollama pull qwen2.5:7b-instruct

cd frontend
npm ci
npm run build

cd ..\backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

Open http://127.0.0.1:8000. On Linux or macOS use `.venv/bin/` instead of `.venv\Scripts\`.

Opens PDF, Word, PowerPoint, Excel, EPUB, Markdown, HTML, CSV, plain text, source code and images of pages.
Everything except PDF and images is shown as reflowed text.

To highlight scanned PDFs and photos of pages, also install Tesseract (free, Apache-2.0): on Windows use the
[UB Mannheim installer](https://github.com/UB-Mannheim/tesseract/wiki), on Linux `apt install tesseract-ocr`.
Pick any extra languages during setup and list them in `KNOWVIYA_OCR_LANGUAGES`. Without it everything else works.

The default model is a starting point sized for a 12 GB GPU; it has not been benchmarked. To change it or other
settings, copy `.env.example` to `.env`.

## Develop

Run the backend with `--reload`, and `npm run dev` in `frontend/` (http://127.0.0.1:5173, proxies `/api`).

```bash
cd backend
pip install -r requirements-dev.txt
pytest                                   # API and parsing tests (test-only AI stand-in)
TEST_DATABASE_URL=postgresql+psycopg://... pytest   # same tests on PostgreSQL; empties that database
pip install playwright && playwright install chromium
python -m tests.e2e                      # browser walkthrough; build the frontend first
alembic revision --autogenerate -m "..." # after changing app/models.py
```

Only point `TEST_DATABASE_URL` at a throwaway database.

Project records are in `docs/`; start with `docs/development/PROJECT_STATE.md`.
