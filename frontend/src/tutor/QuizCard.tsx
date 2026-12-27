import { useState } from "react";
import { api } from "../api";
import { ErrorText } from "../components/ui";
import type { Jump, Quiz, QuizResult } from "../types";

type Props = {
  documentId: number;
  quiz: Quiz;
  onJump: (to: Omit<Jump, "key">) => void;
  onChecked?: () => void;
  onTeach?: (question: string) => void;
};

export default function QuizCard({ documentId, quiz, onJump, onChecked, onTeach }: Props) {
  const [saved, setSaved] = useState<number[]>([]);
  const [chosen, setChosen] = useState<number[]>(quiz.last_attempt?.results.map((r) => r.chosen) ?? []);
  const [result, setResult] = useState<QuizResult | null>(quiz.last_attempt);
  const [error, setError] = useState("");
  const complete = quiz.questions.every((_, i) => chosen[i] !== undefined);

  async function check() {
    try {
      setResult(await api<QuizResult>(`/quizzes/${quiz.id}/attempts`, "POST", { answers: chosen }));
      setError("");
      onChecked?.();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function makeCard(index: number) {
    const q = quiz.questions[index];
    const r = result!.results[index];
    try {
      await api(`/documents/${documentId}/cards`, "POST", {
        front: q.prompt,
        back: `${q.options[r.answer]}\n\n${r.explanation}`,
      });
      setSaved((s) => [...s, index]);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="quiz" aria-label="Quiz">
      {quiz.questions.map((q, i) => {
        const marked = result?.results[i];
        return (
          <fieldset key={i} disabled={!!result}>
            <legend>{q.prompt}</legend>
            {q.options.map((option, j) => (
              <label key={j} className={marked ? (j === marked.answer ? "is-correct" : j === marked.chosen ? "is-wrong" : "") : ""}>
                <input
                  type="radio"
                  name={`q${quiz.id}-${i}`}
                  checked={chosen[i] === j}
                  onChange={() => setChosen((c) => Object.assign([...c], { [i]: j }))}
                />
                <span>{option}</span>
                {marked && j === marked.answer && <small>Correct answer</small>}
                {marked && j === marked.chosen && !marked.correct && <small>Your answer</small>}
              </label>
            ))}
            {marked && <p>{marked.explanation}</p>}
            {marked?.misconception && <p className="mixup">Likely mix-up: {marked.misconception}</p>}
          </fieldset>
        );
      })}
      <ErrorText>{error}</ErrorText>
      {result ? (
        <div className="score" role="status">
          <strong>
            You got {result.score} of {result.total}. Saved.
          </strong>
          {result.results.map(
            (r, i) =>
              !r.correct && (
                <div className="missed" key={i}>
                  <span>Question {i + 1}:</span>
                  <button type="button" className="link" onClick={() => onJump({ page: r.page, block_idx: r.block_idx })}>
                    Reread the source
                  </button>
                  {onTeach && (
                    <button
                      type="button"
                      className="link"
                      onClick={() =>
                        onTeach(
                          `I answered "${quiz.questions[i].options[r.chosen]}" to "${quiz.questions[i].prompt}", which is wrong. ` +
                            "Explain my mistake, teach the missing idea another way and give a worked example.",
                        )
                      }
                    >
                      Teach me this
                    </button>
                  )}
                  <button type="button" className="link" disabled={saved.includes(i)} onClick={() => makeCard(i)}>
                    {saved.includes(i) ? "Flashcard saved" : "Make flashcard"}
                  </button>
                </div>
              ),
          )}
          <button type="button" onClick={() => (setResult(null), setChosen([]))}>
            Try again
          </button>
        </div>
      ) : (
        <button type="button" className="primary" disabled={!complete} onClick={check}>
          Check answers
        </button>
      )}
    </section>
  );
}
