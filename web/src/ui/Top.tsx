import type { MouseEvent } from "react";
import { follow, type Page } from "../data/address.ts";
import { Logo } from "./icons.tsx";
import { type Key, Shortcuts } from "./Shortcuts.tsx";

interface Props {
  page: Page;
  /** Where the jobs come from. */
  source: string;
  /** Why your last changes are not saved, if so. */
  problem: string | null;
  /** How many jobs you follow. */
  count: number;
  onGo: (page: Page) => void;
  /** The keys that do something on this page. */
  actions: Partial<Record<Key, () => void>>;
}

export function Top({ page, source, problem, count, onGo, actions }: Props) {
  const link = (to: Page, href: string) => ({
    href,
    className: "top-button",
    "aria-current": to === page ? ("page" as const) : undefined,
    onClick: (event: MouseEvent) => follow(event, () => onGo(to)),
  });
  return (
    <div className="inside top">
      <a className="brand poster" href="./">
        <Logo /> Co-op Copilot
      </a>
      <span className="label source">{source}</span>
      {problem && (
        <p className="label not-saved" role="alert">
          {problem}
        </p>
      )}
      <Shortcuts actions={{ ...actions, t: () => onGo(page === "tracker" ? "jobs" : "tracker") }} />
      <nav className="pages" aria-label="Pages">
        <a {...link("jobs", "./")}>Jobs</a>
        <a {...link("tracker", "?view=tracker")}>
          Tracker <span className="label">{count}</span>
        </a>
      </nav>
    </div>
  );
}
