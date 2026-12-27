import { ArrowLeft, Minus, PanelLeft, PanelRight, Plus, SunMoon } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api";
import { ErrorText, IconButton } from "../components/ui";
import ConceptPanel from "../learning/ConceptPanel";
import TutorPanel, { type Request } from "../tutor/TutorPanel";
import type { Block, Concept, Doc, Highlight, Jump, Note } from "../types";
import PdfView from "./PdfView";
import SelectionMenu, { type Action } from "./SelectionMenu";
import { readSelection, type Picked } from "./selection";
import { codePoints, sliceByCodePoints } from "./text";
import Sidebar from "./Sidebar";
import TextView from "./TextView";

const THEMES = ["light", "sepia", "dark"];
const stored = (key: string, fallback: string) => {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
};
const store = (key: string, value: string) => {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* preference only */
  }
};

export default function Workspace({ documentId, concept }: { documentId: number; concept: number | null }) {
  const wide = window.innerWidth > 900;
  const [doc, setDoc] = useState<Doc | null>(null);
  const [blocks, setBlocks] = useState<Block[]>([]);
  const [highlights, setHighlights] = useState<Highlight[]>([]);
  const [notes, setNotes] = useState<Note[]>([]);
  const [error, setError] = useState("");
  const [concepts, setConcepts] = useState<Concept[]>([]);
  const [conceptId, setConcept] = useState<number | null>(concept);
  const [extracting, setExtracting] = useState(false);
  const [extractError, setExtractError] = useState("");
  const [picked, setPicked] = useState<Picked | null>(null);
  const [activeId, setActive] = useState<number | null>(null);
  const [request, setRequest] = useState<Request | null>(null);
  const [jump, setJump] = useState<Jump | null>(null);
  const [page, setPage] = useState(1);
  const [left, setLeft] = useState(wide);
  const [right, setRight] = useState(concept !== null);
  const [tab, setTab] = useState(concept !== null ? "concepts" : "contents");
  const [zoom, setZoom] = useState(() => Number(stored("zoom", "1")));
  const [theme, setTheme] = useState(() => stored("theme", "light"));
  const [panelWidth, setPanelWidth] = useState(420);
  const reader = useRef<HTMLDivElement>(null);

  useEffect(() => {
    Promise.all([
      api<Doc>(`/documents/${documentId}`),
      api<Block[]>(`/documents/${documentId}/blocks`),
      api<Highlight[]>(`/documents/${documentId}/highlights`),
      api<Note[]>(`/documents/${documentId}/notes`),
    ]).then(
      ([d, b, h, n]) => {
        setDoc(d);
        setBlocks(b);
        setHighlights(h);
        setNotes(n);
        if (d.last_page > 1) setJump({ page: d.last_page, key: Date.now() });
      },
      (e) => setError(e.message),
    );
  }, [documentId]);

  const loadConcepts = useCallback(
    () => api<Concept[]>(`/documents/${documentId}/concepts`).then(setConcepts, (e) => setExtractError(e.message)),
    [documentId],
  );
  useEffect(() => void loadConcepts(), [loadConcepts]);

  async function extract() {
    setExtracting(true);
    setExtractError("");
    try {
      const reply = await api<{ concepts: Concept[]; next_block: number | null }>(
        `/documents/${documentId}/concepts`,
        "POST",
        // continue after the last section already read
        { from_block: doc?.concepts_read_to ?? 0 },
      );
      setConcepts(reply.concepts);
      const readTo = reply.next_block ?? blocks.length;
      setDoc((d) => d && { ...d, concepts_read_to: readTo });
    } catch (e) {
      setExtractError((e as Error).message);
    } finally {
      setExtracting(false);
    }
  }

  /** Opens an explanation of the passage that teaches a concept. */
  async function teach(target: Concept, question?: string) {
    const block = blocks.find((b) => b.idx === target.block_idx);
    if (!block) return;
    const quote = sliceByCodePoints(block.text, 0, 4000);
    try {
      const mark = await api<Highlight>(`/documents/${documentId}/highlights`, "POST", {
        page: block.page,
        block_idx: block.idx,
        start: 0,
        end: codePoints(quote),
        quote,
        rects: [],
      });
      setHighlights((all) => [...all.filter((h) => h.id !== mark.id), mark].sort((a, b) => a.id - b.id));
      setConcept(null);
      setActive(mark.id);
      setRequest({ highlightId: mark.id, action: "standard", question, key: Date.now() });
    } catch (e) {
      setError((e as Error).message);
    }
  }

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    store("theme", theme);
  }, [theme]);
  useEffect(() => store("zoom", String(zoom)), [zoom]);

  useEffect(() => {
    if (!doc || doc.format !== "pdf" || page === doc.last_page) return;
    const timer = setTimeout(() => {
      api(`/documents/${documentId}`, "PATCH", { last_page: page }).then(
        () => setDoc((d) => d && { ...d, last_page: page }),
        () => {},
      );
    }, 1200);
    return () => clearTimeout(timer);
  }, [page, doc, documentId]);

  // one listener covers mouse, keyboard and touch selection
  useEffect(() => {
    let timer: number;
    const changed = () => {
      clearTimeout(timer);
      timer = window.setTimeout(() => setPicked(reader.current && readSelection(reader.current)), 250);
    };
    document.addEventListener("selectionchange", changed);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("selectionchange", changed);
    };
  }, []);

  const onJump = useCallback((to: Omit<Jump, "key">) => {
    setJump({ ...to, key: Date.now() });
    if (window.innerWidth <= 900) setLeft(false);
  }, []);

  const open = useCallback((id: number) => {
    setConcept(null);
    setActive(id);
    setRequest(null);
    setRight(true);
  }, []);

  async function act(action: Action) {
    if (!picked) return;
    try {
      let mark = await api<Highlight>(`/documents/${documentId}/highlights`, "POST", picked.selection);
      if (action === "difficult") mark = await api<Highlight>(`/highlights/${mark.id}`, "PATCH", { difficult: true });
      setHighlights((all) => [...all.filter((h) => h.id !== mark.id), mark].sort((a, b) => a.id - b.id));
      setConcept(null);
      setActive(mark.id);
      window.getSelection()?.removeAllRanges();
      setPicked(null);
      setError("");
      if (action === "note") {
        setTab("notes");
        setLeft(true);
      } else if (action === "difficult") {
        setTab("marks");
        setLeft(true);
      } else {
        setRequest({ highlightId: mark.id, action, key: Date.now() });
        setRight(true);
      }
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function startResize() {
    const move = (e: PointerEvent) => setPanelWidth(Math.min(720, Math.max(320, window.innerWidth - e.clientX)));
    const stop = () => removeEventListener("pointermove", move);
    addEventListener("pointermove", move);
    addEventListener("pointerup", stop, { once: true });
  }

  const active = highlights.find((h) => h.id === activeId) ?? null;

  return (
    <div className="workspace">
      <header className="bar">
        <a className="icon" href="#/" aria-label="Back to library" title="Back to library">
          <ArrowLeft size={18} />
        </a>
        <IconButton label="Toggle contents panel" aria-pressed={left} onClick={() => setLeft(!left)}>
          <PanelLeft size={18} />
        </IconButton>
        <strong className="doc-title">{doc?.title}</strong>
        <span className="grow" />
        {doc?.format === "pdf" && (
          <span className="muted nowrap">
            {page} / {doc.page_count}
          </span>
        )}
        <IconButton label="Zoom out" onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.1).toFixed(1)))}>
          <Minus size={17} />
        </IconButton>
        <IconButton label="Zoom in" onClick={() => setZoom((z) => Math.min(2.5, +(z + 0.1).toFixed(1)))}>
          <Plus size={17} />
        </IconButton>
        <IconButton label={`Reading theme: ${theme}`} onClick={() => setTheme(THEMES[(THEMES.indexOf(theme) + 1) % 3])}>
          <SunMoon size={18} />
        </IconButton>
        <IconButton label="Toggle tutor panel" aria-pressed={right} onClick={() => setRight(!right)}>
          <PanelRight size={18} />
        </IconButton>
      </header>
      <div className="panes">
        {left && (
          <aside className="side-pane">
            <Sidebar
              documentId={documentId}
              blocks={blocks}
              highlights={highlights}
              activeId={activeId}
              onJump={onJump}
              onOpen={open}
              notes={notes}
              onNotes={setNotes}
              tab={tab}
              onTab={setTab}
              concepts={concepts}
              conceptId={conceptId}
              onConcept={(id) => {
                setConcept(id);
                setRight(true);
                if (window.innerWidth <= 900) setLeft(false);
              }}
              onExtract={extract}
              extracting={extracting}
              readTo={doc?.concepts_read_to ?? 0}
              moreToRead={(doc?.concepts_read_to ?? 0) < blocks.length}
              extractError={extractError}
            />
          </aside>
        )}
        <main className="desk" ref={reader}>
          <ErrorText>{error}</ErrorText>
          {doc?.error && <p className="notice">{doc.error}</p>}
          {doc?.format === "pdf" ? (
            <PdfView
              url={`/api/documents/${documentId}/file`}
              zoom={zoom}
              highlights={highlights}
              activeId={activeId}
              onOpen={open}
              jump={jump}
              onPage={setPage}
            />
          ) : (
            doc && (
              <div style={{ fontSize: `${zoom * 1.1}rem` }}>
                <TextView blocks={blocks} highlights={highlights} activeId={activeId} onOpen={open} jump={jump} />
              </div>
            )
          )}
        </main>
        {right && (
          <aside className="tutor-pane" style={{ width: panelWidth }}>
            <div className="resizer" onPointerDown={startResize} aria-hidden />
            {concepts.find((c) => c.id === conceptId) ? (
              <ConceptPanel
                key={conceptId}
                concept={concepts.find((c) => c.id === conceptId)!}
                all={concepts}
                onSelect={setConcept}
                onChanged={loadConcepts}
                onTeach={teach}
                onJump={(c) => {
                  const block = blocks.find((b) => b.idx === c.block_idx);
                  if (block) onJump({ page: block.page, block_idx: block.idx, snippet: block.text });
                }}
                onJumpTo={onJump}
                onClose={() => setRight(false)}
              />
            ) : (
            <TutorPanel
              documentId={documentId}
              highlight={active}
              request={request}
              onHandled={() => setRequest(null)}
              onJump={onJump}
              onClose={() => setRight(false)}
            />
            )}
          </aside>
        )}
      </div>
      {picked && <SelectionMenu anchor={picked.anchor} onAction={act} />}
    </div>
  );
}
