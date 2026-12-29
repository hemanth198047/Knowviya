import { useEffect, useRef } from "react";
import type { Block, Highlight, Jump } from "../types";
import { codePoints, sliceByCodePoints } from "./text";

type Props = {
  blocks: Block[];
  highlights: Highlight[];
  activeId: number | null;
  onOpen: (id: number) => void;
  jump: Jump | null;
};

/** Splits a block's text into plain and highlighted runs. */
function runs(block: Block, highlights: Highlight[]) {
  const length = codePoints(block.text);
  const marks = highlights.filter((h) => h.block_idx === block.idx && h.start != null && h.end != null);
  const cuts = [...new Set([0, length, ...marks.flatMap((h) => [h.start!, Math.min(h.end!, length)])])].sort(
    (a, b) => a - b,
  );
  return cuts.slice(0, -1).map((from, i) => ({
    from,
    text: sliceByCodePoints(block.text, from, cuts[i + 1]),
    mark: marks.filter((h) => h.start! <= from && h.end! > from).at(-1),
  }));
}

export default function TextView({ blocks, highlights, activeId, onOpen, jump }: Props) {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (jump?.block_idx == null) return;
    const el = root.current?.querySelector<HTMLElement>(`[data-idx="${jump.block_idx}"]`);
    if (!el) return;
    el.scrollIntoView({ block: "center" });
    el.classList.add("flash");
    const timer = setTimeout(() => el.classList.remove("flash"), 2000);
    return () => clearTimeout(timer);
  }, [jump]);

  return (
    <article className="reflow" ref={root}>
      {blocks.map((block) => {
        const Tag =
          block.kind === "heading"
            ? block.level <= 1
              ? "h2"
              : "h3"
            : block.kind === "code" || block.kind === "table"
              ? "pre"
              : "p";
        return (
          <Tag key={block.idx} data-idx={block.idx}>
            {runs(block, highlights).map((run) =>
              run.mark ? (
                <mark
                  key={run.from}
                  className={run.mark.id === activeId ? "active" : ""}
                  onClick={() => window.getSelection()?.isCollapsed && onOpen(run.mark!.id)}
                >
                  {run.text}
                </mark>
              ) : (
                run.text
              ),
            )}
          </Tag>
        );
      })}
    </article>
  );
}
