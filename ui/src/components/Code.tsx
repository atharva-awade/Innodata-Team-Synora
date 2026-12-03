import { useEffect, useState } from "react";
import type { HighlighterCore, ShikiTransformer, ThemeRegistrationRaw } from "shiki/core";
import { CopyButton } from "../glass/CopyButton";

/** A quiet theme in the page's own palette: ink for code, cobalt for structure. */
const theme: ThemeRegistrationRaw = {
  name: "synora-light",
  type: "light",
  settings: [
    { settings: { foreground: "#1b2029", background: "#00000000" } },
    { scope: ["comment", "punctuation.definition.comment"], settings: { foreground: "#8a93a1", fontStyle: "italic" } },
    { scope: ["keyword", "storage", "keyword.control", "storage.type", "keyword.operator.logical"], settings: { foreground: "#1f45d6" } },
    { scope: ["string", "string.quoted", "punctuation.definition.string"], settings: { foreground: "#0f7a47" } },
    { scope: ["constant.numeric", "constant.language"], settings: { foreground: "#b2560c" } },
    { scope: ["entity.name.function", "support.function", "meta.function-call.generic"], settings: { foreground: "#0d1015", fontStyle: "" } },
    { scope: ["entity.name.class", "support.class", "entity.name.type"], settings: { foreground: "#7a3fc2" } },
    { scope: ["variable.parameter", "meta.function.parameters"], settings: { foreground: "#3d4552" } },
    { scope: ["entity.name.function.decorator", "meta.function.decorator"], settings: { foreground: "#1f45d6" } },
    { scope: ["markup.inserted", "punctuation.definition.inserted"], settings: { foreground: "#12804a" } },
    { scope: ["markup.deleted", "punctuation.definition.deleted"], settings: { foreground: "#cf3a3a" } },
    { scope: ["meta.diff.range", "meta.diff.header", "meta.diff.index"], settings: { foreground: "#868e9b" } },
  ],
};

let highlighter: Promise<HighlighterCore> | null = null;

function load(): Promise<HighlighterCore> {
  highlighter ??= (async () => {
    const [{ createHighlighterCore }, { createJavaScriptRegexEngine }] = await Promise.all([
      import("shiki/core"),
      import("shiki/engine/javascript"),
    ]);
    return createHighlighterCore({
      themes: [theme],
      langs: [import("@shikijs/langs/python"), import("@shikijs/langs/diff"), import("@shikijs/langs/shellsession")],
      engine: createJavaScriptRegexEngine(),
    });
  })();
  return highlighter;
}

type Props = {
  code: string;
  lang: "python" | "diff" | "console";
  /** 1-based line numbers to emphasise. */
  lit?: Set<number>;
  /** 1-based line numbers marked as not executed. */
  missed?: Set<number>;
  /** Show line numbers starting here; omit for none. */
  firstLine?: number;
  className?: string;
  /** Float a glass copy button over the block, shown while the pointer is on it. */
  copy?: boolean;
};

export function Code({ copy = false, ...props }: Props) {
  if (!copy) return <Highlighted {...props} />;
  return (
    <div className="group/code relative">
      <Highlighted {...props} />
      <CopyButton text={props.code} reveal className="absolute top-2.5 right-2.5" />
    </div>
  );
}

function Highlighted({ code, lang, lit, missed, firstLine, className = "" }: Omit<Props, "copy">) {
  const [html, setHtml] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    const transformer: ShikiTransformer = {
      line(node, line) {
        const classes = ["line"];
        if (lit?.has(line)) classes.push("is-lit");
        if (missed?.has(line)) classes.push("is-missed");
        if (lang === "diff") {
          const first = code.split("\n")[line - 1]?.[0];
          if (first === "+" && !code.split("\n")[line - 1]?.startsWith("+++")) classes.push("is-add");
          if (first === "-" && !code.split("\n")[line - 1]?.startsWith("---")) classes.push("is-del");
        }
        node.properties.class = classes.join(" ");
        if (firstLine !== undefined) node.properties["data-n"] = String(firstLine + line - 1);
      },
    };
    void load().then((h) => {
      if (!alive) return;
      setHtml(
        h.codeToHtml(code, {
          lang: lang === "console" ? "shellsession" : lang,
          theme: "synora-light",
          transformers: [transformer],
        }),
      );
    });
    return () => {
      alive = false;
    };
  }, [code, lang, lit, missed, firstLine]);

  const numbered = firstLine !== undefined ? "numbered" : "";
  if (html === null) {
    return (
      <div className={`code-block ${numbered} ${className}`}>
        <pre>
          <code>{code}</code>
        </pre>
      </div>
    );
  }
  return <div className={`code-block ${numbered} ${className}`} dangerouslySetInnerHTML={{ __html: html }} />;
}
