import { useState } from "react";
import { CopyButton } from "../glass/CopyButton";
import { Check, Chip, Cross, Empty, Mono, SectionTitle, Verdict } from "../components/ui";
import { int, short, testName } from "../lib/format";
import type { Report } from "../types";
import { Page } from "./Portfolio";

export function Evidence({ report }: { report: Report }) {
  const [showNever, setShowNever] = useState(false);
  const baseline = report.baseline;
  const runs = report.runs.map((r) => r.run_id);
  const commands = [
    "make install",
    "synora baseline",
    ...(runs.length ? runs : ["<run>"]).map((run) => `synora forge --run-id ${run} --replay`),
    `synora select ${(runs.length ? runs : ["<run>"]).map((run) => `--run-id ${run}`).join(" ")}`,
    "synora report",
  ].join("\n");
  return (
    <Page>
      <header className="mb-10">
        <p className="eyebrow">Evidence</p>
        <h1 className="mt-3 text-[34px] leading-[1.1] font-semibold tracking-[-0.03em]">What was run, and where to find it</h1>
        <p className="mt-3 max-w-[70ch] text-[15px] text-ink-2">
          Paths are relative to the repository root. Harbor job folders keep every trial log, verifier output and reward file.
        </p>
      </header>

      <section>
        <SectionTitle
          title="Validation matrix"
          detail="The two passes judges run on every package: nop leaves the repository untouched, oracle applies the reference patch."
        />
        {report.tasks.length === 0 ? (
          <Empty title="No shipped tasks yet" />
        ) : (
          <div className="card overflow-x-auto">
            <table className="w-full min-w-[760px] text-[13px]">
              <thead>
                <tr className="hairline text-left text-[12px] text-ink-3">
                  <th className="py-3 pl-5 font-medium">Task</th>
                  <th className="py-3 font-medium">Lint</th>
                  <th className="py-3 font-medium">nop (expect 0.0)</th>
                  <th className="py-3 font-medium">oracle (expect 1.0)</th>
                  <th className="py-3 pr-5 font-medium">Job folders</th>
                </tr>
              </thead>
              <tbody>
                {report.tasks.map((t) => {
                  const runs = Object.fromEntries((t.harbor?.runs ?? []).map((r) => [r.agent, r]));
                  return (
                    <tr key={t.slug} className="hairline last:shadow-none">
                      <td className="py-3 pl-5 font-mono text-[12.5px]">{t.id}</td>
                      <td className="py-3"><Verdict ok={t.harbor?.lint_ok} label={t.harbor ? (t.harbor.lint_ok ? "clean" : "findings") : undefined} /></td>
                      {["nop", "oracle"].map((agent) => (
                        <td key={agent} className="num py-3">
                          {runs[agent] ? (
                            <span className={`inline-flex items-center gap-1.5 ${runs[agent].ok ? "text-pass" : "text-fail"}`}>
                              {runs[agent].ok ? <Check /> : <Cross />}
                              {runs[agent].rewards.map((r) => (r === null ? "null" : r.toFixed(1))).join(", ")}
                            </span>
                          ) : (
                            <span className="text-ink-3">–</span>
                          )}
                        </td>
                      ))}
                      <td className="py-3 pr-5 text-[12px] text-ink-3">{runs.nop ? <Mono>{runs.nop.jobs_dir.replace(/\/nop$/, "/")}</Mono> : "–"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div>
          <SectionTitle title="Baseline lock" detail={`The upstream suite at ${short(report.target.commit)}, three times: default order and two shuffled orders.`} />
          {baseline ? (
            <div className="card p-5">
              <table className="w-full text-[13px]">
                <thead>
                  <tr className="hairline text-left text-[12px] text-ink-3">
                    <th className="pb-2 font-medium">Run</th>
                    <th className="pb-2 font-medium">Order</th>
                    <th className="pb-2 text-right font-medium">Passed</th>
                    <th className="pb-2 text-right font-medium">Failed</th>
                    <th className="pb-2 text-right font-medium">Skipped</th>
                    <th className="pb-2 text-right font-medium">Seconds</th>
                  </tr>
                </thead>
                <tbody>
                  {baseline.runs.map((r) => (
                    <tr key={r.name} className="hairline last:shadow-none">
                      <td className="py-2 font-mono text-[12.5px]">{r.name}</td>
                      <td className="py-2 text-ink-2">{r.seed === null ? "as written" : `seed ${r.seed}`}</td>
                      <td className="num py-2 text-right">{int(r.passed)}</td>
                      <td className="num py-2 text-right">{int(r.failed)}</td>
                      <td className="num py-2 text-right">{int(r.skipped)}</td>
                      <td className="num py-2 text-right text-ink-3">{r.seconds.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="mt-4 flex flex-wrap gap-2">
                <Chip tone="pass">{int(baseline.stable)} pass every time</Chip>
                <Chip>{baseline.flaky} flaky</Chip>
                <button onClick={() => setShowNever(!showNever)}>
                  <Chip tone="hold">
                    {baseline.never} never pass
                    <svg viewBox="0 0 16 16" className={`size-3 transition-transform ${showNever ? "rotate-180" : ""}`} aria-hidden fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M4 6l4 4 4-4" />
                    </svg>
                  </Chip>
                </button>
              </div>
              <p className="mt-3 text-[12px] text-ink-3">
                Only tests that pass in all three runs become regression tests. The rest are listed, not hidden.
              </p>
              {showNever && (
                <ul className="mt-3 max-h-[220px] overflow-y-auto rounded-xl bg-sunken p-3 font-mono text-[11.5px] text-ink-2 shadow-[inset_0_0_0_1px_var(--color-line)]">
                  {baseline.never_passing.map((t) => (
                    <li key={t} title={t}>{t.replace(/^tests\//, "")}</li>
                  ))}
                </ul>
              )}
            </div>
          ) : (
            <Empty title="Baseline not locked">Run synora baseline.</Empty>
          )}
        </div>
        <div>
          <SectionTitle title="Reproducing a run" detail="Model answers are stored by request hash. A replay needs no API key and no network for the models." />
          <div className="card p-5">
            <div className="group/code relative">
              <pre className="overflow-x-auto rounded-xl bg-sunken p-4 text-[12.5px] leading-relaxed text-ink shadow-[inset_0_0_0_1px_var(--color-line)]">
                {commands}
              </pre>
              <CopyButton reveal className="absolute top-2.5 right-2.5" text={commands} />
            </div>
            <dl className="mt-4 grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-[13px]">
              {report.runs.map((run) => (
                <Row key={run.run_id} label={`Run ${run.run_id}`}>
                  {run.models.strong}, {run.models.fast}; main at <Mono>{short(run.upstream_commit)}</Mono>; started {run.created.replace("T", " ").replace("+00:00", " UTC")}
                </Row>
              ))}
              <Row label="Shipped packages">{report.shipped.length ? report.shipped.map((s) => <Mono key={s} className="mr-2">{s}</Mono>) : "none yet"}</Row>
              <Row label="Report generated">{report.generated.replace("T", " ").replace("+00:00", " UTC")}</Row>
            </dl>
          </div>
        </div>
      </section>

      <section className="mt-12">
        <SectionTitle title="Fail-to-pass by task" detail="The exact test ids written to tests/fail_to_pass.json in each package." />
        <div className="grid gap-4 md:grid-cols-2">
          {report.tasks.map((t) => (
            <details key={t.slug} className="card group p-5">
              <summary className="flex cursor-pointer list-none items-center justify-between text-[13.5px] font-medium">
                {t.title}
                <span className="num text-[12px] font-normal text-ink-3">{t.fail_to_pass?.length ?? 0} tests</span>
              </summary>
              <ul className="mt-3 max-h-[240px] overflow-y-auto font-mono text-[11.5px] text-ink-2">
                {t.fail_to_pass?.map((id) => <li key={id}>{testName(id)}</li>)}
              </ul>
            </details>
          ))}
        </div>
      </section>
    </Page>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <>
      <dt className="text-ink-3">{label}</dt>
      <dd className="min-w-0 break-words text-ink-2 [&_code]:break-all">{children}</dd>
    </>
  );
}
