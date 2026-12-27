export const squash = (text: string) => text.replace(/\s+|-\s*/g, "").toLowerCase();
/** Offsets are exchanged in code points so they agree with the server. */
export const codePoints = (text: string) => Array.from(text).length;
export const sliceByCodePoints = (text: string, start: number, end?: number) =>
  Array.from(text).slice(start, end).join("");
