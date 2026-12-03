import { motion } from "motion/react";
import { Tip } from "../glass/Tip";
import type { Report, TaskView } from "../types";
import { axisLabel, int, pct, short } from "../lib/format";
import { href } from "../lib/route";
import { ArrowRight, Check, Chip, Cross, Empty, Meter, SectionTitle } from "../components/ui";

export function decoyMarks(task: TaskView) {
  return (task.strength?.variants ?? []).filter((v) => v.kind === "decoy");
}

function totals(tasks: TaskView[]) {
  const runs = tasks.flatMap((t) => t.harbor?.runs ?? []);
  const mutants = tasks.flatMap((t) => (t.strength?.variants ?? []).filter((v) => v.kind === "mutant"));
  const counted = mutants.filter((v) => v.triage !== "equivalent" && v.triage !== "outside-contract");
  const decoys = tasks.flatMap(decoyMarks);
  return {
    matrixOk: runs.filter((r) => r.ok).length,
    matrixAll: runs.length,
    features: tasks.reduce((n, t) => n + (t.fail_to_pass?.length ?? 0), 0),
    killed: counted.filter((v) => v.status === "killed").length,
    counted: counted.length,
    mutants: mutants.length,
    decoysAligned: decoys.filter((d) => d.aligned).length,
    decoys: decoys.length,
    absent: tasks.filter((t) => t.upstream?.ok).length,
    regressions: Math.max(0, ...tasks.map((t) => t.metrics?.regression_tests ?? 0)),
  };
}

