import * as pdfjs from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { ErrorText } from "../components/ui";
import type { Highlight, Jump } from "../types";
import { squash } from "./text";

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;

type Props = {
  url: string;
  /** multiplier on top of fit-to-width */
  zoom: number;
  highlights: Highlight[];
  activeId: number | null;
  onOpen: (id: number) => void;
  jump: Jump | null;
  onPage: (page: number) => void;
};

/** Marks the text-layer spans that contain the start of a cited passage. */
function flashText(layer: HTMLElement, snippet: string) {
  let joined = "";
  const spans = [...layer.querySelectorAll("span")].map((el) => {
    const from = joined.length;
    joined += squash(el.textContent ?? "");
    return { el, from, to: joined.length };
  });
  const needle = squash(snippet).slice(0, 120);
  const at = joined.indexOf(needle);
  if (at < 0) return;
  const hit = spans.filter((s) => s.to > at && s.from < at + needle.length);
  hit[0]?.el.scrollIntoView({ block: "center" });
  hit.forEach((s) => s.el.classList.add("flash"));
  setTimeout(() => hit.forEach((s) => s.el.classList.remove("flash")), 2500);
}

type PageProps = Omit<Props, "url" | "onPage" | "zoom"> & {
  pdf: pdfjs.PDFDocumentProxy;
  number: number;
  size: number[];
  scale: number;
};

function Page(props: PageProps) {
  const { pdf, number, scale, size, highlights, activeId, onOpen, jump } = props;
  const holder = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [dims, setDims] = useState(size);
  const [drawn, setDrawn] = useState(0);

  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => setNear(entry.isIntersecting), { rootMargin: "1200px 0px" });
    observer.observe(holder.current!);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!near) return;
    let cancelled = false;
    let task: pdfjs.RenderTask | undefined;
    let text: pdfjs.TextLayer | undefined;
    (async () => {
      const page = await pdf.getPage(number);
      if (cancelled) return;
      const base = page.getViewport({ scale: 1 });
      setDims([base.width, base.height]);
      const viewport = page.getViewport({ scale });
      const ratio = window.devicePixelRatio || 1;
      const el = canvas.current!;
      el.width = Math.floor(viewport.width * ratio);
      el.height = Math.floor(viewport.height * ratio);
      task = page.render({ canvas: el, viewport, transform: [ratio, 0, 0, ratio, 0, 0] });
      await task.promise;
      layer.current!.replaceChildren();
      text = new pdfjs.TextLayer({
        textContentSource: page.streamTextContent(),
        container: layer.current!,
        viewport,
      });
      await text.render();
      if (!cancelled) setDrawn((n) => n + 1);
    })().catch((e) => e?.name !== "RenderingCancelledException" && !cancelled && console.error(e));
    return () => {
      cancelled = true;
      task?.cancel();
      text?.cancel();
    };
  }, [near, pdf, number, scale]);

  useEffect(() => {
    if (jump?.page !== number) return;
    holder.current!.scrollIntoView({ block: "start" });
  }, [jump, number]);

  useEffect(() => {
    if (jump?.page === number && jump.snippet && drawn) flashText(layer.current!, jump.snippet);
  }, [jump, number, drawn]);

  const style = {
    width: dims[0] * scale,
    height: dims[1] * scale,
    "--total-scale-factor": scale,
    "--scale-round-x": "1px",
    "--scale-round-y": "1px",
  } as CSSProperties;

  return (
    <div className="pdf-page" data-page={number} ref={holder} style={style}>
      {near && <canvas ref={canvas} style={{ width: "100%", height: "100%" }} />}
      {near && <div className="textLayer" ref={layer} />}
      {highlights.flatMap((h) =>
        h.rects
          .filter((r) => r.page === number)
          .map((r, i) => (
            <div
              key={`${h.id}-${i}`}
              className={`pdf-mark ${h.id === activeId ? "active" : ""}`}
              style={{ left: `${r.x * 100}%`, top: `${r.y * 100}%`, width: `${r.w * 100}%`, height: `${r.h * 100}%` }}
              onClick={() => onOpen(h.id)}
            />
          )),
      )}
    </div>
  );
}

export default function PdfView({ url, zoom, onPage, ...rest }: Props) {
  const [loaded, setLoaded] = useState<{ pdf: pdfjs.PDFDocumentProxy; size: number[] } | null>(null);
  const [error, setError] = useState("");
  const [width, setWidth] = useState(0);
  const root = useRef<HTMLDivElement>(null);
  const frame = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let timer: number;
    const observer = new ResizeObserver(([entry]) => {
      clearTimeout(timer);
      const next = Math.floor(entry.contentRect.width);
      timer = window.setTimeout(() => setWidth(next), 150);
    });
    observer.observe(frame.current!);
    return () => (clearTimeout(timer), observer.disconnect());
  }, []);

  useEffect(() => {
    const task = pdfjs.getDocument({
      url,
      cMapUrl: "/pdfjs/cmaps/",
      standardFontDataUrl: "/pdfjs/standard_fonts/",
      wasmUrl: "/pdfjs/wasm/",
    });
    task.promise
      .then(async (pdf) => {
        const first = (await pdf.getPage(1)).getViewport({ scale: 1 });
        setLoaded({ pdf, size: [first.width, first.height] });
      })
      .catch(() => setError("This PDF could not be displayed."));
    return () => void task.destroy();
  }, [url]);

  useEffect(() => {
    if (!loaded || !root.current) return;
    const visible = new Map<number, number>();
    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) visible.set(Number((e.target as HTMLElement).dataset.page), e.intersectionRect.height);
        const best = [...visible].sort((a, b) => b[1] - a[1])[0];
        if (best?.[1]) onPage(best[0]);
      },
      { threshold: [0, 0.25, 0.5, 0.75, 1] },
    );
    root.current!.querySelectorAll("[data-page]").forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, [loaded, onPage, width > 0]);

  const scale = loaded && width ? Math.min(1.6, width / loaded.size[0]) * zoom : 0;
  return (
    <div ref={frame}>
      <ErrorText>{error}</ErrorText>
      {!scale && !error && <p className="muted">Opening PDF…</p>}
      {!!scale && (
        <div className="pages" ref={root}>
          {Array.from({ length: loaded!.pdf.numPages }, (_, i) => (
            <Page key={i} number={i + 1} pdf={loaded!.pdf} size={loaded!.size} scale={scale} {...rest} />
          ))}
        </div>
      )}
    </div>
  );
}
