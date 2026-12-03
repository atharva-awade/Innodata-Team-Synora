import { AnimatePresence, motion } from "motion/react";
import { useMemo, useState } from "react";
import { Code } from "../components/Code";
import { Markdown } from "../components/Markdown";
import { Segmented } from "../components/Segmented";
import { Tip } from "../glass/Tip";
import { ArrowLeft, Check, Chip, Cross, Empty, Meter, Mono, SectionTitle, Verdict } from "../components/ui";
import { axisLabel, int, pct, short, testFunction, testParam } from "../lib/format";
import { href } from "../lib/route";
import type { Report, Review, TaskView, TestFile, Variant } from "../types";
import { Page } from "./Portfolio";

const TABS = [
  { value: "instruction", label: "Instruction" },
  { value: "tests", label: "Clauses & tests" },
  { value: "strength", label: "Kill matrix" },
  { value: "patch", label: "Patch" },
  { value: "proof", label: "Proof" },
];

export function Task({ report, slug, tab }: { report: Report; slug: string; tab: string }) {
  const task = [...report.tasks, ...report.candidates].find((t) => t.slug === slug);
  if (!task) {
    return (
      <Page>
        <Back />
        <Empty title={`No task called ${slug}`}>It may belong to a run that is not part of this report.</Empty>
      </Page>
    );
  }
  const m = task.metrics ?? {};
  const go = (value: string) => {
    window.location.hash = href({ page: "task", slug, tab: value });
  };

  return (
    <Page>
      <Back />
      <header className="mt-6 mb-8">
        <p className="eyebrow flex items-center gap-2">
          <span>{axisLabel(task.axis)}</span>
          {task.id && (
            <>
              <span className="text-ink-4">·</span>
              <span className="font-mono normal-case tracking-normal">{task.id}</span>
            </>
          )}
        </p>
        <h1 className="mt-3 text-[34px] leading-[1.1] font-semibold tracking-[-0.03em] text-ink">{task.title}</h1>
        {task.contract?.summary && <p className="mt-3 max-w-[72ch] text-[15px] leading-relaxed text-ink-2">{task.contract.summary}</p>}
        <div className="mt-5 flex flex-wrap items-center gap-2">
          {task.status === "accepted" ? <Chip tone="pass"><Check /> accepted</Chip> : <Chip tone="fail"><Cross /> rejected at {task.gate || "a gate"}</Chip>}
          {task.selected && <Chip tone="accent">shipped</Chip>}
          <Chip>{m.clauses ?? task.contract?.clauses.length ?? 0} clauses</Chip>
          <Chip>{task.fail_to_pass?.length ?? 0} feature tests</Chip>
          <Chip>{m.guard_tests ?? 0} guard tests</Chip>
          <Chip>{int(m.regression_tests)} regression tests</Chip>
          <Chip>{task.rounds.length} {task.rounds.length === 1 ? "round" : "rounds"}</Chip>
        </div>
        {task.status === "rejected" && <p className="mt-3 text-[13px] text-fail">{task.reason}</p>}
      </header>

      {task.contract ? (
        <>
          {/* The section bar floats under the navigation while the long code views scroll beneath it. */}
          <div className="pointer-events-none sticky top-[64px] z-30 -mx-4 mb-2 px-4 pt-1 pb-5 max-md:overflow-x-auto">
            <div className="pointer-events-auto inline-flex">
              <Segmented label="Task sections" floating options={TABS} value={TABS.some((t) => t.value === tab) ? tab : "instruction"} onChange={go} />
            </div>
          </div>
          <AnimatePresence mode="wait">
            <motion.div key={tab} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }} transition={{ duration: 0.18 }}>
              {tab === "tests" ? (
                <Tests task={task} />
              ) : tab === "strength" ? (
                <Strength task={task} />
              ) : tab === "patch" ? (
                <Patch task={task} />
              ) : tab === "proof" ? (
                <Proof task={task} report={report} />
              ) : (
                <Instruction task={task} report={report} />
              )}
            </motion.div>
          </AnimatePresence>
        </>
      ) : (
        <Empty title="This candidate never reached a contract">{task.reason}</Empty>
      )}
    </Page>
  );
}

function Back() {
  return (
    <a href="#/" className="inline-flex items-center gap-1.5 text-[13px] text-ink-3 transition-colors hover:text-ink">
      <ArrowLeft /> Portfolio
    </a>
  );
}

