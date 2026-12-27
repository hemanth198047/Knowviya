import { useState, type FormEvent } from "react";
import { api } from "./api";
import { Brand, ErrorText } from "./components/ui";
import type { User } from "./types";

/** An illustration of the product's core gesture: mark a sentence, get it explained beside the page. */
function Specimen() {
  return (
    <div className="specimen" aria-hidden>
      <div className="sheet">
        <h3>How plants make food</h3>
        <p>Photosynthesis is the process by which green plants turn light energy into chemical energy.</p>
        <p>
          <mark>Chlorophyll is the pigment that absorbs light.</mark> It absorbs red and blue light strongly and
          reflects much of the green.
        </p>
        <p>The inputs are carbon dioxide and water. The outputs are glucose and oxygen.</p>
      </div>
      <div className="margin-note">
        <strong>In plain words</strong>
        <p>Chlorophyll is the part of a leaf that catches sunlight.</p>
        <span className="flow">
          <i>Light</i>
          <b />
          <i>Leaf</i>
          <b />
          <i>Food</i>
        </span>
      </div>
    </div>
  );
}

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
        <Brand />
        <h1>Understand every page you read</h1>
        <p>
          Mark the sentence you don’t follow. A tutor explains it from the pages around it, draws it, and checks that
          it stuck.
        </p>
        <Specimen />
      </section>
      <form className="auth-form" onSubmit={submit}>
        <h2>{isNew ? "Create your account" : "Welcome back"}</h2>
        <p className="muted">{isNew ? "Your documents stay private to you." : "Sign in to open your shelf."}</p>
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
        <button className="primary large" disabled={busy}>
          {isNew ? "Create account" : "Sign in"}
        </button>
        <button type="button" className="link" onClick={() => (setNew(!isNew), setError(""))}>
          {isNew ? "I already have an account" : "Create an account"}
        </button>
      </form>
    </main>
  );
}
