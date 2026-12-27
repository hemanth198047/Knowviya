import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { ErrorText } from "../components/ui";
import type { Card } from "../types";
import Page from "./Page";

type Queue = { cards: Card[]; total: number; next_due: string | null };
const RATINGS = ["Forgot", "Hard", "Good", "Easy"];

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
    <Page title="Review">
      <ErrorText>{error}</ErrorText>
      {!queue && !error && <p className="muted">Loading your cards…</p>}
      {queue && !card && (
        <p>
          {queue.total === 0
            ? "You have no flashcards yet. Make one from a concept, a missed question or the Notes panel."
            : `Nothing to review now.${queue.next_due ? ` Next card is due ${new Date(queue.next_due).toLocaleString()}.` : ""}`}
        </p>
      )}
      {card && (
        <section className="flashcard">
          <p className="muted">{queue!.cards.length} due</p>
          <p className="front">{card.front}</p>
          {shown ? (
            <>
              <p className="back">{card.back}</p>
              <div className="row wrap">
                {RATINGS.map((label, i) => (
                  <button
                    type="button"
                    key={label}
                    disabled={busy}
                    onClick={() => act(() => api(`/cards/${card.id}/review`, "POST", { rating: i + 1 }))}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <button type="button" className="primary" onClick={() => setShown(true)}>
              Show answer
            </button>
          )}
          <p>
            <button
              type="button"
              className="link"
              onClick={() => confirm("Delete this flashcard?") && act(() => api(`/cards/${card.id}`, "DELETE"))}
            >
              Delete card
            </button>
          </p>
        </section>
      )}
    </Page>
  );
}
