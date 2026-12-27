# Next action

**AI-VERIFY (owner):** run with Ollama on the RTX 3060. Check explanation accuracy and citations, quiz correctness,
diagram parse rate, concept and prerequisite quality, and latency. Record results in KNOWN_ISSUES.md.
Tune prompts in `backend/app/ai/tutor.py` from what fails.

**Then PHASE3-1: OCR for scanned PDFs and images** (requirements 11-12, 58). Files: `app/parsing.py`,
`routes/documents.py`. Candidate: Tesseract (check licence and Windows install). Accept: a scanned page can be
highlighted and cited. Verify: `pytest` and `python -m tests.e2e`.
