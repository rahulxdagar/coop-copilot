import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { jobAddress, type Page, useView } from "./data/address.ts";
import { describeDay, describeDue } from "./data/days.ts";
import { loadJobs } from "./data/load.ts";
import { useRemembered } from "./data/remember.ts";
import { useToday } from "./data/today.ts";
import type { Job, JobFile } from "./data/types.ts";
import { Feed } from "./feed/Feed.tsx";
import { DEFAULT_PROFILE, isProfile } from "./profile/profile.ts";
import { TrackerPage } from "./tracker/TrackerPage.tsx";
import { isUntouched, move, track } from "./tracker/tracker.ts";
import { useTracker } from "./tracker/useTracker.ts";
import type { Key } from "./ui/Shortcuts.tsx";
import { Toast } from "./ui/Toast.tsx";
import { Top } from "./ui/Top.tsx";

type State = { file: JobFile } | { error: string } | "loading";

export function App() {
  const [state, setState] = useState<State>("loading");
  const [attempt, setAttempt] = useState(0);

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new attempt loads again
  useEffect(() => {
    const abort = new AbortController();
    setState("loading");
    loadJobs(abort.signal).then(
      (file) => setState({ file }),
      (error: Error) => abort.signal.aborted || setState({ error: error.message }),
    );
    return () => abort.abort();
  }, [attempt]);

  if (state === "loading") return <Waiting />;
  if ("error" in state) {
    return <Failed reason={state.error} onRetry={() => setAttempt(attempt + 1)} />;
  }
  return <Ready file={state.file} />;
}

const TITLES: Record<Page, string> = {
  jobs: "Co-op Copilot",
  tracker: "Your applications | Co-op Copilot",
};

function Ready({ file }: { file: JobFile }) {
  const initialProfile = file.profile ?? DEFAULT_PROFILE;
  // Made-up jobs and real jobs each have their own memory in this browser.
  const space = file.sample ? "demo" : "jobs";
  const today = useToday(file);
  const [profile, setProfile] = useRemembered(`${space}:profile`, () => initialProfile, isProfile);
  const tracker = useTracker(space, file, today);
  const [view, setView] = useView();
  const { page } = view;

  const { applications } = tracker;
  const tracked = useMemo(() => new Map(applications.map((one) => [one.id, one])), [applications]);

  const goTo = useCallback(
    (next: Page, job: string | null = null) => {
      setView({ page: next, job }, "push");
      window.scrollTo(0, 0);
    },
    [setView],
  );

  // A new page starts at its title, for the eyes and for a screen reader.
  const lastPage = useRef(page);
  useEffect(() => {
    document.title = TITLES[page];
    if (lastPage.current === page) return;
    lastPage.current = page;
    document.querySelector<HTMLElement>("h1")?.focus({ preventScroll: true });
  }, [page]);

  /** The star. It never throws away anything you wrote: then it opens your notes instead. */
  function save(job: Job) {
    const mine = tracked.get(job.id);
    if (!mine) tracker.put(track(job, today), "Saved to your tracker");
    else if (isUntouched(mine)) tracker.remove(mine.id);
    else goTo("tracker", jobAddress(mine.id));
  }

  function applied(job: Job) {
    const next = move(tracked.get(job.id) ?? track(job, today), "applied", today);
    tracker.put(next, `Applied. Follow up ${describeDue(next.next_day ?? today, today)}.`);
  }

  const top = (actions: Partial<Record<Key, () => void>>) => (
    <Top
      page={page}
      source={
        file.sample
          ? "Demo with made-up companies"
          : `Checked ${describeDay(file.made_at.slice(0, 10), today)}`
      }
      count={applications.filter((one) => one.stage !== "closed").length}
      onGo={goTo}
      actions={actions}
    />
  );

  if (page === "tracker") {
    return (
      <TrackerPage
        tracker={tracker}
        openJobs={file.jobs}
        profile={profile}
        today={today}
        address={view.job}
        setView={setView}
        top={top}
        onFindJobs={() => goTo("jobs")}
      >
        <Foot sample={file.sample} />
      </TrackerPage>
    );
  }
  return (
    <>
      <Feed
        jobs={file.jobs}
        profile={profile}
        initialProfile={initialProfile}
        onProfile={setProfile}
        today={today}
        view={view}
        setView={setView}
        tracked={tracked}
        onSave={save}
        onApplied={applied}
        top={top}
      >
        <Foot sample={file.sample} />
      </Feed>
      <Toast message={tracker.message} />
    </>
  );
}

function Waiting() {
  return (
    <div className="hero on-blue plain-page">
      <div className="inside">
        <h1 className="poster" role="status">
          Reading the postings
        </h1>
        <div className="wall-grid waiting" aria-hidden="true">
          {Array.from({ length: 24 }, (_, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: these squares are all the same
            <span key={index} className="tile" style={{ animationDelay: `${index * 45}ms` }} />
          ))}
        </div>
      </div>
    </div>
  );
}

function Failed({ reason, onRetry }: { reason: string; onRetry: () => void }) {
  return (
    <div className="hero on-blue plain-page">
      <div className="inside" role="alert">
        <h1 className="poster">The jobs didn’t load</h1>
        <p>
          {reason}. Check your connection, then try again. Your tracker is still in this browser.
        </p>
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      </div>
    </div>
  );
}

function Foot({ sample }: { sample: boolean }) {
  return (
    <footer className="foot on-ink">
      <div className="inside foot-columns">
        <p className="poster">Read it before you apply</p>
        <div>
          <p>
            Fixed rules read each posting and always show the words they used. They can be wrong,
            and “doesn’t say” can mean that they missed it.
          </p>
          <p>
            {sample
              ? "The companies on this page are made up. The real app reads the public job boards of 40 companies that hire students in Canada."
              : "Jobs come from the public job boards of 40 companies that hire students in Canada."}
          </p>
        </div>
        <p>
          <a href="https://github.com/rahulxdagar/coop-copilot">Code on GitHub</a>
        </p>
      </div>
    </footer>
  );
}
