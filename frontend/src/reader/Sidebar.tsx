import * as Tabs from "@radix-ui/react-tabs";
import { Highlighter, Lightbulb, ListTree, NotebookPen, Search, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api } from "../api";
import { Empty, ErrorText, IconButton, Meter } from "../components/ui";
import { StateBadge } from "../learning/state";
import type { Block, Concept, Highlight, Jump, Note } from "../types";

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
  concepts: Concept[];
  conceptId: number | null;
  onConcept: (id: number) => void;
  onExtract: () => void;
  extracting: boolean;
  readTo: number;
  moreToRead: boolean;
  extractError: string;
};

export default function Sidebar(props: Props) {
  const { documentId, blocks, highlights, activeId, onJump, onOpen, notes, onNotes, tab, onTab } = props;
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [cardMessage, setCardMessage] = useState("");
  const { concepts, conceptId, onConcept, onExtract, extracting, readTo, moreToRead, extractError } = props;

  async function addCard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    try {
      await api(`/documents/${documentId}/cards`, "POST", Object.fromEntries(new FormData(form)));
      form.reset();
      setCardMessage("Flashcard saved.");
    } catch (e) {
      setCardMessage((e as Error).message);
    }
  }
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
        <Tabs.Trigger value="contents">
          <ListTree size={17} aria-hidden /> Contents
        </Tabs.Trigger>
        <Tabs.Trigger value="concepts">
          <Lightbulb size={17} aria-hidden /> Concepts
        </Tabs.Trigger>
        <Tabs.Trigger value="marks">
          <Highlighter size={17} aria-hidden /> Marks
        </Tabs.Trigger>
        <Tabs.Trigger value="notes">
          <NotebookPen size={17} aria-hidden /> Notes
        </Tabs.Trigger>
      </Tabs.List>
      <Tabs.Content value="contents">
        <div className="search">
          <Search size={15} aria-hidden />
          <input
            type="search"
            placeholder="Search this document"
            aria-label="Search this document"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <ul className="list">
          {(query.length > 1 ? found.slice(0, 50) : headings).map((b) => (
            <li key={b.idx}>
              <button type="button" onClick={() => goTo(b)}>
                {b.text.slice(0, 90)}
                {(blocks.at(-1)?.page ?? 1) > 1 && <span className="page-ref">{b.page}</span>}
              </button>
            </li>
          ))}
        </ul>
        {query.length > 1 && !found.length && <p className="muted">No matches.</p>}
        {query.length < 2 && !headings.length && <p className="muted">This document has no headings.</p>}
      </Tabs.Content>
      <Tabs.Content value="concepts">
        {!concepts.length && (
          <Empty icon={<Lightbulb size={22} />} title="No concepts yet">
            <span className="muted">Find the ideas this document teaches, then practise them.</span>
          </Empty>
        )}
        <ul className="list concept-list">
          {concepts.map((c) => (
            <li key={c.id}>
              <button type="button" className={c.id === conceptId ? "current" : ""} onClick={() => onConcept(c.id)}>
                <span>{c.name}</span>
                <StateBadge state={c.state} />
                {c.answers > 0 && <Meter value={c.score} label={`Estimate for ${c.name}`} />}
              </button>
            </li>
          ))}
        </ul>
        <ErrorText>{extractError}</ErrorText>
        {moreToRead && (
          <button type="button" className="primary" disabled={extracting} onClick={onExtract}>
            {extracting ? "Reading…" : readTo ? "Read the next section" : "Find concepts"}
          </button>
        )}
      </Tabs.Content>
      <Tabs.Content value="marks">
        {!highlights.length && (
          <Empty icon={<Highlighter size={22} />} title="No highlights yet">
            <span className="muted">Select text in the document to make your first one.</span>
          </Empty>
        )}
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
        <details>
          <summary>New flashcard</summary>
          <form onSubmit={addCard} className="stack">
            <textarea name="front" rows={2} required aria-label="Card question" placeholder="Question" />
            <textarea name="back" rows={3} required aria-label="Card answer" placeholder="Answer" />
            <button>Save flashcard</button>
            <small role="status">{cardMessage}</small>
          </form>
        </details>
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
