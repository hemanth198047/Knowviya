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
| D8 | Mastery derived on read from first attempts only | No stale state; repeated quizzes cannot inflate it | Stored score updated per attempt | Query grows with history |
| D9 | `fsrs` library for scheduling | Maintained, MIT | Own algorithm | None |
| D10 | Concepts extracted one section (~6000 characters) at a time, on request | Token budget, small local models | Whole document on upload | User clicks to read further |
| D11 | Visual language: study desk. Indigo binding for navigation, book covers for documents, highlighter yellow for marks and brand, Literata headings with Figtree UI | Owner found the first UI plain | Component library restyle | Tokens live at the top of `styles.css` |
| D12 | OCR with the optional Tesseract program; scanned pages are rebuilt as image plus invisible text in a second PDF | Viewer, highlights and citations work unchanged; original kept; no new Python packages | PaddleOCR (heavy); storing word boxes and drawing a custom text layer | Extra disk space; word boxes are slightly narrow |
