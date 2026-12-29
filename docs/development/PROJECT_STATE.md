# Project state

- Phase: 3 in progress (0-2 built). Real-model check still outstanding.
- Branch: `main` (owner's instruction: push each phase directly).
- Working: Phase 1 features plus concepts, prerequisites, mastery estimate, adaptive practice, flashcards, progress.
- Tests (2026-12-27): 17 passed on SQLite; 16 on PostgreSQL 16 (the SQLite upgrade test excluded); frontend builds;
  browser walkthrough passed. AI answered by a test stub.
- UI redesigned (D11) after owner feedback; checked by screenshot on desktop, phone and dark. Fixed: multi-file upload.
- Phase 3 so far (2026-12-29): OCR (optional Tesseract) and more formats. 35 tests and browser walkthrough pass on
  SQLite; PostgreSQL not re-run since Phase 2.
- Blocker: no real model in the build environment.
- Requirements: Python 3.11+, Node 20.19+, Ollama.
