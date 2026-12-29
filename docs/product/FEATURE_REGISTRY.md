# Features

Status: Planned, Implemented, Tested (automated), Verified (checked with real inputs/model), Blocked, Deferred.
AI features are at most **Tested** until run against a real model.

| ID | Feature | Status | Where |
|---|---|---|---|
| AUTH-001 | Register, sign in, sign out | Tested | routes/auth.py |
| DOC-001 | PDF upload and extraction | Tested | parsing.py, routes/documents.py |
| DOC-002 | DOCX parsing | Tested (API only) | parsing.py |
| DOC-003 | TXT | Tested | parsing.py |
| READ-001 | PDF original layout, reflow for DOCX/TXT, zoom, contents, search, resume page | Tested in part (zoom, search, resume have no automated test) | frontend/src/reader |
| READ-002 | Text selection and persistent highlights | Tested | reader/selection.ts |
| AI-001 | Contextual explanation, modes, streaming, cache | Tested with stub | routes/tutor.py |
| AI-002 | Source citations | Tested with stub | ai/tutor.py |
| AI-003 | Follow-up questions | Tested with stub | routes/tutor.py |
| AI-004 | Local AI (Ollama), OpenAI-compatible | Implemented; real server never run | ai/providers.py |
| VIS-001 | Mermaid diagrams | Tested with stub | tutor/Diagram.tsx |
| TEST-001 | Multiple-choice quiz, grading, saved results | Tested with stub | routes/quizzes.py |
| NOTE-001 | Notes | Tested | routes/notes.py |
| MAST-001 | Mastery estimate from first-time answers, confidence kept separate | Tested | mastery.py |
| MAST-002 | Concept extraction, prerequisites, concept map (per document) | Tested with stub | routes/learning.py, learning/ |
| TEST-002 | Practice difficulty follows estimate; misconception note; reteach | Tested with stub | routes/learning.py, tutor/QuizCard.tsx |
| CARD-001 | Flashcards (concept, missed question, manual) with FSRS review | Tested | routes/learning.py, learning/Review.tsx |
| STAT-001 | Progress summary and study-next list | Tested | learning/Progress.tsx |
| DOC-004 | OCR for scanned PDF pages and PNG/JPEG/TIFF/WebP (optional Tesseract) | Tested on generated pages only | ocr.py |
| DOC-005 | Markdown, code, CSV/TSV, HTML files, PPTX, XLSX, EPUB as reflowed text | Tested on small generated samples | formats.py |
| Phase 3-6 | See MASTER_REQUIREMENTS sections 58-61 | Planned | |
