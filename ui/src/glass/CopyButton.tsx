import { useEffect, useState } from "react";
import { LiquidGlass } from "./LiquidGlass";

const WIDTH = 78;
const HEIGHT = 28;

/**
 * A small glass capsule that floats over a code block and copies its text.
 *
 * With `reveal`, it fades in while the pointer is over the enclosing `group/code`
 * block or the button has keyboard focus. The fade is on the glass element itself:
 * a fading ancestor would cut the glass off from the code behind it.
 */
export function CopyButton({ text, className = "", reveal = false }: { text: string; className?: string; reveal?: boolean }) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 1400);
    return () => window.clearTimeout(timer);
  }, [copied]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      // A page opened from disk may not get clipboard access; the text stays selectable.
    }
  };

  return (
    <button
      type="button"
      onClick={copy}
      aria-label={copied ? "Copied" : "Copy to clipboard"}
      className={`rounded-[14px] transition-transform duration-150 active:scale-[0.96] ${className}`}
    >
      <LiquidGlass
        as="span"
        radius={14}
        bezel={10}
        size={{ width: WIDTH, height: HEIGHT }}
        className={`flex items-center justify-center gap-1.5 text-[12px] font-medium text-ink-2 ${
          reveal ? "opacity-0 transition-opacity duration-200 group-hover/code:opacity-100 in-focus-visible:opacity-100" : ""
        }`}
        style={{ width: WIDTH, height: HEIGHT }}
      >
        {copied ? (
          <svg viewBox="0 0 16 16" className="size-3.5 text-pass" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M3.5 8.5l3 3 6-7" />
          </svg>
        ) : (
          <svg viewBox="0 0 16 16" className="size-3.5" aria-hidden fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round">
            <rect x="5.5" y="5.5" width="8" height="8" rx="2" />
            <path d="M10.5 3.5v-.5a1.5 1.5 0 0 0-1.5-1.5H4A1.5 1.5 0 0 0 2.5 3v5A1.5 1.5 0 0 0 4 9.5h.5" />
          </svg>
        )}
        {copied ? "Copied" : "Copy"}
      </LiquidGlass>
    </button>
  );
}