/* ---------------------------------------------------------------- instruction */

function Instruction({ task, report }: { task: TaskView; report: Report }) {
  const contract = task.contract!;
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
      <article className="card px-8 py-7">
        <p className="eyebrow mb-4">instruction.md, as the agent receives it</p>
        <Markdown source={task.instruction ?? ""} />
      </article>
      <aside className="flex flex-col gap-4">
        {task.review && <ReviewCard review={task.review} />}
        <div className="card p-5">
          <p className="eyebrow">Starting point</p>
          <dl className="mt-3 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-[13px]">
            <dt className="text-ink-3">Repository</dt>
            <dd className="text-ink">{report.target.name}</dd>
            <dt className="text-ink-3">Tag</dt>
            <dd className="text-ink">{report.target.tag}</dd>
            <dt className="text-ink-3">Commit</dt>
            <dd><Mono>{short(report.target.commit, 12)}</Mono></dd>
            <dt className="text-ink-3">Agent sees</dt>
            <dd className="text-ink">instruction and source</dd>
            <dt className="text-ink-3">Hidden</dt>
            <dd className="text-ink">tests, patch, contract</dd>
          </dl>
        </div>
        <div className="card p-5">
          <p className="eyebrow">Interface</p>
          <ul className="mt-3 flex flex-col gap-2">
            {contract.interface.map((item) => (
              <li key={item} className="rounded-lg bg-sunken px-3 py-2 font-mono text-[12px] leading-relaxed break-words text-ink shadow-[inset_0_0_0_1px_var(--color-line)]">
                {item}
              </li>
            ))}
          </ul>
        </div>
        {contract.touched_symbols.length > 0 && (
          <div className="card p-5">
            <p className="eyebrow">Expected to change</p>
            <ul className="mt-3 flex flex-col gap-1">
              {contract.touched_symbols.map((s) => (
                <li key={s}><Mono>{s}</Mono></li>
              ))}
            </ul>
            <p className="mt-3 text-[12px] text-ink-3">From the contract author. Not shown to the agent.</p>
          </div>
        )}
      </aside>
    </div>
  );
}

const REVIEW_CHECKS: [string, string][] = [
  ["premise_true", "Premise matches today's library"],
  ["default_preserved", "Default behaviour unchanged"],
  ["design_sound", "Reference patch is mergeable"],
];

function ReviewCard({ review }: { review: Review }) {
  return (
    <div className="card p-5">
      <p className="eyebrow">Maintainer review</p>
      <ul className="mt-3 flex flex-col gap-2 text-[13px]">
        {REVIEW_CHECKS.map(([flag, label]) => {
          const ok = !review.flags.includes(flag);
          return (
            <li key={flag} className="flex items-center justify-between gap-3">
              <span className="text-ink-2">{label}</span>
              <Verdict ok={ok} label={ok ? "yes" : "no"} />
            </li>
          );
        })}
        {review.realism != null && (
          <li className="flex items-center justify-between gap-3">
            <span className="text-ink-2">Realism</span>
            <span className="font-medium text-ink tabular-nums">{review.realism} / 5</span>
          </li>
        )}
      </ul>
      {review.notes && <p className="mt-3 text-[12.5px] leading-relaxed text-ink-2">{review.notes}</p>}
      <p className="mt-3 text-[12px] text-ink-3">
        A separate reviewer reads the instruction, the current source and the patch, never the tests. Ruled {review.source}.
      </p>
    </div>
  );
}

/* ---------------------------------------------------------------- clauses and tests */

