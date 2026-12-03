import { Fragment, type ReactNode } from "react";
import { Code } from "./Code";

/** Inline `code` and **bold**; everything else is text. */
function inline(text: string): ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((part, i) => {
    if (part.startsWith("`") && part.endsWith("`")) return <code key={i}>{part.slice(1, -1)}</code>;
    if (part.startsWith("**") && part.endsWith("**")) return <strong key={i} className="font-semibold text-ink">{part.slice(2, -2)}</strong>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

type Block =
  | { kind: "h"; level: number; text: string }
  | { kind: "p"; text: string }
  | { kind: "ol" | "ul"; items: string[] }
  | { kind: "code"; lang: string; code: string };

function parse(source: string): Block[] {
  const lines = source.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i += 1;
      continue;
    }
    const fence = line.match(/^```(\w*)/);
    if (fence) {
      const body: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].startsWith("```")) body.push(lines[i++]);
      i += 1;
      blocks.push({ kind: "code", lang: fence[1] || "text", code: body.join("\n") });
      continue;
    }
    const heading = line.match(/^(#{1,4})\s+(.*)/);
    if (heading) {
      blocks.push({ kind: "h", level: heading[1].length, text: heading[2] });
      i += 1;
      continue;
    }
    const list = line.match(/^(\d+\.|[-*])\s+/);
    if (list) {
      const kind = /\d/.test(list[1]) ? "ol" : "ul";
      const items: string[] = [];
      while (i < lines.length && /^(\d+\.|[-*])\s+/.test(lines[i])) {
        let item = lines[i].replace(/^(\d+\.|[-*])\s+/, "");
        i += 1;
        while (i < lines.length && /^\s{2,}\S/.test(lines[i])) item += " " + lines[i++].trim();
        items.push(item);
      }
      blocks.push({ kind, items });
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|```|\d+\.\s|[-*]\s)/.test(lines[i])) para.push(lines[i++]);
    blocks.push({ kind: "p", text: para.join(" ") });
  }
  return blocks;
}

export function Markdown({ source }: { source: string }) {
  return (
    <div className="prose-instruction">
      {parse(source).map((block, i) => {
        switch (block.kind) {
          case "h":
            return block.level === 1 ? <h1 key={i}>{inline(block.text)}</h1> : <h2 key={i}>{inline(block.text)}</h2>;
          case "p":
            return <p key={i}>{inline(block.text)}</p>;
          case "ol":
            return (
              <ol key={i}>
                {block.items.map((item, j) => (
                  <li key={j}>{inline(item)}</li>
                ))}
              </ol>
            );
          case "ul":
            return (
              <ul key={i}>
                {block.items.map((item, j) => (
                  <li key={j}>{inline(item)}</li>
                ))}
              </ul>
            );
          case "code":
            return (
              <div key={i} className="my-2 overflow-hidden rounded-xl bg-sunken shadow-[inset_0_0_0_1px_var(--color-line)]">
                <Code code={block.code} lang={block.lang === "console" ? "console" : "python"} copy />
              </div>
            );
        }
      })}
    </div>
  );
}
