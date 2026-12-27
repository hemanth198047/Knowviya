# Reusable UI (`frontend/src`)

| Component | Purpose |
|---|---|
| `components/ui.tsx` | `IconButton`, `ErrorText`, `Brand`, `Empty`, `Meter` |
| `components/Shell.tsx` | Navigation rail (bottom bar on phones) for non-reader screens |
| `components/BookCover.tsx` | Document drawn as a book |
| `theme.ts` | Shared light, sepia and dark theme |
| `api.ts` | Requests, errors, streamed answers |
| `tutor/Answer.tsx` | Model Markdown with citation buttons |
| `tutor/Diagram.tsx` | Mermaid rendering |
| `tutor/QuizCard.tsx` | Quiz and result |
| `reader/PdfView.tsx`, `reader/TextView.tsx` | Document viewers |
| `reader/SelectionMenu.tsx` | Actions on selected text |
| `styles.css` | Design tokens (`:root`), light, sepia, dark |

Avoid generic class names; pdf.js ships global styles.
