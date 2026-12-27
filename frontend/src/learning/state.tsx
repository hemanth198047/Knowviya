export const STATE_NAMES: Record<string, string> = {
  not_started: "Not started",
  encountered: "Encountered",
  learning: "Learning",
  partial: "Partly understood",
  practicing: "Practising",
  proficient: "Proficient",
  mastered: "Mastered for now",
  revision: "Needs revision",
};

export function StateBadge({ state }: { state: string }) {
  return <span className={`badge badge-${state}`}>{STATE_NAMES[state] ?? state}</span>;
}

export const percent = (score: number) => `${Math.round(score * 100)}%`;
