import { useState } from "react";
import { api } from "../api";
import { ErrorText } from "../components/ui";
import type { Jump, Quiz, QuizResult } from "../types";

export default function QuizCard({ quiz, onJump }: { quiz: Quiz; onJump: (to: Omit<Jump, "key">) => void }) {
  const [chosen, setChosen] = useState<number[]>(quiz.last_attempt?.results.map((r) => r.chosen) ?? []);
  const [result, setResult] = useState<QuizResult | null>(quiz.last_attempt);
  const [error, setError] = useState("");
  const complete = quiz.questions.every((_, i) => chosen[i] !== undefined);

  async function check() {
    try {
      setResult(await api<QuizResult>(`/quizzes/${quiz.id}/attempts`, "POST", { answers: chosen }));
      setError("");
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
                <button
                  type="button"
                  className="link"
                  key={i}
                  onClick={() => onJump({ page: r.page, block_idx: r.block_idx })}
                >
                  Reread the source for question {i + 1}
                </button>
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
