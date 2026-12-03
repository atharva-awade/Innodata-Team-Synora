export const pct = (value: number | undefined, digits = 0) =>
  value === undefined || Number.isNaN(value) ? "–" : `${(value * 100).toFixed(digits)}%`;

export const int = (value: number | undefined) =>
  value === undefined ? "–" : new Intl.NumberFormat("en-US").format(value);

export const short = (sha: string | undefined, n = 7) => (sha ? sha.slice(0, n) : "–");

const ACRONYMS: Record<string, string> = { ui: "UI", cli: "CLI", env: "env" };

/** "terminal-ui" -> "Terminal UI", sentence case. */
export const axisLabel = (axis: string) => {
  const words = axis.split("-").map((w) => ACRONYMS[w] ?? w);
  const first = words[0] ?? "";
  return [first.charAt(0).toUpperCase() + first.slice(1), ...words.slice(1)].join(" ");
};

export const testName = (nodeId: string) => nodeId.split("::").pop() ?? nodeId;

export const testFunction = (nodeId: string) => testName(nodeId).split("[")[0];

export const testParam = (nodeId: string) => {
  const match = testName(nodeId).match(/\[(.*)\]$/);
  return match ? match[1] : "";
};

export const clock = (iso: string) => {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
};

export const plural = (n: number, word: string, many = `${word}s`) => `${int(n)} ${n === 1 ? word : many}`;
