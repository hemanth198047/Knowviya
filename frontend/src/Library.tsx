import { BookOpen, Layers, Plus, Target, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useState, type DragEvent } from "react";
import { api } from "./api";
import BookCover, { FORMAT_NAMES } from "./components/BookCover";
import { Empty, ErrorText, IconButton, Meter } from "./components/ui";
import type { Summary } from "./learning/Progress";
import { STUDY_ORDER } from "./learning/state";
import { isPaged, type Doc, type User } from "./types";

// keep in step with TEXT_EXTENSIONS and ZIP_MARKERS in the backend
const ACCEPTED =
  ".pdf,.docx,.pptx,.xlsx,.epub,.txt,.text,.md,.markdown,.csv,.tsv,.htm,.html,.png,.jpg,.jpeg,.tif,.tiff,.webp,.py,.js,.jsx,.ts,.tsx,.java,.c,.h,.cc,.cpp,.hpp,.cs,.go,.rs,.kt,.swift,.sh,.ps1,.sql,.rb,.php,.r,.scala,.dart,.lua,.m,.json,.yaml,.yml,.toml,.ini,.cfg,.xml,.tex,.css";
const greeting = () => {
  const hour = new Date().getHours();
  return hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
};
const place = (doc: Doc) =>
  isPaged(doc) ? `Page ${doc.last_page} of ${doc.page_count}` : FORMAT_NAMES[doc.format];

export default function Library({ user }: { user: User }) {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [uploading, setUploading] = useState("");
  const [over, setOver] = useState(false);

  const load = useCallback(() => api<Doc[]>("/documents").then(setDocs, (e) => setErrors([e.message])), []);
  useEffect(() => void load(), [load]);
  useEffect(() => void api<Summary>("/progress").then(setSummary, () => {}), []);
  useEffect(() => {
    if (!docs?.some((d) => d.status === "processing")) return;
    const timer = setTimeout(load, 1500);
    return () => clearTimeout(timer);
  }, [docs, load]);

  async function upload(list: FileList | null) {
    // copy now: clearing the input empties the live FileList while we are still uploading
    const files = Array.from(list ?? []);
    if (!files.length) return;
    const failed: string[] = [];
    for (const file of files) {
      setUploading(file.name);
      const form = new FormData();
      form.append("file", file);
      try {
        await api("/documents", "POST", form);
      } catch (e) {
        failed.push(`${file.name}: ${(e as Error).message}`);
      }
      await load();
    }
    setUploading("");
    setErrors(failed);
  }

  async function remove(doc: Doc) {
    if (!confirm(`Delete “${doc.title}” with its highlights, notes and quiz results? This cannot be undone.`)) return;
    await api(`/documents/${doc.id}`, "DELETE").catch((e) => setErrors([e.message]));
    await load();
  }

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    void upload(event.dataTransfer.files);
  };

  const ready = docs?.filter((d) => d.status === "ready") ?? [];
  const resume = ready.find((d) => d.last_page > 1) ?? ready[0];
  const study = summary?.concepts
    .filter((c) => c.block_idx !== null && STUDY_ORDER.includes(c.state))
    .sort((a, b) => STUDY_ORDER.indexOf(a.state) - STUDY_ORDER.indexOf(b.state))[0];

  return (
    <div
      className="page-body"
      onDragOver={(e) => (e.preventDefault(), setOver(true))}
      onDragLeave={(e) => !e.currentTarget.contains(e.relatedTarget as Node) && setOver(false)}
      onDrop={drop}
    >
      <header className="page-head">
        <h1>
          {greeting()}, {user.name.split(" ")[0]}
        </h1>
        <p className="muted">What would you like to understand today?</p>
      </header>

      {resume && (
        <section className="today" aria-label="Today">
          <a className="resume" href={`#/doc/${resume.id}`} aria-label="Continue reading">
            <BookCover doc={resume} />
            <span className="resume-text">
              <span className="muted">{resume.last_page > 1 ? "Pick up where you left off" : "Ready to read"}</span>
              <strong>{resume.title}</strong>
              <span className="muted">{place(resume)}</span>
              {isPaged(resume) && (
                <Meter value={resume.last_page / Math.max(resume.page_count, 1)} label="Reading progress" />
              )}
              <span className="pill">
                <BookOpen size={15} aria-hidden /> {resume.last_page > 1 ? "Continue reading" : "Start reading"}
              </span>
            </span>
          </a>
          <div className="nudges">
            <a className="nudge" href="#/review">
              <Layers size={20} aria-hidden />
              <span>
                <strong>{summary?.cards_due ? `${summary.cards_due} ${summary.cards_due === 1 ? "card" : "cards"} to review` : "No cards due"}</strong>
                <span className="muted">
                  {summary?.cards_due ? "A few minutes keeps them fresh." : "Make cards as you read."}
                </span>
              </span>
            </a>
            <a className="nudge" href={study ? `#/doc/${study.document_id}/concept/${study.id}` : "#/progress"}>
              <Target size={20} aria-hidden />
              <span>
                <strong>{study ? `Practise ${study.name}` : "Track what you know"}</strong>
                <span className="muted">
                  {study ? `From ${study.document}` : "Find concepts in a document to begin."}
                </span>
              </span>
            </a>
          </div>
        </section>
      )}

      <div className="section-head">
        <h2>Your shelf</h2>
        {!!docs?.length && <span className="muted">{docs.length === 1 ? "1 document" : `${docs.length} documents`}</span>}
      </div>
      {errors.map((message) => (
        <ErrorText key={message}>{message}</ErrorText>
      ))}
      {docs === null && !errors.length && <p className="muted">Loading your documents…</p>}
      {docs?.length === 0 && (
        <Empty icon={<BookOpen size={26} />} title="Your shelf is empty">
          <span className="muted">Add a textbook chapter, a paper or your class notes to begin.</span>
        </Empty>
      )}

      <ul className="shelf-grid">
        <li>
          <label className={`add-book ${over ? "over" : ""}`}>
            {uploading ? <Upload size={24} aria-hidden /> : <Plus size={26} aria-hidden />}
            <strong>{uploading ? "Uploading" : "Add a document"}</strong>
            <span className="muted">{uploading || "Drop a book, document, slides, spreadsheet or photo, or browse"}</span>
            <input
              type="file"
              multiple
              accept={ACCEPTED}
              disabled={!!uploading}
              onChange={(e) => (void upload(e.target.files), (e.target.value = ""))}
            />
          </label>
        </li>
        {docs?.map((doc) => (
          <li key={doc.id} className="book">
            {doc.status === "ready" ? (
              <a href={`#/doc/${doc.id}`} aria-label={doc.title}>
                <BookCover doc={doc} />
              </a>
            ) : (
              <BookCover doc={doc} />
            )}
            <div className="book-meta">
              <span className="grow">
                <strong>{doc.title}</strong>
                <small className={doc.status === "failed" ? "error" : "muted"}>
                  {doc.status === "processing" ? "Reading the pages…" : doc.status === "failed" ? doc.error : place(doc)}
                </small>
              </span>
              <IconButton label={`Delete ${doc.title}`} onClick={() => remove(doc)}>
                <Trash2 size={16} />
              </IconButton>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
