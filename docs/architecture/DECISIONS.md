# Decisions

| # | Decision | Reason | Alternatives | Consequence |
|---|---|---|---|---|
| D1 | One Python (FastAPI) modular monolith | Parsing and AI libraries are Python; one service to run | Spring Boot + FastAPI | Revisit only if a module needs separate scaling |
| D2 | SQLite by default, PostgreSQL by URL, Alembic for both | Zero setup on a Windows laptop | PostgreSQL only | No pgvector yet; keyword retrieval |
| D3 | BM25 retrieval (`rank-bm25`) | No embedding model needed; deterministic | pgvector, FAISS | Add embeddings behind `retrieval.py` later |
| D4 | pdfplumber + python-docx | Permissive licences | PyMuPDF (AGPL) | Weak on multi-column reading order |
| D5 | pdf.js shows the original file; highlights store page, quote and page-relative boxes | Originals are never modified, boxes stay valid | Editing PDFs | DOCX/TXT use block offsets instead |
| D6 | Ollama default; remote AI hosts refused unless `KNOWVIYA_ALLOW_REMOTE_AI=true` | Privacy, no paid dependency | Cloud API by default | Needs a local model for AI features |
| D7 | Opaque server sessions in HttpOnly cookie + required custom header | Revocable, simple CSRF defence | JWT | Session table lookup per request |
