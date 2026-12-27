import { useEffect, useState } from "react";
import { api } from "./api";
import AuthScreen from "./AuthScreen";
import Shell from "./components/Shell";
import Progress from "./learning/Progress";
import Review from "./learning/Review";
import Library from "./Library";
import Workspace from "./reader/Workspace";
import { useTheme } from "./theme";
import type { User } from "./types";

function useHash() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const update = () => setHash(location.hash);
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  return hash;
}

export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const hash = useHash();
  const [, documentId, conceptId] = hash.match(/^#\/doc\/(\d+)(?:\/concept\/(\d+))?$/) ?? [];
  useTheme(); // apply the saved theme before any screen is shown

  useEffect(() => {
    api<User>("/auth/me").then(setUser, () => setUser(null));
  }, []);

  if (user === undefined) return <p className="center muted">Loading…</p>;
  if (!user) return <AuthScreen onSignedIn={setUser} />;
  if (documentId)
    return (
      <Workspace key={hash} documentId={Number(documentId)} concept={conceptId ? Number(conceptId) : null} />
    );

  const current = hash === "#/review" || hash === "#/progress" ? hash : "#/";
  return (
    <Shell
      user={user}
      current={current}
      onSignOut={async () => {
        await api("/auth/logout", "POST");
        setUser(null);
      }}
    >
      {current === "#/review" ? <Review /> : current === "#/progress" ? <Progress /> : <Library user={user} />}
    </Shell>
  );
}
