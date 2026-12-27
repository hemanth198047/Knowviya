import { FileText, LogOut, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useState, type DragEvent } from "react";
import { api } from "./api";
import { ErrorText, IconButton } from "./components/ui";
import type { Doc, User } from "./types";

export default function Library({ user, onSignOut }: { user: User; onSignOut: () => void }) {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [uploading, setUploading] = useState("");
  const [over, setOver] = useState(false);

  const load = useCallback(
    () => api<Doc[]>("/documents").then(setDocs, (e) => setErrors([e.message])),
    [],
  );
  useEffect(() => void load(), [load]);
  useEffect(() => {
    if (!docs?.some((d) => d.status === "processing")) return;
    const timer = setTimeout(load, 1500);
    return () => clearTimeout(timer);
  }, [docs, load]);

  async function upload(files: FileList | null) {
    if (!files?.length) return;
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

  return (
    <main className="library" onDragOver={(e) => (e.preventDefault(), setOver(true))} onDrop={drop}>
      <header className="bar">
        <strong className="brand">Knowviya</strong>
        <span className="grow" />
        <a href="#/review">Review</a>
        <a href="#/progress">Progress</a>
        <span className="muted user-name">{user.name}</span>
        <IconButton label="Sign out" onClick={onSignOut}>
          <LogOut size={18} />
        </IconButton>
      </header>
      <div className="shelf">
        <h1>Your documents</h1>
        <label className={`dropzone ${over ? "over" : ""}`} onDragLeave={() => setOver(false)}>
          <Upload size={22} aria-hidden />
          <span>{uploading ? `Uploading ${uploading}…` : "Drop PDF, Word (.docx) or text files here, or browse"}</span>
          <input
            type="file"
            multiple
            accept=".pdf,.docx,.txt"
            disabled={!!uploading}
            onChange={(e) => (void upload(e.target.files), (e.target.value = ""))}
          />
        </label>
        {errors.map((message) => (
          <ErrorText key={message}>{message}</ErrorText>
        ))}
        {docs === null && !errors.length && <p className="muted">Loading your documents…</p>}
        {docs?.length === 0 && <p className="muted">Nothing here yet. Add something you want to understand.</p>}
        <ul className="docs">
          {docs?.map((doc) => (
            <li key={doc.id}>
              <FileText size={20} aria-hidden />
              <div className="grow">
                {doc.status === "ready" ? (
                  <a href={`#/doc/${doc.id}`}>{doc.title}</a>
                ) : (
                  <span>{doc.title}</span>
                )}
                <small className={doc.status === "failed" ? "error" : "muted"}>
                  {doc.status === "processing" && "Processing…"}
                  {doc.status === "failed" && doc.error}
                  {doc.status === "ready" &&
                    (doc.format === "pdf"
                      ? `PDF, page ${doc.last_page} of ${doc.page_count}`
                      : doc.format === "docx"
                        ? "Word document"
                        : "Text file")}
                </small>
              </div>
              <IconButton label={`Delete ${doc.title}`} onClick={() => remove(doc)}>
                <Trash2 size={17} />
              </IconButton>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
