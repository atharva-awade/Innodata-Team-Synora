import { Nav } from "./components/Nav";
import { Skeleton } from "./components/ui";
import { useReport } from "./data";
import { useRoute } from "./lib/route";
import { Evidence } from "./views/Evidence";
import { Factory } from "./views/Factory";
import { Page, Portfolio } from "./views/Portfolio";
import { Task } from "./views/Task";

export function App() {
  const state = useReport();
  const route = useRoute();

  if (state.status === "loading") {
    return (
      <Page>
        <Skeleton className="h-4 w-48" />
        <Skeleton className="mt-4 h-12 w-[min(640px,100%)]" />
        <Skeleton className="mt-10 h-28 w-full" />
        <Skeleton className="mt-8 h-72 w-full" />
      </Page>
    );
  }
  if (state.status === "error") {
    return (
      <Page>
        <div className="card max-w-xl p-6">
          <p className="text-[15px] font-semibold">The report data could not be loaded</p>
          <p className="mt-2 text-[13px] text-ink-2">
            Open the file written by <code className="font-mono">synora report</code>, or start <code className="font-mono">synora serve</code> and open the address it prints.
          </p>
          <p className="mt-3 font-mono text-[12px] text-ink-3">{state.message}</p>
        </div>
      </Page>
    );
  }

  const { report, source, connected, fresh } = state;
  return (
    <>
      <Nav route={route} source={source} connected={connected} subject={`${report.target.name} ${report.target.tag}`} />
      {route.page === "task" ? (
        <Task report={report} slug={route.slug} tab={route.tab} />
      ) : route.page === "factory" ? (
        <Factory report={report} fresh={fresh} />
      ) : route.page === "evidence" ? (
        <Evidence report={report} />
      ) : (
        <Portfolio report={report} />
      )}
    </>
  );
}
