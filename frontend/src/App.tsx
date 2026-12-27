import { useEffect, useState } from "react";
import { api } from "./api";
import AuthScreen from "./AuthScreen";
import Progress from "./learning/Progress";
import Review from "./learning/Review";
import Library from "./Library";
import Workspace from "./reader/Workspace";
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

  useEffect(() => {
    api<User>("/auth/me").then(setUser, () => setUser(null));
  }, []);

  if (user === undefined) return <p className="center muted">Loading…</p>;
  if (!user) return <AuthScreen onSignedIn={setUser} />;
  if (documentId)
    return (
      <Workspace key={hash} documentId={Number(documentId)} concept={conceptId ? Number(conceptId) : null} />
    );
  if (hash === "#/review") return <Review />;
  if (hash === "#/progress") return <Progress />;
  return (
    <Library
      user={user}
      onSignOut={async () => {
        await api("/auth/logout", "POST");
        setUser(null);
      }}
    />
  );
}
