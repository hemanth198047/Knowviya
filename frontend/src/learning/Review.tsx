import { CircleCheck, Layers, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { Empty, ErrorText } from "../components/ui";
import type { Card } from "../types";

type Queue = { cards: Card[]; total: number; next_due: string | null };
const RATINGS = [
  ["Forgot", "See it again soon"],
  ["Hard", "Took real effort"],
  ["Good", "Remembered it"],
  ["Easy", "No effort at all"],
];

export default function Review() {
  const [queue, setQueue] = useState<Queue | null>(null);
  const [shown, setShown] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => api<Queue>("/cards/due").then(setQueue, (e) => setError(e.message)), []);
  useEffect(() => void load(), [load]);
  const card = queue?.cards[0];

  async function act(task: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await task();
      setShown(false);
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page-body narrow">
      <header className="page-head">
        <h1>Review</h1>
        <p className="muted">Recall the answer before you turn the card.</p>
      </header>
      <ErrorText>{error}</ErrorText>
      {!queue && !error && <p className="muted">Loading your cards…</p>}
      {queue && !card && (
        <Empty
          icon={queue.total ? <CircleCheck size={28} /> : <Layers size={28} />}
          title={queue.total ? "Nothing to review now" : "No flashcards yet"}
        >
          <span className="muted">
            {queue.total === 0
              ? "Make one from a concept, a missed question or the Notes panel."
              : queue.next_due && `The next card is due ${new Date(queue.next_due).toLocaleString()}.`}
          </span>
        </Empty>
      )}
      {card && (
        <>
          <p className="muted">
            {queue!.cards.length === 1 ? "1 card due" : `${queue!.cards.length} cards due`}
          </p>
          <section className="flashcard" aria-live="polite">
            <p className="front">{card.front}</p>
            {shown && <p className="back">{card.back}</p>}
          </section>
          {shown ? (
            <div className="ratings">
              {RATINGS.map(([label, hint], i) => (
                <button
                  type="button"
                  key={label}
                  className={`rating-${i + 1}`}
                  aria-label={label}
                  disabled={busy}
                  onClick={() => act(() => api(`/cards/${card.id}/review`, "POST", { rating: i + 1 }))}
                >
                  <strong>{label}</strong>
                  <small>{hint}</small>
                </button>
              ))}
            </div>
          ) : (
            <button type="button" className="primary large wide" onClick={() => setShown(true)}>
              Show answer
            </button>
          )}
          <button
            type="button"
            className="ghost"
            onClick={() => confirm("Delete this flashcard?") && act(() => api(`/cards/${card.id}`, "DELETE"))}
          >
            <Trash2 size={14} aria-hidden /> Delete card
          </button>
        </>
      )}
    </div>
  );
}
