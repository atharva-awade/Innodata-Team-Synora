import { useEffect, useRef, useState } from "react";
import type { LedgerEvent, Report } from "./types";

declare global {
  interface Window {
    __SYNORA__: Report | null;
  }
}

export type Source = "embedded" | "live" | "file";

export type ReportState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; report: Report; source: Source; connected: boolean; fresh: Set<string> };

const eventKey = (e: LedgerEvent) => `${e.ts}|${e.stage}|${e.kind}|${e.task ?? ""}`;

async function fetchJson(url: string): Promise<Report> {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return (await response.json()) as Report;
}

/**
 * The report comes from one of three places: data embedded by `synora report`, the
 * live server started by `synora serve` (with a ledger event stream), or a data.json
 * next to the page.
 */
export function useReport(): ReportState {
  const [state, setState] = useState<ReportState>({ status: "loading" });
  const refetch = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (window.__SYNORA__) {
      setState({ status: "ready", report: window.__SYNORA__, source: "embedded", connected: false, fresh: new Set() });
      return;
    }
    let cancelled = false;
    let stream: EventSource | undefined;

    const load = async () => {
      try {
        const report = await fetchJson("/api/data");
        if (cancelled) return;
        setState({ status: "ready", report, source: "live", connected: true, fresh: new Set() });
        stream = new EventSource("/api/events");
        stream.onmessage = (message) => {
          const event = JSON.parse(message.data) as LedgerEvent;
          setState((previous) => {
            if (previous.status !== "ready") return previous;
            const ledger = [...previous.report.ledger, event];
            const fresh = new Set(previous.fresh);
            fresh.add(eventKey(event));
            return { ...previous, report: { ...previous.report, ledger }, fresh, connected: true };
          });
          window.clearTimeout(refetch.current);
          refetch.current = window.setTimeout(async () => {
            const next = await fetchJson("/api/data").catch(() => null);
            if (!next || cancelled) return;
            setState((previous) =>
              previous.status === "ready" ? { ...previous, report: { ...next, ledger: previous.report.ledger } } : previous,
            );
          }, 1500);
        };
        stream.onerror = () =>
          setState((previous) => (previous.status === "ready" ? { ...previous, connected: false } : previous));
      } catch {
        try {
          const report = await fetchJson("./data.json");
          if (!cancelled) setState({ status: "ready", report, source: "file", connected: false, fresh: new Set() });
        } catch (error) {
          if (!cancelled) setState({ status: "error", message: String(error) });
        }
      }
    };
    void load();
    return () => {
      cancelled = true;
      stream?.close();
      window.clearTimeout(refetch.current);
    };
  }, []);

  return state;
}

export { eventKey };
