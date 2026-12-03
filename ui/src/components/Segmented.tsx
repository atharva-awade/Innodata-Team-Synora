import { motion } from "motion/react";
import { LiquidGlass } from "../glass/LiquidGlass";

type Option = { value: string; label: string; count?: number };

const SEGMENT = 128;
const HEIGHT = 36;

/**
 * Tabs with a glass lens for a thumb. The lens slides over the labels and magnifies
 * the one under it, the way Apple's tab bars do. Segments share one width, so the
 * lens never changes size and its refraction map is computed once.
 *
 * `floating` turns the track into the same clear glass as the navigation, for a bar
 * that stays on screen while content scrolls underneath it. The lens is then a
 * sibling laid over the track rather than a child of it: glass inside glass only
 * sees its parent, while a lens on top sees the track, the labels and the page, as
 * a real lens would.
 */
export function Segmented({
  options,
  value,
  onChange,
  label,
  floating = false,
}: {
  options: Option[];
  value: string;
  onChange: (value: string) => void;
  label: string;
  floating?: boolean;
}) {
  const index = Math.max(0, options.findIndex((o) => o.value === value));
  const width = options.length * SEGMENT + 8;

  const tabs = options.map((option) => (
    <button
      key={option.value}
      role="tab"
      aria-selected={option.value === value}
      onClick={() => onChange(option.value)}
      className={`relative z-0 flex items-center justify-center gap-1.5 text-[13px] font-medium transition-colors duration-200 ${
        option.value === value ? "text-ink" : "text-ink-3 hover:text-ink-2"
      }`}
      style={{ width: SEGMENT, height: HEIGHT }}
    >
      {option.label}
      {option.count !== undefined && <span className="num text-[11px] text-ink-3">{option.count}</span>}
    </button>
  ));

  const lens = (
    <motion.div
      aria-hidden
      className="pointer-events-none absolute top-1 left-1 z-10"
      initial={false}
      animate={{ x: index * SEGMENT }}
      transition={{ type: "spring", stiffness: 420, damping: 34, mass: 0.8 }}
    >
      <LiquidGlass radius={11} bezel={11} size={{ width: SEGMENT, height: HEIGHT }} tint="rgb(255 255 255 / 0.22)" style={{ width: SEGMENT, height: HEIGHT }} />
    </motion.div>
  );

  if (floating) {
    return (
      <div className="relative inline-flex" style={{ width, height: HEIGHT + 8 }}>
        <LiquidGlass
          radius={16}
          bezel={12}
          size={{ width, height: HEIGHT + 8 }}
          className="p-1"
          style={{ width, height: HEIGHT + 8 }}
        >
          <div role="tablist" aria-label={label} className="flex">
            {tabs}
          </div>
        </LiquidGlass>
        {lens}
      </div>
    );
  }
  return (
    <div
      role="tablist"
      aria-label={label}
      className="relative inline-flex rounded-[14px] bg-[rgb(13_16_21_/_0.045)] p-1 shadow-[inset_0_0_0_1px_var(--color-line)]"
    >
      {tabs}
      {lens}
    </div>
  );
}
