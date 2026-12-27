import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Citation, Jump } from "../types";
import Diagram from "./Diagram";

type Props = { content: string; citations: Citation[]; onJump: (to: Omit<Jump, "key">) => void };

export default function Answer({ content, citations, onJump }: Props) {
  const linked = content.replace(/\[(S\d+)\]/g, "[$1](#cite-$1)");
  return (
    <div className="answer">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        // model output never loads images or external links: both could be invented or leak data
        disallowedElements={["img"]}
        components={{
          a: ({ href, children }) => {
            const cited = citations.find((c) => href === `#cite-${c.id}`);
            if (!cited) return <span>{children}</span>;
            return (
              <button
                type="button"
                className="cite"
                title={cited.snippet}
                onClick={() => onJump({ page: cited.page, block_idx: cited.block_idx, snippet: cited.snippet })}
              >
                {cited.id}
              </button>
            );
          },
          code: ({ className, children }) =>
            className === "language-mermaid" ? (
              <Diagram source={String(children)} />
            ) : (
              <code className={className}>{children}</code>
            ),
          pre: ({ children }) => <div className="code">{children}</div>,
        }}
      >
        {linked}
      </ReactMarkdown>
      {citations.length > 0 && (
        <ul className="sources" aria-label="Sources">
          {citations.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => onJump({ page: c.page, block_idx: c.block_idx, snippet: c.snippet })}
              >
                <b>{c.id}</b> page {c.page}: “{c.snippet.slice(0, 80)}…”
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
