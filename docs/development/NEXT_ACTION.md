# Next action

**AI-VERIFY (owner):** run with Ollama on the RTX 3060. Check explanation accuracy and citations, quiz correctness,
diagram parse rate, concept and prerequisite quality, and latency. Record results in KNOWN_ISSUES.md.
Tune prompts in `backend/app/ai/tutor.py` from what fails.

**PHASE3 remaining** (requirement 58): image-region selection (mark a figure or table on a page; needs a
vision-capable model, so choose it with the owner first), then a parser plugin interface around `formats.py`.
Also try OCR and the new formats on the owner's own files and fix what fails.
