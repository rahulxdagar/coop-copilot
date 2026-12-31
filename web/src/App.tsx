import {
  Fragment,
  type ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";
import { jobAddress, type Page, useView } from "./data/address.ts";
import { describeDue, describeMoment } from "./data/days.ts";
import { loadJobs } from "./data/load.ts";
import { browserMemory, firstTracker, type Memory } from "./data/memory.ts";
import { useRemembered } from "./data/remember.ts";
import { useToday } from "./data/today.ts";
import type { Job, JobFile } from "./data/types.ts";
import { Feed } from "./feed/Feed.tsx";
import { judge } from "./feed/filter.ts";
import { resumeFor } from "./profile/fit.ts";
import { DEFAULT_PROFILE } from "./profile/profile.ts";
import { TrackerPage } from "./tracker/TrackerPage.tsx";
import { followed, isUntouched, move, track } from "./tracker/tracker.ts";
import { useTracker } from "./tracker/useTracker.ts";
import type { Key } from "./ui/Shortcuts.tsx";
import { Toast } from "./ui/Toast.tsx";
import { Top } from "./ui/Top.tsx";

type State = { file: JobFile; memory: Memory } | { error: string } | "loading";

export function App() {
  const [state, setState] = useState<State>("loading");
  const [attempt, setAttempt] = useState(0);

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new attempt loads again
  useEffect(() => {
    const abort = new AbortController();
    setState("loading");
    loadJobs(abort.signal).then(
      (file) => setState({ file, memory: browserMemory(file) }),
      (error: Error) => abort.signal.aborted || setState({ error: error.message }),
    );
    return () => abort.abort();
  }, [attempt]);

  if (state === "loading") return <Waiting />;
  if ("error" in state) {
    return (
      <Failed reason={state.error} onRetry={() => setAttempt(attempt + 1)}>
        Your tracker is still in this browser.
      </Failed>
    );
  }
  return <Ready {...state} />;
}

const TITLES: Record<Page, string> = {
  jobs: "Co-op Copilot",
  tracker: "Your applications | Co-op Copilot",
};

const noProblem = { onProblem: () => () => {}, problem: () => null };

/** Everything after the jobs are there. The demo and the private version both use it. */
export function Ready({ file, memory }: { file: JobFile; memory: Memory }) {
  const { account } = memory;
  const initialProfile = file.profile ?? DEFAULT_PROFILE;
  const today = useToday(file);
  const [profile, setProfile] = useRemembered(memory.profile, () => initialProfile);
  const tracker = useTracker(memory.applications, () => firstTracker(file, today));
  const { onProblem, problem } = account ?? noProblem;
  const notSaved = useSyncExternalStore(onProblem, problem);
  const [view, setView] = useView();
  const { page } = view;

  const { applications } = tracker;
  const tracked = useMemo(() => followed(applications, file.jobs), [applications, file.jobs]);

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
    const resume = next.resume || resumeFor(judge(job, profile, today).fit, profile) || "";
    tracker.put(
      { ...next, resume },
      `Applied. Follow up ${describeDue(next.next_day ?? today, today)}.`,
    );
  }

  const top = (actions: Partial<Record<Key, () => void>>) => (
    <Top
      page={page}
      source={
        file.sample
          ? "Demo with made-up companies"
          : `Checked ${describeMoment(new Date(file.made_at), today)}`
      }
      problem={notSaved}
      count={applications.filter((one) => one.stage !== "closed").length}
      onGo={goTo}
      actions={actions}
    />
  );

  const foot = <Foot sample={file.sample} onLogOut={account?.logOut} />;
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
        isInAccount={account !== null}
      >
        {foot}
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
        isInAccount={account !== null}
      >
        {foot}
      </Feed>
      <Toast message={tracker.message} />
    </>
  );
}

export function Waiting() {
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

interface FailedProps {
  reason: string;
  onRetry: () => void;
  /** Where your notes are now. */
  children: ReactNode;
}

export function Failed({ reason, onRetry, children }: FailedProps) {
  return (
    <div className="hero on-blue plain-page">
      <div className="inside" role="alert">
        <h1 className="poster">The jobs didn’t load</h1>
        <p>
          {reason}. Check your connection, then try again. {children}
        </p>
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      </div>
    </div>
  );
}

const LISTS = [
  ["Freehire", "https://freehire.me"],
  ["SimplifyJobs", "https://github.com/SimplifyJobs/Summer2027-Internships"],
  ["vanshb03", "https://github.com/vanshb03/Summer2027-Internships"],
] as const;

function Foot({ sample, onLogOut }: { sample: boolean; onLogOut?: (() => void) | undefined }) {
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
              ? "The companies on this page are made up. The real app reads the job boards of 90 companies that hire students in Canada, and three lists of jobs."
              : "Jobs come from the job boards of 90 companies that hire students in Canada, and from three lists:"}
            {!sample &&
              LISTS.map(([name, address], index) => (
                <Fragment key={name}>
                  {index ? ", " : " "}
                  <a href={address}>{name}</a>
                </Fragment>
              ))}
            {!sample && "."}
          </p>
        </div>
        <p>
          <a href="https://github.com/rahulxdagar/coop-copilot">Code on GitHub</a>
          {onLogOut && (
            <button type="button" className="link-button" onClick={onLogOut}>
              Log out
            </button>
          )}
        </p>
      </div>
    </footer>
  );
}
