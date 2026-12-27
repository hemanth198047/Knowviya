import { useState, type FormEvent } from "react";
import { api } from "./api";
import { ErrorText } from "./components/ui";
import type { User } from "./types";

export default function AuthScreen({ onSignedIn }: { onSignedIn: (user: User) => void }) {
  const [isNew, setNew] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    try {
      onSignedIn(await api<User>(isNew ? "/auth/register" : "/auth/login", "POST", data));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth">
      <section className="auth-intro">
        <h1>Knowviya</h1>
        <p className="tagline">Read anything. Understand everything. Master what you learn.</p>
        <p className="specimen">
          Open a book or paper, then <mark>mark the sentence you don’t follow</mark>. A tutor explains it from the pages
          around it, draws it, and checks that it stuck.
        </p>
      </section>
      <form className="auth-form" onSubmit={submit}>
        <h2>{isNew ? "Create your account" : "Sign in"}</h2>
        {isNew && (
          <label>
            Your name
            <input name="name" required maxLength={100} autoComplete="name" />
          </label>
        )}
        <label>
          Email
          <input name="email" type="email" required autoComplete="email" />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            required
            minLength={isNew ? 10 : undefined}
            autoComplete={isNew ? "new-password" : "current-password"}
          />
          {isNew && <span className="muted">At least 10 characters.</span>}
        </label>
        <ErrorText>{error}</ErrorText>
        <button className="primary" disabled={busy}>
          {isNew ? "Create account" : "Sign in"}
        </button>
        <button type="button" className="link" onClick={() => (setNew(!isNew), setError(""))}>
          {isNew ? "I already have an account" : "Create an account"}
        </button>
      </form>
    </main>
  );
}
