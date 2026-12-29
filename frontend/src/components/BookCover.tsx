import type { Doc } from "../types";

export const FORMAT_NAMES = {
  pdf: "PDF",
  docx: "Word",
  txt: "Text",
  md: "Markdown",
  code: "Code",
  csv: "Table",
  html: "Web page",
  pptx: "Slides",
  xlsx: "Spreadsheet",
  epub: "Ebook",
  png: "Image",
  jpg: "Image",
  tiff: "Image",
  webp: "Image",
};
const CLOTHS = 6;

/** A document drawn as a clothbound book; the cloth colour is stable for a given title. */
export default function BookCover({ doc }: { doc: Doc }) {
  const cloth = [...doc.title].reduce((sum, c) => sum + c.charCodeAt(0), 0) % CLOTHS;
  return (
    <span className={`cover cloth-${cloth}`} aria-hidden>
      <span className="cover-title">{doc.title}</span>
      <span className="cover-format">{FORMAT_NAMES[doc.format]}</span>
    </span>
  );
}
