export type User = { id: number; email: string; name: string };
export type Doc = {
  id: number;
  title: string;
  format: "pdf" | "docx" | "txt";
  size: number;
  status: "processing" | "ready" | "failed";
  error: string | null;
  page_count: number;
  last_page: number;
  duplicate?: boolean;
};
export type Block = { idx: number; page: number; kind: "heading" | "paragraph"; level: number; text: string };
export type Rect = { page: number; x: number; y: number; w: number; h: number };
export type Selection = {
  page: number;
  quote: string;
  block_idx: number | null;
  start: number | null;
  end: number | null;
  rects: Rect[];
};
export type Highlight = Selection & { id: number; difficult: boolean };
export type Citation = { id: string; page: number; block_idx: number; snippet: string };
export type Message = {
  id: number;
  role: "user" | "assistant";
  kind: string;
  content: string;
  citations: Citation[];
  model: string | null;
};
export type QuizResult = {
  score: number;
  total: number;
  results: { chosen: number; answer: number; correct: boolean; explanation: string; page: number; block_idx: number }[];
};
export type Quiz = {
  id: number;
  highlight_id: number | null;
  questions: { prompt: string; options: string[] }[];
  last_attempt: QuizResult | null;
};
export type Note = { id: number; body: string; highlight_id: number | null; updated_at: string };
export type AIStatus = { ready: boolean; problem: string | null; model: string | null; local: boolean };
/** Where the reader should scroll to; `key` makes repeated jumps to the same place work. */
export type Jump = { page: number; block_idx?: number; snippet?: string; key: number };
