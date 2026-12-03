import { AnimatePresence, motion } from "motion/react";
import { useMemo, useState } from "react";
import { Chip, Empty, Mono, SectionTitle } from "../components/ui";
import { eventKey } from "../data";
import { axisLabel, clock, int } from "../lib/format";
import { href } from "../lib/route";
import type { LedgerEvent, Report, RunManifest } from "../types";
import { Page } from "./Portfolio";

const STAGE_TONE: Record<string, "accent" | "pass" | "fail" | "hold" | "neutral"> = {
  gate: "accent",
  candidate: "neutral",
  repair: "hold",
  referee: "hold",
  model: "neutral",
  harbor: "pass",
  solver: "accent",
  review: "accent",
  contract: "neutral",
};

const pct = (x: number) => `${Math.round(x * 100)}%`;

function barText(run: RunManifest): string {
  const bar = run.bar;
  if (!bar) return "";
  const parts = [`tests kill ${pct(bar.mutation_floor)} of in-contract mutants`];
  if (bar.coverage_floor) parts.push(`run ${pct(bar.coverage_floor)} of the patch`);
  if (bar.decoy_floor) parts.push(`reject ${pct(bar.decoy_floor)} of clause decoys`);
  const size = bar.min_patch_lines ? `; patches add at least ${bar.min_patch_lines} library lines` : "";
  const hard = run.ambition === "hard" ? " Ideas asked to span several modules." : "";
  return `Bar: ${parts.join(", ")}${size}.${hard}`;
}

function summary(e: LedgerEvent): string {
  const d = e.data;
  switch (`${e.stage}.${e.kind}`) {
    case "ideate.chosen":
      return `proposed "${d.title}" on ${axisLabel(String(d.axis))}`;
    case "ideate.dropped":
      return `dropped: ${d.reason}`;
    case "contract.drafted":
      return `contract with ${d.clauses} clauses`;
    case "repair.round":
      return `round ${d.round}: ${(d.actions as string[]).join(", ") || "no change"}`;
    case "referee.ruling":
      return `referee sends it to the ${d.side} side (${(d.clauses as string[]).join(", ")})`;
    case "gate.execution_passed":
      return `fail-to-pass, guards and regressions hold (round ${d.round})`;
    case "gate.strength":
      return `${d.mutants} mutants, ${Math.round(Number(d.mutation_score) * 100)}% caught; decoys ${d.decoys_killed}/${d.decoys}; patch ${Math.round(Number(d.patch_coverage) * 100)}% executed`;
    case "gate.order":
      return (d.unstable as string[]).length ? `order dependent: ${(d.unstable as string[]).length} tests` : `stable under ${(d.seeds as number[]).length} shuffled orders`;
    case "gate.upstream":
      return d.ok ? `absent on main ${String(d.commit).slice(0, 7)}` : `already on main: ${(d.passing_upstream as string[]).length} tests pass`;
    case "review.ruled":
      return (d.flags as string[]).length
        ? `maintainer review flags ${(d.flags as string[]).join(", ").replaceAll("_", " ")}`
        : `maintainer review clean, realism ${d.realism}/5`;
    case "contract.clauses_retired":
      return `retired ${(d.clauses as string[]).join(", ")}: already true of the library`;
    case "gate.guards_dropped":
      return `dropped ${(d.tests as string[]).length} guard tests that fail on the unmodified library`;
    case "model.quota_wait":
      return `daily quota reached on ${d.model}; waiting ${Math.round(Number(d.seconds) / 60)} min for the reset`;
    case "candidate.accepted":
      return "accepted";
    case "candidate.rejected":
      return `rejected at ${d.gate ?? "a gate"}: ${d.reason}`;
    case "model.call":
      return `${d.role} on ${d.model}: ${int(Number(d.input_tokens))} in, ${int(Number(d.output_tokens))} out`;
    case "harbor.validated":
      return `harbor ${d.ok ? "matrix as expected" : "matrix off"}: ${JSON.stringify(d.rewards)}`;
    case "solver.assessed":
      return `blind solver: ${d.tier}`;
    default:
      return Object.entries(d)
        .slice(0, 3)
        .map(([k, v]) => `${k} ${typeof v === "object" ? JSON.stringify(v) : v}`)
        .join(", ");
  }
}

