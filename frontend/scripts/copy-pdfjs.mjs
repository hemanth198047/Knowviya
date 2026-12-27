// Fonts, character maps and decoders pdf.js loads at run time.
import { cpSync } from "node:fs";

for (const dir of ["cmaps", "standard_fonts", "wasm"]) {
  cpSync(`node_modules/pdfjs-dist/${dir}`, `public/pdfjs/${dir}`, { recursive: true });
}
