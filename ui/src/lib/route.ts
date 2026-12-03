import { useEffect, useState } from "react";

export type Route =
  | { page: "portfolio" }
  | { page: "task"; slug: string; tab: string }
  | { page: "factory" }
  | { page: "evidence" };

function parse(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  if (parts[0] === "task" && parts[1]) return { page: "task", slug: parts[1], tab: parts[2] ?? "instruction" };
  if (parts[0] === "factory") return { page: "factory" };
  if (parts[0] === "evidence") return { page: "evidence" };
  return { page: "portfolio" };
}

export function href(route: Route): string {
  switch (route.page) {
    case "task":
      return `#/task/${route.slug}/${route.tab}`;
    case "portfolio":
      return "#/";
    default:
      return `#/${route.page}`;
  }
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parse(window.location.hash));
  useEffect(() => {
    const onChange = () => {
      setRoute(parse(window.location.hash));
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}