export function Factory({ report, fresh }: { report: Report; fresh: Set<string> }) {
  const [hideModel, setHideModel] = useState(true);
  const events = useMemo(
    () => [...report.ledger].reverse().filter((e) => !(hideModel && e.stage === "model")),
    [report.ledger, hideModel],
  );
  const max = Math.max(1, ...report.funnel.map((f) => f.count));
  const rejected = report.candidates.filter((c) => c.status === "rejected");
  const accepted = report.candidates.filter((c) => c.status === "accepted");
  const usage = report.usage;

  return (
    <Page>
      <header className="mb-10">
        <p className="eyebrow">Factory</p>
        <h1 className="mt-3 text-[34px] leading-[1.1] font-semibold tracking-[-0.03em]">From proposal to shipped task</h1>
        <p className="mt-3 max-w-[70ch] text-[15px] text-ink-2">
          Every candidate passes the same gates in the same order. The ones that fail are kept with the reason, because a rejected task is evidence too.
        </p>
      </header>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
        <div>
          <SectionTitle title="Gate funnel" detail="Candidates still standing after each gate." />
          <div className="card flex flex-col gap-3 p-6">
            {report.funnel.map((row, i) => (
              <div key={row.stage} className="grid grid-cols-[180px_minmax(0,1fr)_36px] items-center gap-4">
                <span className="text-[13px] text-ink-2">{row.stage}</span>
                <span className="relative h-6 overflow-hidden rounded-md bg-sunken">
                  <motion.span
                    className={`absolute inset-y-0 left-0 rounded-md ${row.stage === "selected" ? "bg-accent" : "bg-accent-3"}`}
                    initial={{ width: 0 }}
                    animate={{ width: `${(row.count / max) * 100}%` }}
                    transition={{ duration: 0.7, delay: i * 0.05, ease: [0.22, 1, 0.36, 1] }}
                  />
                </span>
                <span className="num text-right text-[13px] font-medium">{row.count}</span>
              </div>
            ))}
          </div>
        </div>
        <div>
          <SectionTitle title="Model use" detail="Totals across the runs in this report. Replays answer from the cassette and cost nothing." />
          <div className="card grid grid-cols-2 gap-px overflow-hidden bg-[var(--color-line)]">
            {[
              ["Live calls", usage.calls],
              ["From cassette", usage.cached],
              ["Input tokens", usage.input_tokens],
              ["Output tokens", usage.output_tokens],
              ["Thinking tokens", usage.thinking_tokens],
              ["Runs", report.runs.length],
            ].map(([label, value]) => (
              <div key={label as string} className="bg-surface px-5 py-4">
                <p className="eyebrow">{label}</p>
                <p className="num mt-1.5 text-[20px] font-semibold tracking-[-0.02em]">{int(value as number | undefined)}</p>
              </div>
            ))}
          </div>
          {report.runs.map((run) => (
            <p key={run.run_id} className="mt-3 text-[12px] text-ink-3">
              Run <Mono>{run.run_id}</Mono>: {run.models.strong} for authoring, {run.models.fast} for referee and decoys.{" "}
              {barText(run)}
            </p>
          ))}
        </div>
      </section>

      <section className="mt-12">
        <SectionTitle title="Candidates not shipped" detail="Rejected with the gate that stopped them, or accepted but left out by portfolio selection." />
        {rejected.length + accepted.length === 0 ? (
          <Empty title="Every candidate in these runs was shipped" />
        ) : (
          <div className="card divide-y divide-[var(--color-line)]">
            {[...rejected, ...accepted].map((c) => (
              <a key={c.slug} href={href({ page: "task", slug: c.slug, tab: "proof" })} className="flex items-start gap-4 px-5 py-3.5 transition-colors hover:bg-sunken">
                <div className="min-w-0 flex-1">
                  <p className="text-[13.5px] font-medium text-ink">{c.title}</p>
                  <p className="mt-0.5 text-[12.5px] text-ink-3">
                    {c.status === "rejected"
                      ? c.reason
                      : c.review?.flags.length
                        ? `passed every gate; maintainer review: ${c.review.notes}`
                        : report.portfolio?.below_bar?.[c.slug]?.length
                          ? `passed its run's gates; below the strictest bar in play: ${report.portfolio.below_bar[c.slug].join("; ")}`
                          : "passed every gate; another task covered the same ground"}
                  </p>
                </div>
                <span className="text-[12px] text-ink-3">{axisLabel(c.axis)}</span>
                {c.status === "rejected" ? (
                  <Chip tone="fail">{c.gate || "rejected"}</Chip>
                ) : c.review?.flags.length ? (
                  <Chip tone="hold">review flagged</Chip>
                ) : report.portfolio?.below_bar?.[c.slug]?.length ? (
                  <Chip tone="hold">below bar</Chip>
                ) : (
                  <Chip>not selected</Chip>
                )}
              </a>
            ))}
          </div>
        )}
      </section>

      <section className="mt-12">
        <SectionTitle
          title="Ledger"
          detail="Every stage appends to runs/<id>/ledger.jsonl. Newest first."
          aside={
            <label className="flex cursor-pointer items-center gap-2 text-[12.5px] text-ink-2 select-none">
              <input type="checkbox" checked={!hideModel} onChange={(e) => setHideModel(!e.target.checked)} className="accent-[var(--color-accent)]" />
              include model calls
            </label>
          }
        />
        {events.length === 0 ? (
          <Empty title="No events yet">They appear here as soon as a run starts.</Empty>
        ) : (
          <ol className="card max-h-[640px] overflow-y-auto font-mono text-[12px]">
            <AnimatePresence initial={false}>
              {events.slice(0, 400).map((e) => {
                const key = eventKey(e);
                return (
                  <motion.li
                    key={key}
                    layout
                    initial={fresh.has(key) ? { opacity: 0, backgroundColor: "#eef2ff" } : false}
                    animate={{ opacity: 1, backgroundColor: "rgba(255,255,255,0)" }}
                    transition={{ duration: 1.2 }}
                    className="grid grid-cols-[76px_96px_minmax(0,220px)_minmax(0,1fr)] items-baseline gap-4 border-b border-[var(--color-line)] px-5 py-2 last:border-0"
                  >
                    <span className="num text-ink-3">{clock(e.ts)}</span>
                    <span>
                      <Chip tone={STAGE_TONE[e.stage] ?? "neutral"} className="font-sans">
                        {e.stage}
                      </Chip>
                    </span>
                    <span className="truncate text-ink-2">{e.task ?? ""}</span>
                    <span className="font-sans text-[12.5px] text-ink-2">{summary(e)}</span>
                  </motion.li>
                );
              })}
            </AnimatePresence>
          </ol>
        )}
      </section>
    </Page>
  );
}