/** 1-based line ranges of each top-level test function in a module. */
function functionLines(source: string): Map<string, [number, number]> {
  const lines = source.split("\n");
  const starts: { name: string; line: number }[] = [];
  lines.forEach((line, i) => {
    const match = line.match(/^(?:@.*|def (test_\w+)\s*\()/);
    if (match?.[1]) {
      // Decorators, including multi-line ones, sit directly above the def.
      let start = i;
      while (start > 0 && lines[start - 1].trim() !== "" && !/^(def|class) /.test(lines[start - 1])) start -= 1;
      starts.push({ name: match[1], line: start + 1 });
    }
  });
  const ranges = new Map<string, [number, number]>();
  starts.forEach((s, i) => {
    let end = i + 1 < starts.length ? starts[i + 1].line - 1 : lines.length;
    while (end > s.line && !lines[end - 1].trim()) end -= 1;
    ranges.set(s.name, [s.line, end]);
  });
  return ranges;
}

function Tests({ task }: { task: TaskView }) {
  const contract = task.contract!;
  const clauseTests = task.trace?.clause_tests ?? {};
  const [focus, setFocus] = useState<string | null>(contract.clauses[0]?.id ?? null);
  const feature = task.feature_tests?.[0];
  const ranges = useMemo(() => (feature ? functionLines(feature.content) : new Map()), [feature]);
  const lit = useMemo(() => {
    const set = new Set<number>();
    for (const name of focus ? clauseTests[focus] ?? [] : []) {
      const range = ranges.get(name);
      if (range) for (let n = range[0]; n <= range[1]; n += 1) set.add(n);
    }
    return set;
  }, [focus, clauseTests, ranges]);
  const cases = (name: string) => (task.fail_to_pass ?? []).filter((t) => testFunction(t) === name).length;

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[380px_minmax(0,1fr)]">
      <div>
        <SectionTitle title="Contract" detail="Select a clause to see the tests that check it." />
        <ol className="flex flex-col gap-2">
          {contract.clauses.map((clause) => {
            const tests = clauseTests[clause.id] ?? [];
            const active = focus === clause.id;
            return (
              <li key={clause.id}>
                <button
                  onClick={() => setFocus(clause.id)}
                  onMouseEnter={() => setFocus(clause.id)}
                  className={`w-full rounded-[14px] px-4 py-3 text-left transition-all duration-200 ${
                    active ? "bg-surface shadow-[var(--shadow-card)]" : "hover:bg-[rgb(255_255_255_/_0.6)]"
                  }`}
                >
                  <div className="flex items-center gap-2">
                    <span className={`font-mono text-[12px] font-semibold ${active ? "text-accent" : "text-ink-3"}`}>{clause.id}</span>
                    {clause.kind === "must_not" && <Chip tone="hold">must not</Chip>}
                    <span className="num ml-auto text-[12px] text-ink-3">
                      {tests.length} {tests.length === 1 ? "test" : "tests"} · {tests.reduce((n, t) => n + cases(t), 0)} cases
                    </span>
                  </div>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-ink-2">{clause.text}</p>
                </button>
              </li>
            );
          })}
        </ol>
        <TraceSummary task={task} />
      </div>
      <div className="flex min-w-0 flex-col gap-6">
        {feature && <Module file={feature} lit={lit} caption="Feature tests: fail at base, pass with the patch" />}
        {task.guard_tests?.map((g) => <Module key={g.name} file={g} caption="Guard tests: pin existing behaviour next to the feature" />)}
      </div>
    </div>
  );
}

