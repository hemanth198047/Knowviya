import { useEffect, useState } from "react";
import { api } from "../api";
import { ErrorText } from "../components/ui";
import Diagram from "../tutor/Diagram";
import type { Concept } from "../types";
import Page from "./Page";
import { percent, StateBadge } from "./state";

type Summary = {
  documents: number;
  quiz_answers: number;
  quiz_correct: number;
  reviews_this_week: number;
  cards_due: number;
  concepts: (Concept & { document: string })[];
};

const URGENCY = ["revision", "learning", "partial", "practicing", "encountered"];

/** Prerequisite graph of one document, drawn from stored links (not by the model). */
function conceptMap(concepts: Concept[]) {
  const label = (c: Concept) => `c${c.id}["${c.name.replace(/["\\`<>]/g, "'")}"]`;
  const links = concepts.flatMap((c) =>
    concepts.filter((p) => c.requires.includes(p.id)).map((p) => `  ${label(p)} --> ${label(c)}`),
  );
  return links.length ? ["flowchart LR", ...links].join("\n") : null;
}

export default function Progress() {
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  useEffect(() => void api<Summary>("/progress").then(setData, (e) => setError(e.message)), []);

  const next = data?.concepts
    .filter((c) => c.block_idx !== null && URGENCY.includes(c.state))
    .sort((a, b) => URGENCY.indexOf(a.state) - URGENCY.indexOf(b.state))
    .slice(0, 5);
  const maps = [...new Set(data?.concepts.map((c) => c.document_id))].flatMap((id) => {
    const own = data!.concepts.filter((c) => c.document_id === id);
    const source = conceptMap(own);
    return source ? [{ id, title: own[0].document, source }] : [];
  });
  const link = (c: Concept) => `#/doc/${c.document_id}/concept/${c.id}`;

  return (
    <Page title="Your progress">
      <ErrorText>{error}</ErrorText>
      {!data && !error && <p className="muted">Loading…</p>}
      {data && (
        <>
          <p className="summary">
            {data.quiz_answers
              ? `${data.quiz_correct} of ${data.quiz_answers} quiz answers correct. `
              : "No quizzes answered yet. "}
            {data.reviews_this_week} card {data.reviews_this_week === 1 ? "review" : "reviews"} in the last 7 days, <a href="#/review">{data.cards_due} due now</a>.
          </p>
          {!!next?.length && (
            <>
              <h2>Study next</h2>
              <ul className="docs">
                {next.map((c) => (
                  <li key={c.id}>
                    <div className="grow">
                      <a href={link(c)}>{c.name}</a>
                      <small className="muted">{c.document}</small>
                    </div>
                    <StateBadge state={c.state} />
                  </li>
                ))}
              </ul>
            </>
          )}
          {maps.length > 0 && (
            <>
              <h2>What builds on what</h2>
              {maps.map((m) => (
                <section key={m.id} aria-label={`Concept map for ${m.title}`}>
                  <h3>{m.title}</h3>
                  <Diagram source={m.source} />
                </section>
              ))}
            </>
          )}
          <h2>All concepts</h2>
          {!data.concepts.length && <p className="muted">Open a document and use its Concepts panel to add some.</p>}
          {!!data.concepts.length && (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Concept</th>
                    <th>State</th>
                    <th>Estimate</th>
                    <th>You feel</th>
                  </tr>
                </thead>
                <tbody>
                  {data.concepts.map((c) => (
                    <tr key={c.id}>
                      <td>
                        <a href={link(c)}>{c.name}</a>
                      </td>
                      <td>
                        <StateBadge state={c.state} />
                      </td>
                      <td>{c.answers ? percent(c.score) : "No answers"}</td>
                      <td>{c.confidence ? `${c.confidence} of 5` : "Not rated"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="muted">
            Estimates come only from your first answer to each quiz question. They are a study aid, not a validated
            measure of ability.
          </p>
        </>
      )}
    </Page>
  );
}
