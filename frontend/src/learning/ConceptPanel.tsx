import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { ErrorText, IconButton, Meter } from "../components/ui";
import QuizCard from "../tutor/QuizCard";
import type { Concept, Jump, Quiz } from "../types";
import { percent, StateBadge } from "./state";

type Props = {
  concept: Concept;
  all: Concept[];
  onSelect: (id: number) => void;
  onChanged: () => void;
  onTeach: (concept: Concept, question?: string) => void;
  onJump: (concept: Concept) => void;
  onJumpTo: (to: Omit<Jump, "key">) => void;
  onClose: () => void;
};

export default function ConceptPanel(props: Props) {
  const { concept, all, onSelect, onChanged, onTeach, onJump, onJumpTo, onClose } = props;
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [carded, setCarded] = useState(false);
  const needs = all.filter((c) => concept.requires.includes(c.id));
  const weak = needs.filter((c) => !["proficient", "mastered"].includes(c.state));
  const explained = concept.block_idx !== null;

  useEffect(() => {
    api<Quiz[]>(`/documents/${concept.document_id}/quizzes`).then(
      (all) => setQuiz((q) => q ?? all.find((x) => x.concept_id === concept.id) ?? null),
      (e) => setError(e.message),
    );
  }, [concept.id, concept.document_id]);

  async function attempt(task: () => Promise<unknown>) {
    setError("");
    try {
      await task();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const practise = () =>
    attempt(async () => {
      setBusy(true);
      try {
        setQuiz(await api<Quiz>(`/concepts/${concept.id}/quiz`, "POST", {}));
      } finally {
        setBusy(false);
      }
    });

  return (
    <div className="tutor">
      <header className="row">
        <h2 className="grow">{concept.name}</h2>
        <IconButton label="Close tutor" onClick={onClose}>
          <X size={17} />
        </IconButton>
      </header>
      <div className="thread">
        <div className="standing">
          <StateBadge state={concept.state} />
          {concept.answers > 0 && (
            <>
              <Meter value={concept.score} label="Mastery estimate" />
              <small className="muted">
                Estimate {percent(concept.score)} from {concept.answers} first-time answers
              </small>
            </>
          )}
        </div>
        {explained ? <p>{concept.definition}</p> : <p className="muted">This document uses this idea without explaining it.</p>}
        {explained && (
          <div className="row wrap">
            <button type="button" onClick={() => onJump(concept)}>
              Show in document
            </button>
            <button type="button" onClick={() => onTeach(concept)}>
              Teach me this
            </button>
            <button
              type="button"
              disabled={carded}
              onClick={() =>
                attempt(async () => {
                  await api(`/documents/${concept.document_id}/cards`, "POST", {
                    front: `What is ${concept.name}?`,
                    back: concept.definition,
                  });
                  setCarded(true);
                })
              }
            >
              {carded ? "Flashcard saved" : "Make flashcard"}
            </button>
          </div>
        )}

        {needs.length > 0 && (
          <>
            <h3>Understand first</h3>
            <ul className="list">
              {needs.map((c) => (
                <li key={c.id}>
                  <button type="button" onClick={() => onSelect(c.id)}>
                    {c.name}
                    <StateBadge state={c.state} />
                  </button>
                </li>
              ))}
            </ul>
            {weak.length > 0 && <p className="notice">If this feels hard, start with {weak[0].name}.</p>}
          </>
        )}

        <fieldset className="confidence">
          <legend>How sure do you feel?</legend>
          {[1, 2, 3, 4, 5].map((n) => (
            <label key={n}>
              <input
                type="radio"
                name={`sure-${concept.id}`}
                checked={concept.confidence === n}
                onChange={() =>
                  attempt(async () => {
                    await api(`/concepts/${concept.id}`, "PATCH", { confidence: n });
                    onChanged();
                  })
                }
              />
              {n}
            </label>
          ))}
          <small className="muted">Kept separately. It does not change the estimate.</small>
        </fieldset>

        {quiz && (
          <>
            <h3>Practice ({quiz.difficulty})</h3>
            <QuizCard
              key={quiz.id}
              documentId={concept.document_id}
              quiz={quiz}
              onJump={onJumpTo}
              onChecked={onChanged}
              onTeach={explained ? (question) => onTeach(concept, question) : undefined}
            />
          </>
        )}
        <ErrorText>{error}</ErrorText>
      </div>
      {explained && (
        <footer>
          <button type="button" className="primary" disabled={busy} onClick={practise}>
            {busy ? "Writing questions…" : quiz ? "New questions" : "Practise"}
          </button>
        </footer>
      )}
    </div>
  );
}