function TraceSummary({ task }: { task: TaskView }) {
  const trace = task.trace;
  if (!trace) return null;
  const rows = [
    { label: "Every clause has a test", ok: trace.untested.length === 0 },
    { label: "Every test names a clause", ok: trace.untagged.length === 0 && Object.keys(trace.unknown).length === 0 },
    { label: "New names all appear in the instruction", ok: Object.keys(trace.ungrounded_names).length === 0 },
    { label: "Asserted messages are stated or already exist", ok: Object.keys(trace.ungrounded_literals).length === 0 },
  ];
  return (
    <div className="card mt-6 p-5">
      <p className="eyebrow">Traceability gate</p>
      <ul className="mt-3 flex flex-col gap-2">
        {rows.map((row) => (
          <li key={row.label} className="flex items-center gap-2.5 text-[13px] text-ink-2">
            <span className={`flex size-5 items-center justify-center rounded-full ${row.ok ? "bg-pass-tint text-pass" : "bg-hold-tint text-hold"}`}>
              {row.ok ? <Check className="size-3" /> : <Cross className="size-3" />}
            </span>
            {row.label}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Module({ file, lit, caption }: { file: TestFile; lit?: Set<number>; caption: string }) {
  return (
    <div className="card overflow-hidden">
      <div className="hairline flex items-center justify-between px-5 py-3">
        <Mono className="text-ink">tests/{file.name}</Mono>
        <span className="text-[12px] text-ink-3">{caption}</span>
      </div>
      <Code code={file.content.trimEnd()} lang="python" lit={lit} firstLine={1} copy />
    </div>
  );
}

/* ---------------------------------------------------------------- kill matrix */

const TRIAGE_LABEL: Record<string, string> = {
  equivalent: "equivalent",
  "outside-contract": "outside contract",
  "missing-test": "gap",
};

function Strength({ task }: { task: TaskView }) {
  const strength = task.strength;
  const [open, setOpen] = useState<string | null>(null);
  if (!strength) return <Empty title="Strength was not measured for this candidate" />;

  const variants = [...strength.variants].sort((a, b) =>
    a.kind === b.kind ? a.id.localeCompare(b.id) : a.kind === "decoy" ? -1 : 1,
  );
  const groups = matrixColumns(task);
  const columns = groups.flatMap((g) => g.cases);
  const mutants = variants.filter((v) => v.kind === "mutant");
  const decoys = variants.filter((v) => v.kind === "decoy");
  const cov = strength.coverage;

  return (
    <div className="flex flex-col gap-6">
      <div className="card grid grid-cols-2 md:grid-cols-4">
        <Figure label="Mutants caught, within the contract" value={pct(strength.mutation_score)} note={`${mutants.filter((v) => v.status === "killed").length} of ${mutants.length} caught before triage (${pct(strength.raw_mutation_score)})`} />
        <Figure label="Decoys caught by their clause" value={`${decoys.filter((d) => d.aligned).length}/${decoys.length}`} note="one plausible wrong implementation per clause" border />
        <Figure label="Patch lines executed" value={pct(cov.ratio)} note={`${cov.covered} of ${cov.executable} added lines run by the feature tests`} border />
        <Figure label="Survivors left" value={String(variants.filter((v) => v.status === "survived").length)} note="each one triaged below" border />
      </div>

      <div>
        <SectionTitle
          title="Kill matrix"
          detail="Each row is a broken implementation: a decoy that ignores one clause, or a mutant that changes one spot of the patch. A filled cell means that test failed on it."
        />
        <div className="card overflow-x-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <th rowSpan={2} className="sticky left-0 z-10 w-[400px] min-w-[300px] bg-surface px-5 pt-4 pb-3 text-left align-bottom text-[12px] font-medium text-ink-3">
                  Variant
                </th>
                <th rowSpan={2} className="w-[150px] px-3 pb-3 text-left align-bottom text-[12px] font-medium text-ink-3">Outcome</th>
                {groups.map((g) => (
                  <th key={g.key} colSpan={g.cases.length} className="px-[3px] pt-4 pb-1 align-bottom" title={g.name}>
                    <span className={`block border-b pb-1 text-center font-mono text-[11px] font-medium ${g.guard ? "border-[var(--color-line-strong)] text-ink-3" : "border-accent-3 text-accent-ink"}`}>
                      {g.label}
                    </span>
                  </th>
                ))}
                <th rowSpan={2} />
              </tr>
              <tr>
                {columns.map((c) => (
                  <th key={c.id} className="h-[118px] min-w-[26px] px-0 pb-3 align-bottom">
                    <span
                      className={`mx-auto block w-[16px] font-mono text-[10.5px] font-normal whitespace-nowrap [writing-mode:vertical-rl] rotate-180 ${c.guard ? "text-ink-4" : "text-ink-3"}`}
                      title={c.id}
                    >
                      {c.label}
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {variants.map((v) => {
                const expanded = open === v.id;
                const gap = v.status === "survived" && v.triage !== "equivalent" && v.triage !== "outside-contract";
                return (
                  <FragmentRow key={v.id}>
                    <tr
                      className={`cursor-pointer border-t border-[var(--color-line)] transition-colors hover:bg-sunken ${gap ? "bg-[rgb(253_243_225_/_0.55)]" : ""}`}
                      onClick={() => setOpen(expanded ? null : v.id)}
                    >
                      <td className="sticky left-0 z-10 bg-inherit px-5 py-2.5">
                        <div className="flex max-w-[400px] items-center gap-2">
                          <span className={`shrink-0 font-mono text-[11.5px] ${v.kind === "decoy" ? "text-accent-ink" : "text-ink-3"}`}>{v.kind === "decoy" ? v.clause : v.id}</span>
                          <span className="truncate text-[12.5px] text-ink-2">
                            {v.kind === "decoy" ? v.original : <code className="font-mono text-[12px]">{v.original} → {v.mutated}</code>}
                          </span>
                        </div>
                      </td>
                      <td className="px-3 py-2.5 whitespace-nowrap">
                        <Outcome v={v} />
                      </td>
                      {columns.map((c) => {
                        const hit = c.hit(v.killed_by);
                        return (
                          <td key={c.id} className="px-[3px] py-2.5">
                            <Tip
                              className="w-full justify-center"
                              content={
                                <>
                                  <span className="block font-mono text-[11px] text-ink-3">{c.id.split("::")[0].replace(/^tests\//, "")}</span>
                                  <span className="block font-mono text-[11.5px] break-words text-ink">{c.id.split("::").slice(1).join("::")}</span>
                                  <span className="mt-1 block text-[12px] text-ink-3">
                                    {hit ? "Failed on this variant: caught." : "Passed on this variant."}
                                  </span>
                                </>
                              }
                            >
                              <span
                                className={`block size-[16px] rounded-[4px] ${hit ? (c.guard ? "bg-ink-2" : "bg-accent") : "bg-[var(--color-line)] opacity-60"}`}
                              />
                            </Tip>
                          </td>
                        );
                      })}
                      <td />
                    </tr>
                    {expanded && (
                      <tr className="bg-sunken">
                        <td colSpan={columns.length + 3} className="px-5 py-4">
                          <VariantDetail v={v} />
                        </td>
                      </tr>
                    )}
                  </FragmentRow>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-[12px] text-ink-3">One column per test case, grouped by the clauses its test function names. Grey columns are guard tests. Select a row for its detail.</p>
      </div>
    </div>
  );
}

type Column = { id: string; label: string; guard: boolean; hit: (killedBy: string[]) => boolean };
type Group = { key: string; name: string; label: string; guard: boolean; cases: Column[] };

/** Columns for the kill matrix: every feature test case, then every guard test. */
function matrixColumns(task: TaskView): Group[] {
  const groups: Group[] = [];
  const cases = task.fail_to_pass ?? [];
  for (const file of task.feature_tests ?? []) {
    for (const name of functionLines(file.content).keys()) {
      const ids = cases.filter((id) => id.startsWith(`tests/${file.name}::`) && testFunction(id) === name);
      const clauses = (name.match(/^test_((?:c\d+_)+)/)?.[1] ?? "").match(/c\d+/g) ?? [];
      groups.push({
        key: `${file.name}::${name}`,
        name,
        label: clauses.length ? clauses.map((c) => c.toUpperCase()).join(" ") : name.replace(/^test_/, ""),
        guard: false,
        cases: (ids.length ? ids : [`tests/${file.name}::${name}`]).map((id) => ({
          id,
          label: id.includes("[") ? testParam(id) || '""' : name.replace(/^test_(c\d+_)+/, ""),
          guard: false,
          hit: (killedBy) => killedBy.includes(id),
        })),
      });
    }
  }
  for (const file of task.guard_tests ?? []) {
    const names = [...functionLines(file.content).keys()];
    if (!names.length) continue;
    groups.push({
      key: file.name,
      name: file.name,
      label: "guard",
      guard: true,
      cases: names.map((name) => ({
        id: `tests/${file.name}::${name}`,
        label: name.replace(/^test_guard_/, ""),
        guard: true,
        hit: (killedBy) => killedBy.some((t) => t.startsWith(`tests/${file.name}::${name}`)),
      })),
    });
  }
  return groups;
}

function FragmentRow({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}

function Outcome({ v }: { v: Variant }) {
  if (v.status === "killed") {
    if (v.kind === "decoy" && !v.aligned) return <Chip>caught elsewhere</Chip>;
    return <Chip tone="pass"><Check /> caught</Chip>;
  }
  if (v.triage === "equivalent" || v.triage === "outside-contract") return <Chip>{TRIAGE_LABEL[v.triage]}</Chip>;
  return <Chip tone="hold">{v.triage ? TRIAGE_LABEL[v.triage] : "survived"}</Chip>;
}

function VariantDetail({ v }: { v: Variant }) {
  const failing = v.killed_by;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <div>
        <p className="eyebrow">{v.kind === "decoy" ? `Decoy for ${v.clause}` : `${v.operator.replace(/-/g, " ")} at ${v.file}:${v.line}`}</p>
        {v.kind === "decoy" ? (
          <p className="mt-2 text-[13px] text-ink-2">{v.original}</p>
        ) : (
          <div className="mt-2 overflow-hidden rounded-xl bg-surface shadow-[inset_0_0_0_1px_var(--color-line)]">
            <Code code={`- ${v.original}\n+ ${v.mutated}`} lang="diff" />
          </div>
        )}
        {v.how && v.status === "survived" && <p className="mt-3 text-[13px] text-ink-2">{v.how}</p>}
      </div>
      <div>
        <p className="eyebrow">{failing.length ? `${failing.length} failing test cases` : "No test failed"}</p>
        <ul className="mt-2 flex max-h-[180px] flex-col gap-1 overflow-y-auto">
          {failing.map((t) => (
            <li key={t} className="font-mono text-[12px] text-ink-2">
              {testFunction(t)}
              {testParam(t) && <span className="text-ink-3">[{testParam(t)}]</span>}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Figure({ label, value, note, border }: { label: string; value: string; note: string; border?: boolean }) {
  return (
    <div className={`px-5 py-5 ${border ? "border-l border-[var(--color-line)]" : ""}`}>
      <p className="eyebrow">{label}</p>
      <p className="num mt-2 text-[26px] leading-none font-semibold tracking-[-0.03em]">{value}</p>
      <p className="mt-2 text-[12px] leading-snug text-ink-3">{note}</p>
    </div>
  );
}

/* ---------------------------------------------------------------- patch */

function Patch({ task }: { task: TaskView }) {
  const patch = task.patch ?? "";
  const missed = task.strength?.coverage.missed ?? {};
  const marks = useMemo(() => {
    const set = new Set<number>();
    let file = "";
    let newLine = 0;
    patch.split("\n").forEach((line, i) => {
      if (line.startsWith("+++ ")) file = line.slice(4).replace(/^b\//, "");
      const hunk = line.match(/^@@ -\d+(?:,\d+)? \+(\d+)/);
      if (hunk) {
        newLine = Number(hunk[1]);
        return;
      }
      if (line.startsWith("+") && !line.startsWith("+++")) {
        if (missed[file]?.includes(newLine)) set.add(i + 1);
        newLine += 1;
      } else if (line.startsWith(" ")) newLine += 1;
    });
    return set;
  }, [patch, missed]);
  const added = patch.split("\n").filter((l) => l.startsWith("+") && !l.startsWith("+++")).length;
  const removed = patch.split("\n").filter((l) => l.startsWith("-") && !l.startsWith("---")).length;

  return (
    <div className="card overflow-hidden">
      <div className="hairline flex flex-wrap items-center gap-3 px-5 py-3">
        <Mono className="text-ink">solution/feature.patch</Mono>
        <span className="num text-[12px] text-pass">+{added}</span>
        <span className="num text-[12px] text-fail">−{removed}</span>
        <span className="ml-auto flex items-center gap-2 text-[12px] text-ink-3">
          <span className="inline-block size-2.5 rounded-sm bg-hold-tint shadow-[inset_0_0_0_1px_rgb(165_104_10_/_0.3)]" /> added line no feature test executes
        </span>
      </div>
      <Code code={patch.trimEnd()} lang="diff" missed={marks} copy />
    </div>
  );
}

/* ---------------------------------------------------------------- proof */

function Proof({ task, report }: { task: TaskView; report: Report }) {
  const harbor = task.harbor;
  const upstream = task.upstream;
  const run = report.runs.find((r) => r.run_id === task.run_id) ?? report.runs.at(-1);
  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <div className="card p-6">
        <SectionTitle title="Validation matrix" detail="harbor run -a nop and -a oracle on the shipped package." aside={<Verdict ok={harbor?.ok} />} />
        {harbor ? (
          <table className="w-full text-[13px]">
            <thead>
              <tr className="hairline text-left text-[12px] text-ink-3">
                <th className="pb-2 font-medium">Agent</th>
                <th className="pb-2 font-medium">Expected</th>
                <th className="pb-2 font-medium">Rewards</th>
                <th className="pb-2 text-right font-medium">Seconds</th>
              </tr>
            </thead>
            <tbody>
              {harbor.runs.map((r) => (
                <tr key={r.agent} className="hairline last:shadow-none">
                  <td className="py-2.5 font-mono">{r.agent}</td>
                  <td className="num py-2.5">{r.expected.toFixed(1)}</td>
                  <td className="num py-2.5">
                    <span className={r.ok ? "text-pass" : "text-fail"}>{r.rewards.map((x) => (x === null ? "null" : x.toFixed(1))).join(", ")}</span>
                  </td>
                  <td className="num py-2.5 text-right text-ink-3">{r.seconds.toFixed(0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="text-[13px] text-ink-3">Harbor runs only for shipped tasks.</p>
        )}
        {harbor && <p className="mt-4 text-[12px] text-ink-3">Lint: {harbor.lint_ok ? "harbor lint --select ALL reports nothing" : `${harbor.lint_findings.length} findings`}</p>}
      </div>

      <div className="card p-6">
        <SectionTitle title="Absent upstream" detail="The feature tests run without the patch against the newest commit on click's main branch." aside={<Verdict ok={upstream?.ok} label={upstream ? (upstream.ok ? "absent" : "present") : undefined} />} />
        {upstream ? (
          <p className="text-[13px] text-ink-2">
            Checked <span className="num">{upstream.checked}</span> feature tests on main at <Mono>{short(upstream.upstream_commit, 12)}</Mono>;{" "}
            <span className="num">{upstream.passing_upstream.length}</span> passed.
            {upstream.note && <span className="text-ink-3"> {upstream.note}</span>}
          </p>
        ) : (
          <p className="text-[13px] text-ink-3">Not reached.</p>
        )}
        <div className="mt-5 border-t border-[var(--color-line)] pt-5">
          <p className="eyebrow">Order independence</p>
          <p className="mt-2 text-[13px] text-ink-2">
            {task.gate === "order"
              ? task.reason
              : task.status === "accepted" || task.gate === "upstream"
                ? `The whole suite ran again with the patch under ${task.metrics?.shuffle_seeds ?? 2} shuffled orders. Every feature, guard and regression test passed each time.`
                : "Not reached."}
          </p>
        </div>
      </div>

      <div className="card p-6 lg:col-span-2">
        <SectionTitle title="How it came together" detail="Each round runs the gates; failures go back to the author who has to fix them." />
        <ol className="relative flex flex-col gap-5 border-l border-[var(--color-line)] pl-6">
          {task.rounds.map((round) => {
            const accepted = round.actions.includes("accepted");
            return (
              <li key={round.number} className="relative">
                <span className={`absolute top-0.5 -left-[31px] flex size-[13px] items-center justify-center rounded-full ring-4 ring-surface ${accepted ? "bg-pass" : "bg-ink-4"}`} />
                <p className="text-[13px] font-medium text-ink">
                  Round {round.number}
                  <span className="ml-2 font-normal text-ink-3">{accepted ? "all gates passed" : round.actions.join(", ")}</span>
                </p>
                {round.problems.length > 0 && (
                  <ul className="mt-1.5 flex flex-col gap-1">
                    {round.problems.slice(0, 6).map((p, i) => (
                      <li key={i} className="text-[12.5px] leading-relaxed text-ink-2">{p}</li>
                    ))}
                  </ul>
                )}
              </li>
            );
          })}
        </ol>
      </div>

      {task.difficulty && <Difficulty task={task} />}
      {run && (
        <p className="text-[12px] text-ink-3 lg:col-span-2">
          Generated in run {run.run_id}. Model calls are recorded in runs/{run.run_id}/cassette, so the run can be replayed offline.
        </p>
      )}
    </div>
  );
}

function Difficulty({ task }: { task: TaskView }) {
  const d = task.difficulty!;
  return (
    <div className="card p-6 lg:col-span-2">
      <SectionTitle title="Blind solver" detail="Harbor's gemini-cli agent, given only the instruction and the repository." aside={<Chip tone="accent">{d.tier}</Chip>} />
      <div className="grid gap-6 md:grid-cols-2">
        <ul className="flex flex-col gap-2">
          {d.runs.map((r) => (
            <li key={r.model} className="flex items-center justify-between text-[13px]">
              <Mono className="text-ink">{r.model}</Mono>
              <span className="num text-ink-2">
                {r.attempts.filter((a) => a.reward === 1).length}/{r.attempts.length} solved · rewards {r.attempts.map((a) => (a.reward ?? 0).toFixed(2)).join(" ")}
              </span>
            </li>
          ))}
        </ul>
        <div>
          <p className="eyebrow mb-2">Share of attempts failing each clause</p>
          <div className="flex flex-col gap-1.5">
            {Object.entries(d.clause_failure).map(([clause, share]) => (
              <div key={clause} className="flex items-center gap-3 text-[12.5px]">
                <span className="w-8 font-mono text-ink-3">{clause}</span>
                <Meter value={share} tone={share >= 1 ? "hold" : "accent"} className="w-40" />
                <span className="num text-ink-2">{pct(share)}</span>
                {d.review.includes(clause) && <Chip tone="hold">review wording</Chip>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
