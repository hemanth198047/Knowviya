# Known issues and limits

- No run against a real model yet: explanation, quiz and diagram quality and speed are unmeasured.
- OCR needs Tesseract installed. Tested on clean generated pages only, not real scans, photos, handwriting or
  non-English text. Recognition mistakes are not flagged.
- On OCR pages a highlight box stops about one letter short of the last word on a line (Tesseract's text layer).
- Scans are not deskewed or cleaned first. Image files over 40 megapixels are refused.
- Multi-column PDFs may extract in the wrong reading order; tables and equations extract as plain text.
- DOCX shows as reflowed text; images, footnotes and headers are not shown.
- A DOCX/TXT selection across paragraphs is marked only in the first; a PDF selection across pages is filed under the first.
- PDF has no reflow mode, so on phones it needs zooming.
- No thumbnails, rotation, bookmarks, read-aloud or double-page view.
- No password reset, email verification, account deletion or data export.
- No malware scanning; parsing runs in the server process without a sandbox. Do not open to untrusted public uploads.
- Rate limits are per process. Login limit is per address and email.
- Keyword retrieval only; no embeddings.
- Accessibility has not been audited against WCAG 2.2 AA.
- Before commercial use: repository is public under MIT; psycopg is LGPL-3.0.
- Concepts and the concept map are per document; no cross-document graph. Concepts cannot be edited or deleted one by one.
- Prerequisites are the model's suggestion and are not checked.
- Flashcard reviews do not feed the mastery estimate. No retention trends, reading time or weekly charts yet.
- Mastery thresholds (`mastery.py`) are chosen by judgement, not evaluated.
- "Try again" on a quiz is for practice; it does not change the estimate.
