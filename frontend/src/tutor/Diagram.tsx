import { useEffect, useId, useState } from "react";

/** Renders Mermaid source. Loaded on demand; strict mode blocks scripts and links. */
export default function Diagram({ source }: { source: string }) {
  const id = "d" + useId().replace(/\W/g, "");
  const [svg, setSvg] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    import("mermaid").then(async ({ default: mermaid }) => {
      mermaid.initialize({
        startOnLoad: false,
        securityLevel: "strict",
        theme: "base",
        themeVariables: {
          primaryColor: "#eef0fd",
          primaryBorderColor: "#4250c8",
          primaryTextColor: "#1b2042",
          lineColor: "#7a81a8",
          secondaryColor: "#e3f4f1",
          tertiaryColor: "#fff6cf",
        },
        fontFamily: "Figtree Variable, sans-serif",
      });
      try {
        const out = await mermaid.render(id, source);
        if (live) setSvg(out.svg);
      } catch {
        document.getElementById("d" + id)?.remove();
        if (live) setFailed(true);
      }
    });
    return () => void (live = false);
  }, [source, id]);

  if (failed)
    return (
      <div>
        <p className="error">The model wrote a diagram that cannot be drawn. Ask for it again.</p>
        <pre>{source}</pre>
      </div>
    );
  return (
    <figure className="diagram">
      <div role="img" aria-label="Diagram" dangerouslySetInnerHTML={{ __html: svg }} />
      {svg && (
        <a download="diagram.svg" href={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`}>
          Save as SVG
        </a>
      )}
    </figure>
  );
}
