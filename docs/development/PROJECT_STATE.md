# Project state

- Phase: 2 built (after 0 and 1). Waiting on a real-model check.
- Branch: `main` (owner's instruction: push each phase directly).
- Working: Phase 1 features plus concepts, prerequisites, mastery estimate, adaptive practice, flashcards, progress.
- Tests (2026-12-27): 17 passed on SQLite; 16 on PostgreSQL 16 (the SQLite upgrade test excluded); frontend builds;
  browser walkthrough passed. AI answered by a test stub.
- Blocker: no real model in the build environment.
- Requirements: Python 3.11+, Node 20.19+, Ollama.
