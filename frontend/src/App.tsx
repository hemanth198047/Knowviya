import { useEffect, useState } from "react";
import { api } from "./api";
import AuthScreen from "./AuthScreen";
import Library from "./Library";
import Workspace from "./reader/Workspace";
import type { User } from "./types";

function useRoute() {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const update = () => setHash(location.hash);
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);
  const match = hash.match(/^#\/doc\/(\d+)$/);
  return match ? Number(match[1]) : null;
}

export default function App() {
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const documentId = useRoute();

  useEffect(() => {
    api<User>("/auth/me").then(setUser, () => setUser(null));
  }, []);

  if (user === undefined) return <p className="center muted">Loading…</p>;
  if (!user) return <AuthScreen onSignedIn={setUser} />;
  if (documentId) return <Workspace key={documentId} documentId={documentId} />;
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
