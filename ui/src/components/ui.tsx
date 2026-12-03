import type { ReactNode } from "react";

type IconProps = { className?: string };

export const Check = ({ className = "size-3.5" }: IconProps) => (
  <svg viewBox="0 0 16 16" className={className} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3.5 8.5l3 3 6-7" />
  </svg>
);

export const Cross = ({ className = "size-3.5" }: IconProps) => (
  <svg viewBox="0 0 16 16" className={className} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
    <path d="M4.5 4.5l7 7M11.5 4.5l-7 7" />
  </svg>
);

export const Dash = ({ className = "size-3.5" }: IconProps) => (
  <svg viewBox="0 0 16 16" className={className} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
    <path d="M4.5 8h7" />
  </svg>
);

export const ArrowRight = ({ className = "size-3.5" }: IconProps) => (
  <svg viewBox="0 0 16 16" className={className} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d="M3 8h10M9 4l4 4-4 4" />
  </svg>
);

export const ArrowLeft = ({ className = "size-3.5" }: IconProps) => (
  <svg viewBox="0 0 16 16" className={className} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
    <path d="M13 8H3M7 4L3 8l4 4" />
  </svg>
);

export type Tone = "pass" | "fail" | "hold" | "neutral" | "accent";

const toneClass: Record<Tone, string> = {
  pass: "bg-pass-tint text-pass",
  fail: "bg-fail-tint text-fail",
  hold: "bg-hold-tint text-hold",
  neutral: "bg-sunken text-ink-2 shadow-[inset_0_0_0_1px_var(--color-line)]",
  accent: "bg-accent-tint text-accent-ink",
};

export function Chip({ tone = "neutral", children, className = "" }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex h-[22px] items-center gap-1 rounded-full px-2 text-[12px] font-medium whitespace-nowrap ${toneClass[tone]} ${className}`}>
      {children}
    </span>
  );
}

export function Verdict({ ok, label }: { ok: boolean | null | undefined; label?: string }) {
  if (ok === null || ok === undefined)
    return (
      <Chip>
        <Dash /> {label ?? "not run"}
      </Chip>
    );
  return ok ? (
    <Chip tone="pass">
      <Check /> {label ?? "pass"}
    </Chip>
  ) : (
    <Chip tone="fail">
      <Cross /> {label ?? "fail"}
    </Chip>
  );
}

/** A thin horizontal gauge. `value` is a fraction. */
export function Meter({ value, tone = "accent", className = "" }: { value: number; tone?: "accent" | "pass" | "hold"; className?: string }) {
  const fill = tone === "pass" ? "bg-pass" : tone === "hold" ? "bg-hold" : "bg-accent";
  return (
    <span className={`relative inline-block h-1.5 w-16 overflow-hidden rounded-full bg-[var(--color-line)] ${className}`}>
      <span className={`absolute inset-y-0 left-0 rounded-full ${fill}`} style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </span>
  );
}

export function SectionTitle({ title, detail, aside }: { title: string; detail?: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-4 flex items-end justify-between gap-6">
      <div>
        <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink">{title}</h2>
        {detail && <p className="mt-1 max-w-[68ch] text-[13px] text-ink-3">{detail}</p>}
      </div>
      {aside}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card flex flex-col items-start gap-2 px-6 py-8">
      <p className="text-[14px] font-medium text-ink">{title}</p>
      {children && <div className="max-w-[60ch] text-[13px] text-ink-3">{children}</div>}
    </div>
  );
}

export function Mono({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <code className={`font-mono text-[12.5px] text-ink-2 ${className}`}>{children}</code>;
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-[var(--color-line)] ${className}`} />;
}
