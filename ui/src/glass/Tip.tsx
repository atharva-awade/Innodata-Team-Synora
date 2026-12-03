import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { LiquidGlass } from "./LiquidGlass";

type Place = { x: number; y: number; below: boolean };

const MARGIN = 12;
const MAX_WIDTH = 300;

/**
 * A small glass popover that explains the thing under the pointer. It replaces the
 * browser's own title tooltip, which is slow to appear and cannot be styled.
 *
 * It is the same clear, refracting glass as the navigation, with no blur: the table
 * or code underneath bends at the rim instead of turning into a frosted panel.
 */
export function Tip({ content, children, className = "" }: { content: ReactNode; children: ReactNode; className?: string }) {
  const anchor = useRef<HTMLSpanElement>(null);
  const timer = useRef<number | undefined>(undefined);
  const [place, setPlace] = useState<Place | null>(null);

  const show = useCallback(() => {
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      const box = anchor.current?.getBoundingClientRect();
      if (!box) return;
      const half = Math.min(MAX_WIDTH, window.innerWidth - 2 * MARGIN) / 2;
      const x = Math.min(Math.max(box.left + box.width / 2, MARGIN + half), window.innerWidth - MARGIN - half);
      const below = box.top < 96;
      setPlace({ x, y: below ? box.bottom + 8 : box.top - 8, below });
    }, 90);
  }, []);

  const hide = useCallback(() => {
    window.clearTimeout(timer.current);
    setPlace(null);
  }, []);

  useEffect(() => {
    if (!place) return;
    window.addEventListener("scroll", hide, { passive: true, capture: true });
    return () => window.removeEventListener("scroll", hide, { capture: true });
  }, [place, hide]);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  return (
    <span
      ref={anchor}
      className={`inline-flex ${className}`}
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
    >
      {children}
      {place &&
        createPortal(
          <div
            role="tooltip"
            className="pointer-events-none fixed z-50"
            style={{
              left: place.x,
              top: place.y,
              transform: `translate(-50%, ${place.below ? "0" : "-100%"})`,
              maxWidth: MAX_WIDTH,
              width: "max-content",
            }}
          >
            <LiquidGlass
              radius={12}
              bezel={10}
              className="tip-in px-3 py-2 text-[12.5px] leading-snug text-ink-2"
              style={{ transformOrigin: place.below ? "top center" : "bottom center" }}
            >
              {content}
            </LiquidGlass>
          </div>,
          document.body,
        )}
    </span>
  );
}
