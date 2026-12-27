import * as Tabs from "@radix-ui/react-tabs";
import { Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api } from "../api";
import { ErrorText, IconButton } from "../components/ui";
import type { Block, Highlight, Jump, Note } from "../types";

type Props = {
  documentId: number;
  blocks: Block[];
  highlights: Highlight[];
  activeId: number | null;
  onJump: (to: Omit<Jump, "key">) => void;
  onOpen: (id: number) => void;
  notes: Note[];
  onNotes: (notes: Note[]) => void;
  tab: string;
  onTab: (tab: string) => void;
};

export default function Sidebar(props: Props) {
  const { documentId, blocks, highlights, activeId, onJump, onOpen, notes, onNotes, tab, onTab } = props;
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const headings = blocks.filter((b) => b.kind === "heading");
  const found = query.length > 1 ? blocks.filter((b) => b.text.toLowerCase().includes(query.toLowerCase())) : [];
  const goTo = (b: Block) => onJump({ page: b.page, block_idx: b.idx, snippet: b.text });

  async function addNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = String(new FormData(form).get("body")).trim();
    if (!body) return;
    try {
      const note = await api<Note>(`/documents/${documentId}/notes`, "POST", { body, highlight_id: activeId });
      onNotes([note, ...notes]);
      form.reset();
      setError("");
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function removeNote(id: number) {
    try {
      await api(`/notes/${id}`, "DELETE");
      onNotes(notes.filter((n) => n.id !== id));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <Tabs.Root className="doc-panel" value={tab} onValueChange={onTab}>
      <Tabs.List className="tabs" aria-label="Document panels">
        <Tabs.Trigger value="contents">Contents</Tabs.Trigger>
        <Tabs.Trigger value="marks">Highlights</Tabs.Trigger>
        <Tabs.Trigger value="notes">Notes</Tabs.Trigger>
      </Tabs.List>
      <Tabs.Content value="contents">
        <input
          type="search"
          placeholder="Search this document"
          aria-label="Search this document"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <ul className="list">
          {(query.length > 1 ? found.slice(0, 50) : headings).map((b) => (
            <li key={b.idx}>
              <button type="button" onClick={() => goTo(b)}>
                {b.text.slice(0, 90)}
              </button>
            </li>
          ))}
        </ul>
        {query.length > 1 && !found.length && <p className="muted">No matches.</p>}
        {query.length < 2 && !headings.length && <p className="muted">This document has no headings.</p>}
      </Tabs.Content>
      <Tabs.Content value="marks">
        {!highlights.length && <p className="muted">Select text in the document to make your first highlight.</p>}
        <ul className="list">
          {highlights.map((h) => (
            <li key={h.id}>
              <button
                type="button"
                className={h.id === activeId ? "current" : ""}
                onClick={() => {
                  onJump({ page: h.page, block_idx: h.block_idx ?? undefined, snippet: h.quote });
                  onOpen(h.id);
                }}
              >
                <mark>{h.quote.slice(0, 110)}</mark>
                {h.difficult && <small className="error">Marked difficult</small>}
              </button>
            </li>
          ))}
        </ul>
      </Tabs.Content>
      <Tabs.Content value="notes">
        <form onSubmit={addNote} className="stack">
          <textarea name="body" rows={4} maxLength={20000} aria-label="New note" placeholder="Write a note" />
          {activeId && <small className="muted">Will be linked to the selected highlight.</small>}
          <button className="primary">Save note</button>
        </form>
        <ErrorText>{error}</ErrorText>
        <ul className="notes">
          {notes.map((n) => (
            <li key={n.id}>
              <p>{n.body}</p>
              <div className="row">
                {n.highlight_id && highlights.some((h) => h.id === n.highlight_id) && (
                  <button type="button" className="link" onClick={() => onOpen(n.highlight_id!)}>
                    Show highlight
                  </button>
                )}
                <span className="grow" />
                <IconButton label="Delete note" onClick={() => removeNote(n.id)}>
                  <Trash2 size={15} />
                </IconButton>
              </div>
            </li>
          ))}
        </ul>
      </Tabs.Content>
    </Tabs.Root>
  );
}
