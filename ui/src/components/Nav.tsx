import { LiquidGlass } from "../glass/LiquidGlass";
import { href, type Route } from "../lib/route";
import type { Source } from "../data";

const items: { page: Route["page"]; label: string; to: Route }[] = [
  { page: "portfolio", label: "Portfolio", to: { page: "portfolio" } },
  { page: "factory", label: "Factory", to: { page: "factory" } },
  { page: "evidence", label: "Evidence", to: { page: "evidence" } },
];

export function Nav({ route, source, connected, subject }: { route: Route; source: Source; connected: boolean; subject: string }) {
  const active = route.page === "task" ? "portfolio" : route.page;
  return (
    <div className="pointer-events-none sticky top-3 z-40 flex justify-center px-4">
      <LiquidGlass as="nav" radius={22} bezel={16} className="pointer-events-auto flex h-11 items-center gap-1 pr-1.5 pl-4">
        <a href="#/" aria-label="Taskwright" className="mr-1.5 flex items-center gap-2 text-[14px] font-semibold tracking-[-0.02em] text-ink sm:mr-3">
          <Mark />
          <span className="max-sm:hidden">Taskwright</span>
        </a>
        <span className="mr-2 hidden text-[12px] text-ink-3 md:inline">{subject}</span>
        {items.map((item) => (
          <a
            key={item.page}
            href={href(item.to)}
            aria-current={item.page === active ? "page" : undefined}
            className={`rounded-full px-2.5 py-1.5 text-[13px] font-medium transition-colors duration-200 sm:px-3 ${
              item.page === active ? "bg-[rgb(13_16_21_/_0.06)] text-ink" : "text-ink-2 hover:text-ink"
            }`}
          >
            {item.label}
          </a>
        ))}
        <span className="ml-1 flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[12px] text-ink-3">
          <span className={`size-1.5 rounded-full ${source === "live" ? (connected ? "bg-pass" : "bg-hold") : "bg-ink-4"}`} />
          <span className="max-sm:sr-only">{source === "live" ? (connected ? "Live" : "Reconnecting") : "Snapshot"}</span>
        </span>
      </LiquidGlass>
    </div>
  );
}

function Mark() {
  // Three clauses converging on one contract.
  return (
    <svg viewBox="0 0 20 20" className="size-[18px]" aria-hidden>
      <rect x="1" y="1" width="18" height="18" rx="6" fill="#0d1015" />
      <path d="M6 7h8M6 10h5.5M6 13h7" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="14.5" cy="10" r="1.4" fill="#7d99fb" />
    </svg>
  );
}