export function Portfolio({ report }: { report: Report }) {
  const { tasks, target } = report;
  const run = report.runs.at(-1);
  if (!tasks.length) {
    return (
      <Page>
        <Header report={report} />
        <Empty title="No tasks selected yet">
          Run <code className="font-mono">synora forge</code> to generate candidates, then{" "}
          <code className="font-mono">synora select</code> to choose the shipped set. This page fills in from the evidence files they write.
        </Empty>
      </Page>
    );
  }
  const t = totals(tasks);
  const stats = [
    { label: "Validation matrix", value: `${t.matrixOk}/${t.matrixAll}`, note: "nop scores 0.0, oracle 1.0" },
    { label: "Feature tests", value: int(t.features), note: "fail at base, pass with the patch" },
    { label: "Mutants caught", value: t.counted ? pct(t.killed / t.counted) : "–", note: `${t.killed} of ${t.counted} that a clause covers` },
    { label: "Decoys caught", value: `${t.decoysAligned}/${t.decoys}`, note: "by a test of the clause they break" },
    { label: "Absent upstream", value: `${t.absent}/${tasks.length}`, note: `feature tests fail on main ${short(run?.upstream_commit)}` },
    { label: "Regression tests", value: int(t.regressions), note: "must keep passing in every task" },
  ];

  return (
    <Page>
      <Header report={report} />

      <motion.section
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
        className="card grid grid-cols-2 overflow-hidden md:grid-cols-3 xl:grid-cols-6"
      >
        {stats.map((s, i) => (
          <div key={s.label} className={`px-5 py-5 ${i > 0 ? "border-l border-[var(--color-line)]" : ""} max-xl:[&:nth-child(4)]:border-l-0`}>
            <p className="eyebrow">{s.label}</p>
            <p className="num mt-2 text-[28px] leading-none font-semibold tracking-[-0.03em] text-ink">{s.value}</p>
            <p className="mt-2 text-[12px] leading-snug text-ink-3">{s.note}</p>
          </div>
        ))}
      </motion.section>

      <section className="mt-12">
        <SectionTitle
          title="Shipped tasks"
          detail={`Base ${target.name} ${target.tag} at ${short(target.commit)}. Each row links to the instruction, the tests, the kill matrix and the Harbor runs.`}
        />
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[980px] border-collapse text-left">
            <thead>
              <tr className="hairline text-[12px] text-ink-3">
                <th className="w-10 py-3 pl-5 font-medium">#</th>
                <th className="py-3 font-medium">Task</th>
                <th className="py-3 pl-4 text-right font-medium">Clauses</th>
                <th className="py-3 pl-6 text-right font-medium">Tests</th>
                <th className="py-3 pl-8 font-medium">Mutants caught</th>
                <th className="py-3 font-medium">Decoys</th>
                <th className="py-3 text-right font-medium">Patch covered</th>
                <th className="py-3 pl-6 font-medium">nop / oracle</th>
                {tasks.some((t) => t.difficulty) && <th className="py-3 pl-4 font-medium">Tier</th>}
                <th className="w-10" />
              </tr>
            </thead>
            <tbody>
              {tasks.map((task, index) => (
                <TaskRow key={task.slug} task={task} index={index} tiers={tasks.some((t) => t.difficulty)} />
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {report.portfolio && <Diversity report={report} />}
    </Page>
  );
}

function TaskRow({ task, index, tiers }: { task: TaskView; index: number; tiers: boolean }) {
  const m = task.metrics ?? {};
  const score = task.strength?.mutation_score ?? m.mutation_score ?? 0;
  const runs = task.harbor?.runs ?? [];
  const link = href({ page: "task", slug: task.slug, tab: "instruction" });
  return (
    <tr className="group hairline cursor-pointer transition-colors last:shadow-none hover:bg-sunken" onClick={() => (window.location.hash = link)}>
      <td className="num py-4 pl-5 align-top text-[13px] text-ink-3">{index + 1}</td>
      <td className="py-4 pr-4 align-top">
        <a href={link} className="text-[14px] font-medium text-ink group-hover:text-accent-ink">
          {task.title}
        </a>
        <div className="mt-1 flex items-center gap-2 text-[12px] text-ink-3">
          <span>{axisLabel(task.axis)}</span>
          <span className="text-ink-4">·</span>
          <span className="font-mono">{task.id}</span>
        </div>
      </td>
      <td className="num py-4 pl-4 text-right align-top text-[13px]">{m.clauses ?? task.contract?.clauses.length}</td>
      <td className="num py-4 pl-6 text-right align-top text-[13px] whitespace-nowrap">
        {task.fail_to_pass?.length}
        <span className="text-ink-3"> + {m.guard_tests ?? 0}</span>
      </td>
      <td className="py-4 pl-8 align-top">
        <div className="flex items-center gap-2.5">
          <Meter value={score} tone={score >= 0.9 ? "pass" : score >= 0.75 ? "accent" : "hold"} />
          <span className="num text-[13px]">{pct(score)}</span>
        </div>
        <p className="num mt-1 text-[12px] text-ink-3">
          {m.mutants_killed}/{m.mutants} raw
        </p>
      </td>
      <td className="py-4 align-top">
        <div className="flex items-center gap-1">
          {decoyMarks(task).map((d) => (
            <Tip
              key={d.id}
              content={
                <>
                  <span className="font-medium text-ink">Decoy for {d.clause}</span>
                  <span className="mt-0.5 block">{d.original}</span>
                  <span className={`mt-1 block text-[12px] ${d.status === "survived" ? "text-fail" : "text-ink-3"}`}>
                    {d.status === "survived" ? "No test noticed it." : d.aligned ? `Caught by a test of ${d.clause}.` : "Caught, by another clause's test."}
                  </span>
                </>
              }
            >
              <span
                className={`flex h-[20px] min-w-[26px] items-center justify-center rounded-md px-1 font-mono text-[10.5px] font-medium ${
                  d.status === "survived"
                    ? "bg-fail-tint text-fail"
                    : d.aligned
                      ? "bg-accent-tint text-accent-ink"
                      : "bg-sunken text-ink-2 shadow-[inset_0_0_0_1px_var(--color-line)]"
                }`}
              >
                {d.clause}
              </span>
            </Tip>
          ))}
        </div>
      </td>
      <td className="num py-4 text-right align-top text-[13px]">{pct(task.strength?.coverage.ratio ?? m.patch_coverage)}</td>
      <td className="py-4 pl-6 align-top">
        <div className="flex items-center gap-1.5">
          {runs.length ? (
            runs.map((run) => (
              <Tip
                key={run.agent}
                content={
                  <>
                    <span className="font-medium text-ink">Harbor {run.agent}</span>
                    <span className="mt-0.5 block">
                      Reward {run.rewards.map((r) => (r === null ? "none" : r.toFixed(1))).join(", ")}, expected {run.expected.toFixed(1)}.
                    </span>
                    <span className="mt-1 block text-[12px] text-ink-3">
                      {run.agent === "nop" ? "The untouched repository must score 0." : "The reference patch must score 1."}
                    </span>
                  </>
                }
              >
                <span
                  className={`num inline-flex h-[22px] items-center gap-1 rounded-md px-1.5 text-[12px] ${run.ok ? "bg-pass-tint text-pass" : "bg-fail-tint text-fail"}`}
                >
                  {run.ok ? <Check className="size-3" /> : <Cross className="size-3" />}
                  {run.rewards.map((r) => (r === null ? "null" : r.toFixed(1))).join(" ")}
                </span>
              </Tip>
            ))
          ) : (
            <span className="text-[12px] text-ink-3">not run</span>
          )}
        </div>
      </td>
      {tiers && (
        <td className="py-4 pl-4 align-top">
          {task.difficulty ? (
            <Tip
              content={
                <>
                  <span className="font-medium text-ink">Blind solver</span>
                  {task.difficulty.runs.map((run) => {
                    const graded = run.attempts.filter((a) => a.reward !== null);
                    const solved = graded.filter((a) => a.reward === 1).length;
                    return (
                      <span key={run.model} className="mt-0.5 block">
                        {run.model}: {solved} of {graded.length} solved
                      </span>
                    );
                  })}
                  <span className="mt-1 block text-[12px] text-ink-3">Harbor's gemini-cli agent, without the tests.</span>
                </>
              }
            >
              <Chip tone={task.difficulty.tier === "easy" ? "neutral" : "accent"}>{task.difficulty.tier}</Chip>
            </Tip>
          ) : (
            <span className="text-[12px] text-ink-3">–</span>
          )}
        </td>
      )}
      <td className="py-4 pr-4 align-top text-ink-4 group-hover:text-accent">
        <ArrowRight />
      </td>
    </tr>
  );
}

function Diversity({ report }: { report: Report }) {
  const portfolio = report.portfolio!;
  const names = portfolio.chosen;
  const titles = Object.fromEntries(report.tasks.map((t) => [t.slug, t.title]));
  return (
    <section className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div>
        <SectionTitle
          title="How different the five are"
          detail="Distance combines behaviour axis, the library symbols each patch lands in, the existing tests that exercise them, and clause vocabulary. 0 is the same task, 1 shares nothing."
        />
        <div className="card p-5">
          <div className="grid gap-[3px]" style={{ gridTemplateColumns: `minmax(150px, 2.2fr) repeat(${names.length}, minmax(0, 1fr))` }}>
            <span />
            {names.map((n, i) => (
              <Tip key={n} className="justify-center" content={<span className="font-medium text-ink">{titles[n]}</span>}>
                <span className="num pb-1 text-center text-[11px] text-ink-3">{i + 1}</span>
              </Tip>
            ))}
            {names.map((row, i) => (
              <Row key={row} label={`${i + 1}  ${titles[row] ?? row}`}>
                {names.map((col) => {
                  const d = portfolio.distance[row]?.[col] ?? 0;
                  const same = row === col;
                  const strength = same ? 0 : d;
                  const cell = (
                    <span
                      className="num flex h-9 w-full items-center justify-center rounded-[6px] text-[11.5px]"
                      style={{
                        background: same ? "var(--color-sunken)" : `color-mix(in oklab, var(--color-accent-5) ${Math.round(6 + strength * 78)}%, white)`,
                        color: same ? "var(--color-ink-4)" : strength > 0.62 ? "white" : "var(--color-ink)",
                      }}
                    >
                      {same ? "" : d.toFixed(2)}
                    </span>
                  );
                  return same ? (
                    <span key={col}>{cell}</span>
                  ) : (
                    <Tip
                      key={col}
                      className="w-full"
                      content={
                        <>
                          <span className="block font-medium text-ink">{titles[row]}</span>
                          <span className="block font-medium text-ink">{titles[col]}</span>
                          <span className="mt-1 block text-[12px] text-ink-3">
                            Distance {d.toFixed(2)}: {d >= 0.75 ? "little in common" : d >= 0.5 ? "some shared ground" : "close neighbours"}
                          </span>
                        </>
                      }
                    >
                      {cell}
                    </Tip>
                  );
                })}
              </Row>
            ))}
          </div>
        </div>
      </div>
      <div>
        <SectionTitle
          title="Order of selection"
          detail="Start from the strongest task, then repeatedly add the one whose closest chosen neighbour is farthest away."
          aside={<Chip tone="accent">closest pair {portfolio.min_distance.toFixed(2)}</Chip>}
        />
        <ol className="card divide-y divide-[var(--color-line)]">
          {portfolio.order.map((step, i) => (
            <li key={step.task} className="flex items-start gap-4 px-5 py-3.5">
              <span className="num mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full bg-sunken text-[12px] text-ink-2 shadow-[inset_0_0_0_1px_var(--color-line)]">
                {i + 1}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13.5px] font-medium text-ink">{titles[step.task] ?? step.task}</p>
                <p className="mt-0.5 text-[12px] text-ink-3">
                  {step.nearest ? (
                    <>
                      distance <span className="num text-ink-2">{step.distance_to_nearest?.toFixed(2)}</span> to the closest pick, {titles[step.nearest] ?? step.nearest}
                    </>
                  ) : (
                    "highest quality score, picked first"
                  )}
                </p>
              </div>
              <span className="num text-[12px] text-ink-3" title="quality score">
                q {step.quality.toFixed(2)}
              </span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <>
      <span className="truncate pr-3 text-[12px] leading-9 text-ink-2" title={label}>
        {label}
      </span>
      {children}
    </>
  );
}

export function Page({ children }: { children: React.ReactNode }) {
  return <main className="mx-auto w-full max-w-[1240px] px-4 pt-10 pb-24 sm:px-8">{children}</main>;
}

function Header({ report }: { report: Report }) {
  const shipped = report.tasks.map((t) => t.run_id).filter(Boolean);
  const runs = report.runs.filter((r) => !shipped.length || shipped.includes(r.run_id));
  const models = [...new Set(runs.flatMap((r) => [r.models.strong, r.models.fast]))];
  const source = runs.length
    ? `, from ${runs.length > 1 ? "runs" : "run"} ${listOf(runs.map((r) => r.run_id))} with ${listOf(models)}`
    : "";
  return (
    <header className="mb-10">
      <p className="eyebrow">
        {report.target.name} {report.target.tag} · {report.target.license}
      </p>
      <h1 className="mt-3 max-w-[22ch] text-[40px] leading-[1.05] font-semibold tracking-[-0.035em] text-ink sm:text-[48px]">
        {report.tasks.length || "No"} feature tasks, each checked against broken versions of itself.
      </h1>
      <p className="mt-4 max-w-[70ch] text-[15px] leading-relaxed text-ink-2">
        One contract per feature drives the instruction, the hidden tests and the reference patch, written by separate authors. Every number on these pages is read from
        the evidence files in the repository{source}.
      </p>
    </header>
  );
}

function listOf(items: string[]): string {
  return items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
}
