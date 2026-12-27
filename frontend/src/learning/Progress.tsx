import { ChartNoAxesColumn } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import { Empty, ErrorText, Meter } from "../components/ui";
import Diagram from "../tutor/Diagram";
import type { Concept } from "../types";
import { percent, StateBadge, STATE_NAMES, STUDY_ORDER } from "./state";

export type Summary = {
  documents: number;
  quiz_answers: number;
  quiz_correct: number;
  reviews_this_week: number;
  cards_due: number;
  concepts: (Concept & { document: string })[];
};

/** Prerequisite graph of one document, drawn from stored links (not by the model). */
function conceptMap(concepts: Concept[]) {
  const label = (c: Concept) => `c${c.id}["${c.name.replace(/["\\`<>]/g, "'")}"]`;
  const links = concepts.flatMap((c) =>
    concepts.filter((p) => c.requires.includes(p.id)).map((p) => `  ${label(p)} --> ${label(c)}`),
  );
  return links.length ? ["flowchart LR", ...links].join("\n") : null;
}

function Stat({ label, value, note }: { label: string; value: string | number; note: string }) {
  return (
    <div className="stat">
      <span className="muted">{label}</span>
      <strong>{value}</strong>
      <small className="muted">{note}</small>
    </div>
  );
}

export default function Progress() {
  const [data, setData] = useState<Summary | null>(null);
  const [error, setError] = useState("");
  useEffect(() => void api<Summary>("/progress").then(setData, (e) => setError(e.message)), []);

  const next = data?.concepts
    .filter((c) => c.block_idx !== null && STUDY_ORDER.includes(c.state))
    .sort((a, b) => STUDY_ORDER.indexOf(a.state) - STUDY_ORDER.indexOf(b.state))
    .slice(0, 5);
  const maps = [...new Set(data?.concepts.map((c) => c.document_id))].flatMap((id) => {
    const own = data!.concepts.filter((c) => c.document_id === id);
    const source = conceptMap(own);
    return source ? [{ id, title: own[0].document, source }] : [];
  });
  // one bar per state that has concepts; length compares counts on a single scale
  const spread = Object.keys(STATE_NAMES)
    .map((state) => ({ state, count: data?.concepts.filter((c) => c.state === state).length ?? 0 }))
    .filter((s) => s.count);
  const most = Math.max(1, ...spread.map((s) => s.count));
  const link = (c: Concept) => `#/doc/${c.document_id}/concept/${c.id}`;

  return (
    <div className="page-body">
      <header className="page-head">
        <h1>Your progress</h1>
        <p className="muted">What you have shown you know, and what to study next.</p>
      </header>
      <ErrorText>{error}</ErrorText>
      {!data && !error && <p className="muted">Loading…</p>}
      {data && (
        <>
          <div className="stats">
            <Stat
              label="Quiz accuracy"
              value={data.quiz_answers ? percent(data.quiz_correct / data.quiz_answers) : "–"}
              note={data.quiz_answers ? `${data.quiz_correct} of ${data.quiz_answers} correct` : "No quizzes yet"}
            />
            <Stat label="Concepts tracked" value={data.concepts.length} note={`across ${data.documents} on your shelf`} />
            <Stat label="Card reviews" value={data.reviews_this_week} note="in the last 7 days" />
            <Stat label="Cards due" value={data.cards_due} note="ready to review now" />
          </div>

          {!data.concepts.length && (
            <Empty icon={<ChartNoAxesColumn size={26} />} title="No concepts yet">
              <span className="muted">Open a document and use its Concepts panel to add some.</span>
            </Empty>
          )}

          {!!data.concepts.length && (
            <div className="columns">
              <section className="panel">
                <h2>Where your concepts stand</h2>
                <ul className="bars">
                  {spread.map((s) => (
                    <li key={s.state} title={`${STATE_NAMES[s.state]}: ${s.count}`}>
                      <span>{STATE_NAMES[s.state]}</span>
                      <span className="bar-track">
                        <span style={{ width: `${(s.count / most) * 100}%` }} />
                      </span>
                      <span className="bar-value">{s.count}</span>
                    </li>
                  ))}
                </ul>
              </section>
              {!!next?.length && (
                <section className="panel">
                  <h2>Study next</h2>
                  <ul className="next-list">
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
                </section>
              )}
            </div>
          )}

          {maps.map((m) => (
            <section className="panel" key={m.id} aria-label={`Concept map for ${m.title}`}>
              <h2>What builds on what in {m.title}</h2>
              <Diagram source={m.source} />
            </section>
          ))}

          {!!data.concepts.length && (
            <section className="panel">
              <h2>All concepts</h2>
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
                        <td className="estimate">
                          {c.answers ? (
                            <>
                              <Meter value={c.score} label={`Estimate for ${c.name}`} />
                              {percent(c.score)}
                            </>
                          ) : (
                            <span className="muted">No answers</span>
                          )}
                        </td>
                        <td>{c.confidence ? `${c.confidence} of 5` : <span className="muted">Not rated</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="muted">
                Estimates come only from your first answer to each quiz question. They are a study aid, not a validated
                measure of ability.
              </p>
            </section>
          )}
        </>
      )}
    </div>
  );
}
