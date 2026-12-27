import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";

export default function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="library">
      <header className="bar">
        <a className="icon" href="#/" aria-label="Back to library" title="Back to library">
          <ArrowLeft size={18} />
        </a>
        <strong className="brand">Knowviya</strong>
      </header>
      <div className="shelf">
        <h1>{title}</h1>
        {children}
      </div>
    </main>
  );
}
