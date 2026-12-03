// Mirrors synora/report.py. Optional fields are absent for rejected candidates.

export type Clause = { id: string; kind: "must" | "must_not"; text: string };
export type Example = { title: string; language: "python" | "console"; code: string };

export type Contract = {
  slug: string;
  title: string;
  axis: string;
  summary: string;
  motivation: string;
  interface: string[];
  clauses: Clause[];
  examples: Example[];
  non_goals: string[];
  touched_symbols: string[];
};

export type TestFile = { name: string; content: string };
export type Round = { number: number; problems: string[]; actions: string[] };

export type Variant = {
  id: string;
  kind: "mutant" | "decoy";
  file: string;
  line: number;
  operator: string;
  original: string;
  mutated: string;
  clause: string | null;
  status: "killed" | "survived";
  how: string;
  killed_by: string[];
  seconds: number;
  triage: "" | "equivalent" | "outside-contract" | "missing-test";
  aligned: boolean | null;
};

export type Strength = {
  coverage: { executable: number; covered: number; missed: Record<string, number[]>; ratio: number };
  mutation_score: number;
  raw_mutation_score: number;
  variants: Variant[];
  error: string;
};

export type Trace = {
  clause_tests: Record<string, string[]>;
  untested: string[];
  untagged: string[];
  unknown: Record<string, string[]>;
  ungrounded_names: Record<string, string[]>;
  ungrounded_literals: Record<string, string[]>;
};

export type AgentRun = {
  agent: string;
  attempts: number;
  rewards: (number | null)[];
  expected: number;
  seconds: number;
  jobs_dir: string;
  ok: boolean;
};

export type Harbor = {
  ok: boolean;
  lint_ok: boolean;
  lint_findings: unknown[];
  runs: AgentRun[];
};

export type Difficulty = {
  task: string;
  tier: "easy" | "medium" | "hard" | "frontier";
  clause_failure: Record<string, number>;
  review: string[];
  runs: {
    model: string;
    seconds: number;
    jobs_dir: string;
    attempts: { reward: number | null; failing_clauses: string[]; failing_regressions: number }[];
  }[];
};

export type Upstream = {
  ok: boolean;
  upstream_commit: string;
  passing_upstream: string[];
  checked: number;
  note: string;
};

export type Metrics = Partial<
  Record<
    | "clauses"
    | "feature_tests"
    | "guard_tests"
    | "regression_tests"
    | "repair_rounds"
    | "patch_files"
    | "patch_lines_added"
    | "patch_coverage"
    | "mutants"
    | "mutants_killed"
    | "mutants_equivalent"
    | "mutation_score"
    | "mutation_score_raw"
    | "decoys"
    | "decoys_killed"
    | "decoys_caught_by_own_clause"
    | "shuffle_seeds",
    number
  >
>;

export type Review = {
  flags: string[];
  realism: number | null;
  notes: string;
  source: "in the loop" | "after the run";
};

export type TaskView = {
  slug: string;
  run_id?: string;
  title: string;
  axis: string;
  status: "accepted" | "rejected";
  reason: string;
  gate: string;
  selected: boolean;
  rounds: Round[];
  id?: string;
  instruction?: string;
  contract?: Contract;
  patch?: string;
  feature_tests?: TestFile[];
  guard_tests?: TestFile[];
  fail_to_pass?: string[];
  pass_to_pass_count?: number;
  metrics?: Metrics;
  trace?: Trace | null;
  strength?: Strength | null;
  upstream?: Upstream | null;
  harbor?: Harbor | null;
  difficulty?: Difficulty | null;
  review?: Review | null;
};

export type LedgerEvent = {
  ts: string;
  stage: string;
  kind: string;
  task: string | null;
  data: Record<string, unknown>;
};

export type Portfolio = {
  chosen: string[];
  quality: Record<string, number>;
  distance: Record<string, Record<string, number>>;
  fingerprints: { task: string; axis: string; symbols: string[]; tests: string[]; words: string[] }[];
  min_distance: number;
  order: { task: string; quality: number; nearest: string | null; distance_to_nearest: number | null }[];
  below_bar?: Record<string, string[]>;
};

export type RunManifest = {
  run_id: string;
  target: string;
  base_commit: string;
  upstream_commit: string;
  models: { strong: string; fast: string };
  axes: string[];
  bar?: { mutation_floor: number; coverage_floor: number; decoy_floor: number; min_patch_lines: number; quality_revisions: number };
  ambition?: "standard" | "hard";
  created: string;
};

export type Report = {
  generated: string;
  target: { name: string; url: string; tag: string; commit: string; license: string };
  runs: RunManifest[];
  baseline: {
    runs: { name: string; seed: number | null; passed: number; failed: number; skipped: number; other: number; seconds: number }[];
    stable: number;
    flaky: number;
    never: number;
    never_passing: string[];
  } | null;
  usage: Record<string, number>;
  funnel: { stage: string; count: number }[];
  tasks: TaskView[];
  candidates: TaskView[];
  portfolio: Portfolio | null;
  ledger: LedgerEvent[];
  shipped: string[];
};
