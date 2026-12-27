import type { Selection } from "../types";
import { codePoints } from "./text";

export type Picked = { selection: Selection; anchor: DOMRect };

const elementOf = (node: Node) => (node instanceof Element ? node : node.parentElement);
const clamp = (n: number) => Math.min(1, Math.max(0, n));

/** Turns the browser selection inside `root` into a saveable anchor. */
export function readSelection(root: HTMLElement): Picked | null {
  const current = window.getSelection();
  if (!current || current.isCollapsed || !current.rangeCount) return null;
  const range = current.getRangeAt(0);
  const quote = current.toString().replace(/\s+/g, " ").trim().slice(0, 4000);
  const startEl = elementOf(range.startContainer);
  if (!quote || !startEl || !root.contains(startEl)) return null;
  const anchor = range.getBoundingClientRect();

  const block = startEl.closest<HTMLElement>("[data-idx]");
  if (block) {
    const before = document.createRange();
    before.selectNodeContents(block);
    before.setEnd(range.startContainer, range.startOffset);
    const start = codePoints(before.toString());
    let end = codePoints(block.textContent ?? "");
    if (block.contains(range.endContainer)) {
      before.setEnd(range.endContainer, range.endOffset);
      end = codePoints(before.toString());
    }
    if (end <= start) return null;
    return {
      anchor,
      selection: { page: 1, quote, block_idx: Number(block.dataset.idx), start, end, rects: [] },
    };
  }

  const pageEl = startEl.closest<HTMLElement>("[data-page]");
  if (!pageEl) return null;
  const pages = [...root.querySelectorAll<HTMLElement>("[data-page]")].map((el) => ({
    number: Number(el.dataset.page),
    box: el.getBoundingClientRect(),
  }));
  const rects = [...range.getClientRects()]
    .filter((r) => r.width > 1 && r.height > 1)
    .flatMap((r) => {
      const page = pages.find((p) => r.top + r.height / 2 >= p.box.top && r.top + r.height / 2 <= p.box.bottom);
      // the range also reports whole containers; keep line-sized boxes only
      if (!page || r.height > page.box.height / 8) return [];
      const { box } = page;
      return [
        {
          page: page.number,
          x: clamp((r.left - box.left) / box.width),
          y: clamp((r.top - box.top) / box.height),
          w: clamp(r.width / box.width),
          h: clamp(r.height / box.height),
        },
      ];
    })
    .slice(0, 200);
  return {
    anchor,
    selection: { page: Number(pageEl.dataset.page), quote, block_idx: null, start: null, end: null, rects },
  };
}
