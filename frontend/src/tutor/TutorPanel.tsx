import { CircleHelp, Feather, GraduationCap, ListChecks, Send, Shapes, Sparkle, TextSelect, Workflow, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { api, ask } from "../api";
import { ErrorText, IconButton } from "../components/ui";
import { MORE, type Action } from "../reader/SelectionMenu";
import type { AIStatus, Highlight, Jump, Message, Quiz } from "../types";
import Answer from "./Answer";
import QuizCard from "./QuizCard";

export type Request = { highlightId: number; action: Action; question?: string; key: number };

type Props = {
  documentId: number;
  highlight: Highlight | null;
  request: Request | null;
  onHandled: () => void;
  onJump: (to: Omit<Jump, "key">) => void;
  onClose: () => void;
};

const LANGUAGES = ["English", "Hindi", "Telugu", "Kannada", "Tamil"];
const MODE_NAMES: Record<string, string> = {
  standard: "Explain",
  simple: "Explain simply",
  diagram: "Draw a diagram",
  ...Object.fromEntries(MORE),
};
const NEXT = [
  ["simple", "Simpler", Feather],
  ["example", "Examples", Shapes],
  ["analogy", "Analogy", Sparkle],
  ["prerequisites", "Prerequisites", ListChecks],
  ["diagram", "Diagram", Workflow],
  ["quiz", "Quiz me", CircleHelp],
] as const;

export default function TutorPanel({ documentId, highlight, request, onHandled, onJump, onClose }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [quizzes, setQuizzes] = useState<Quiz[]>([]);
  const [streaming, setStreaming] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [status, setStatus] = useState<AIStatus | null>(null);
  const [language, setLanguage] = useState("English");
  const [loadedFor, setLoadedFor] = useState<number | null>(null);
  const current = useRef<number | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const id = highlight?.id ?? null;
  current.current = id;

  useEffect(() => {
    api<AIStatus>("/ai/status").then(setStatus, () => {});
  }, []);

  useEffect(() => {
    setMessages([]);
    setQuizzes([]);
    setError("");
    setStreaming("");
    setLoadedFor(null);
    if (!id) return;
    Promise.all([
      api<Message[]>(`/highlights/${id}/messages`),
      api<Quiz[]>(`/documents/${documentId}/quizzes`),
    ]).then(
      ([m, q]) => {
        if (current.current !== id) return;
        setMessages(m);
        setQuizzes(q.filter((x) => x.highlight_id === id).reverse());
        setLoadedFor(id);
      },
      (e) => setError(e.message),
    );
  }, [id, documentId]);

  const run = useCallback(
    async (action: Action, question?: string) => {
      if (!id) return;
      const still = () => current.current === id;
      setBusy(question ? "Thinking" : (MODE_NAMES[action] ?? "Quiz"));
      setError("");
      try {
        if (action === "quiz") {
          const quiz = await api<Quiz>(`/highlights/${id}/quiz`, "POST", { language });
          if (still()) setQuizzes((q) => [...q, quiz]);
        } else if (action === "diagram") {
          const drawn = await api<Message>(`/highlights/${id}/diagram`, "POST", { language });
          if (still()) setMessages((m) => [...m, drawn]);
        } else {
          await ask(id, { mode: action, question, language }, (text) => still() && setStreaming(text));
          const all = await api<Message[]>(`/highlights/${id}/messages`);
          if (still()) setMessages(all);
        }
      } catch (e) {
        if (still()) setError((e as Error).message);
      } finally {
        setBusy("");
        setStreaming("");
      }
    },
    [id, language],
  );

  // run the action chosen in the selection menu once this highlight's history is loaded
  useEffect(() => {
    if (!request || request.highlightId !== loadedFor || busy) return;
    onHandled();
    void run(request.action, request.question);
  }, [request, loadedFor, busy, run, onHandled]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [messages.length, quizzes.length, busy]);

  function followUp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const question = String(new FormData(form).get("q")).trim();
    if (!question || busy) return;
    form.reset();
    void run("standard", question);
  }

  return (
    <div className="tutor">
      <header className="row">
        <span className="tutor-mark" aria-hidden>
          <GraduationCap size={17} />
        </span>
        <h2>Tutor</h2>
        <span className="grow" />
        <select aria-label="Explanation language" value={language} onChange={(e) => setLanguage(e.target.value)}>
          {LANGUAGES.map((l) => (
            <option key={l}>{l}</option>
          ))}
        </select>
        <IconButton label="Close tutor" onClick={onClose}>
          <X size={17} />
        </IconButton>
      </header>
      {status && !status.ready && (
        <p className="notice" role="status">
          AI is not available. {status.problem}
        </p>
      )}
      <div className="thread" aria-live="polite">
        {!highlight && (
          <div className="howto">
            <TextSelect size={28} aria-hidden />
            <strong>Stuck on something?</strong>
            <ol>
              <li>Select a sentence or paragraph.</li>
              <li>Choose Explain, Diagram or Quiz me.</li>
              <li>Ask follow-up questions until it makes sense.</li>
            </ol>
          </div>
        )}
        {highlight && (
          <blockquote>
            <mark>{highlight.quote.length > 280 ? highlight.quote.slice(0, 280) + "…" : highlight.quote}</mark>
          </blockquote>
        )}
        {messages.map((m) =>
          m.role === "user" ? (
            <p key={m.id} className="asked">
              {m.kind === "question" ? m.content : (MODE_NAMES[m.kind] ?? m.kind)}
            </p>
          ) : (
            <div key={m.id}>
              <Answer content={m.content} citations={m.citations} onJump={onJump} />
              <small className="muted">
                Written by {m.model}
                {m.citations.length === 0 && ". No passage was cited, so check this against the document."}
              </small>
            </div>
          ),
        )}
        {quizzes.map((q) => (
          <QuizCard
            key={q.id}
            documentId={documentId}
            quiz={q}
            onJump={onJump}
            onTeach={(question) => void run("standard", question)}
          />
        ))}
        {streaming && <Answer content={streaming} citations={[]} onJump={onJump} />}
        {busy && (
          <p className="working" role="status">
            <span aria-hidden />
            {busy}…
          </p>
        )}
        <ErrorText>{error}</ErrorText>
        <div ref={end} />
      </div>
      {highlight && (
        <footer>
          <div className="chips">
            {NEXT.map(([action, label, Icon]) => (
              <button type="button" key={action} disabled={!!busy} onClick={() => run(action)}>
                <Icon size={14} aria-hidden />
                {label}
              </button>
            ))}
          </div>
          <form onSubmit={followUp} className="row">
            <input name="q" maxLength={1000} placeholder="Ask a follow-up question" aria-label="Follow-up question" />
            <button className="primary" disabled={!!busy} aria-label="Ask" title="Ask">
              <Send size={16} aria-hidden />
            </button>
          </form>
        </footer>
      )}
    </div>
  );
}
