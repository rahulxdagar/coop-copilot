import { type MouseEvent, useCallback, useSyncExternalStore } from "react";
import type { Filters } from "../feed/filter.ts";
import type { Verdict } from "../profile/flags.ts";
import type { JobKind } from "./types.ts";

export type Page = "jobs" | "tracker";

/**
 * The page, the filters and the open job live in the address, so that Back works and a view can be shared.
 * The profile and your notes are personal and never go there.
 */
export interface View {
  page: Page;
  filters: Filters;
  job: string | null;
}

export function readView(query: string): View {
  const params = new URLSearchParams(query);
  const verdicts = params.getAll("show").filter(isVerdict);
  return {
    page: params.get("view") === "tracker" ? "tracker" : "jobs",
    filters: {
      search: params.get("q") ?? "",
      places: params.getAll("in"),
      terms: params.getAll("term"),
      kinds: params.getAll("kind").filter(isKind),
      verdicts,
    },
    job: params.get("job"),
  };
}

export function writeView({ page, filters, job }: View): string {
  const params = new URLSearchParams();
  if (filters.search) params.set("q", filters.search);
  for (const place of filters.places) params.append("in", place);
  for (const term of filters.terms) params.append("term", term);
  for (const kind of filters.kinds) params.append("kind", kind);
  for (const verdict of filters.verdicts) params.append("show", verdict);
  if (page === "tracker") params.set("view", page);
  if (job) params.set("job", job);
  return params.size ? `?${params}` : "";
}

function isKind(value: string): value is JobKind {
  return value === "software" || value === "data" || value === "ai";
}

function isVerdict(value: string): value is Verdict {
  return value === "clear" || value === "check" || value === "conflict";
}

const CHANGED = "view-changed";

function subscribe(listener: () => void) {
  window.addEventListener("popstate", listener);
  window.addEventListener(CHANGED, listener);
  return () => {
    window.removeEventListener("popstate", listener);
    window.removeEventListener(CHANGED, listener);
  };
}

/** `push` adds a step for the Back button. Typing and filtering replace the current step instead. */
export type SetView = (change: Partial<View>, how?: "push" | "replace") => void;

export function useView(): [View, SetView] {
  const query = useSyncExternalStore(subscribe, () => location.search);
  const setView = useCallback<SetView>((change, how = "replace") => {
    const next = writeView({ ...readView(location.search), ...change });
    const address = `${location.pathname}${next}`;
    if (how === "push") history.pushState({ canGoBack: true }, "", address);
    else history.replaceState(history.state, "", address);
    window.dispatchEvent(new Event(CHANGED));
  }, []);
  return [readView(query), setView];
}

/** Whether Back leads to another view of this app, and not to the site you came from. */
export function canGoBack(): boolean {
  return Boolean((history.state as { canGoBack?: boolean } | null)?.canGoBack);
}

/** Runs `go` instead of loading the page, but leaves "open in a new tab" to the browser. */
export function follow(event: MouseEvent, go: () => void): void {
  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
  event.preventDefault();
  go();
}

/** "JOB#lever#acme#12" becomes "lever/acme/12", which stays readable in an address. */
export function jobAddress(id: string): string {
  return id.replace(/^JOB#/, "").replaceAll("#", "/");
}
