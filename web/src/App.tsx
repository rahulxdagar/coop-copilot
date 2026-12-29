import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { canGoBack, jobAddress, useView } from "./data/address.ts";
import { dayOf } from "./data/days.ts";
import { loadJobs } from "./data/load.ts";
import { useRemembered } from "./data/remember.ts";
import type { JobFile } from "./data/types.ts";
import { FilterBar } from "./feed/FilterBar.tsx";
import { choices, type Filters, type JudgedJob, matches, order, waysOut } from "./feed/filter.ts";
import { JobList } from "./feed/JobList.tsx";
import { Wall } from "./hero/Wall.tsx";
import { monthOf } from "./profile/describe.ts";
import { findFlags, type Verdict, verdict } from "./profile/flags.ts";
import { ProfileSentence } from "./profile/ProfileSentence.tsx";
import { DEFAULT_PROFILE, isProfile } from "./profile/profile.ts";
import { Reader, readableDate } from "./reader/Reader.tsx";
import { Logo, Star } from "./ui/icons.tsx";
import { useMedia } from "./ui/motion.ts";
import { Shortcuts } from "./ui/Shortcuts.tsx";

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

const isIdList = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((id) => typeof id === "string");

function Ready({ file }: { file: JobFile }) {
  const initialProfile = file.profile ?? DEFAULT_PROFILE;
  // Made-up jobs and real jobs each have their own memory in this browser.
  const space = file.sample ? "demo" : "jobs";
  const [profile, setProfile] = useRemembered(`${space}:profile`, initialProfile, isProfile);
  const [savedIds, setSavedIds] = useRemembered<string[]>(`${space}:saved`, [], isIdList);
  const [{ filters, job: address }, setView] = useView();
  const [toast, setToast] = useState<{ text: string; undo: () => void } | null>(null);
  const isWide = useMedia("(min-width: 1000px)");
  const searchBox = useRef<HTMLInputElement>(null);
  const feed = useRef<HTMLElement>(null);
  const listPosition = useRef(0);

  const saved = useMemo(() => new Set(savedIds), [savedIds]);
  // The made-up jobs always look as they did on the day they were written.
  const today = useMemo(() => dayOf(file.sample ? new Date(file.made_at) : new Date()), [file]);

  const jobs = useMemo<JudgedJob[]>(
    () =>
      file.jobs
        .filter((job) => job.software)
        .map((job) => {
          const flags = findFlags(job.facts, profile, today);
          return { job, flags, verdict: verdict(flags) };
        }),
    [file, profile, today],
  );
  const shown = order(jobs.filter((job) => matches(job, filters, saved)));
  const chosen = jobs.find(({ job }) => jobAddress(job.id) === address);
  // On a wide screen there is always a posting to look at.
  const open = chosen ?? (isWide ? shown[0] : undefined);
  const openId = open?.job.id ?? null;

  const openJob = useCallback(
    (id: string) => {
      listPosition.current = window.scrollY;
      setView({ job: jobAddress(id) }, "push");
    },
    [setView],
  );

  const closeJob = useCallback(() => {
    if (canGoBack()) history.back();
    else setView({ job: null });
  }, [setView]);

  // On a phone the list comes back where you left it, also with the browser's own Back button.
  const isReadingAlone = !isWide && chosen !== undefined;
  const wasReadingAlone = useRef(false);
  useLayoutEffect(() => {
    if (isReadingAlone) window.scrollTo(0, 0);
    else if (wasReadingAlone.current) window.scrollTo(0, listPosition.current);
    wasReadingAlone.current = isReadingAlone;
  }, [isReadingAlone]);

  /** Closes the open job if the new filters hide it. */
  function filterBy(next: Filters) {
    const isStillShown = chosen && matches(chosen, next, saved);
    setView({ filters: next, job: isStillShown ? address : null });
  }

  const toggleSaved = useCallback(
    (id: string) => {
      const before = savedIds;
      const isSaved = before.includes(id);
      setSavedIds(isSaved ? before.filter((other) => other !== id) : [...before, id]);
      setToast({
        text: isSaved ? "Removed from saved" : "Saved in this browser",
        undo: () => {
          setSavedIds(before);
          setToast(null);
        },
      });
    },
    [savedIds, setSavedIds],
  );

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 5000);
    return () => clearTimeout(timer);
  }, [toast]);

  function toggleVerdict(name: Verdict) {
    const { verdicts } = filters;
    const next = verdicts.includes(name)
      ? verdicts.filter((other) => other !== name)
      : [...verdicts, name];
    filterBy({ ...filters, verdicts: next });
  }

  function step(by: number) {
    const now = shown.findIndex(({ job }) => job.id === openId);
    const next = shown[Math.min(Math.max(now + by, 0), shown.length - 1)];
    if (!next) return;
    setView({ job: jobAddress(next.job.id) });
    if (isWide) {
      document
        .querySelector(`[data-slide="${CSS.escape(next.job.id)}"]`)
        ?.scrollIntoView({ block: "center" });
    }
  }

  const isChanged = JSON.stringify(profile) !== JSON.stringify(initialProfile);
  const reader = open && (
    <Reader
      key={open.job.id}
      judged={open}
      profile={profile}
      today={today}
      isSaved={saved.has(open.job.id)}
      onSave={() => toggleSaved(open.job.id)}
      onBack={isWide ? undefined : closeJob}
    />
  );

  const top = (
    <div className="inside top">
      <a className="brand poster" href="./">
        <Logo /> Co-op Copilot
      </a>
      <span className="label">
        {file.sample ? "Demo with made-up companies" : `Checked ${readableDate(file.made_at)}`}
      </span>
      <Shortcuts
        actions={{
          j: () => step(1),
          k: () => step(-1),
          s: () => openId && toggleSaved(openId),
          "/": () => searchBox.current?.focus(),
          Escape: () => !isWide && chosen && closeJob(),
        }}
      />
      <button
        type="button"
        className="top-button"
        aria-pressed={filters.savedOnly}
        onClick={() => {
          setView({ filters: { ...filters, savedOnly: !filters.savedOnly }, job: null }, "push");
          requestAnimationFrame(() => feed.current?.scrollIntoView());
        }}
      >
        <Star filled={filters.savedOnly} /> Saved {savedIds.length}
      </button>
    </div>
  );

  const message = (
    <div className="toast" role="status">
      {toast && (
        <p>
          {toast.text}
          <button type="button" className="link-button" onClick={toast.undo}>
            Undo
          </button>
        </p>
      )}
    </div>
  );

  if (isReadingAlone) {
    return (
      <>
        <header className="hero on-blue">{top}</header>
        <main className="inside alone">{reader}</main>
        {message}
      </>
    );
  }

  return (
    <>
      <header className="hero on-blue">
        {top}
        <div className="inside hero-columns">
          <div>
            <h1 className="poster">
              Skip the <span className="whole">co-ops</span> that rule you out
            </h1>
            <ProfileSentence profile={profile} onChange={setProfile} today={monthOf(today)} />
            <p className="sentence-note">
              Your answers stay in this browser.{" "}
              {isChanged && (
                <button
                  type="button"
                  className="link-button"
                  onClick={() => setProfile(initialProfile)}
                >
                  Start over
                </button>
              )}
            </p>
          </div>
          <Wall
            jobs={jobs}
            visible={new Set(shown.map(({ job }) => job.id))}
            verdicts={filters.verdicts}
            onVerdict={toggleVerdict}
            onOpen={(id) => {
              openJob(id);
              if (isWide) requestAnimationFrame(() => feed.current?.scrollIntoView());
            }}
          />
        </div>
      </header>
      <main className="inside feed" ref={feed}>
        <FilterBar
          filters={filters}
          places={choices(jobs, filters, saved, "places")}
          terms={choices(jobs, filters, saved, "terms")}
          found={shown.length}
          searchBox={searchBox}
          onChange={filterBy}
        />
        {shown.length ? (
          <div className="feed-columns">
            <JobList
              jobs={shown}
              today={today}
              open={isWide ? openId : null}
              saved={saved}
              onOpen={openJob}
              onSave={toggleSaved}
            />
            {isWide && reader}
          </div>
        ) : (
          <Nothing
            isEmptyShelf={filters.savedOnly && !savedIds.length}
            ways={waysOut(jobs, filters, saved)}
            onPick={filterBy}
          />
        )}
      </main>
      <Foot sample={file.sample} />
      {message}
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
          {reason}. Check your connection, then try again. Your saved jobs are still in this
          browser.
        </p>
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      </div>
    </div>
  );
}

interface NothingProps {
  isEmptyShelf: boolean;
  ways: ReturnType<typeof waysOut>;
  onPick: (filters: ReturnType<typeof waysOut>[number]["filters"]) => void;
}

function Nothing({ isEmptyShelf, ways, onPick }: NothingProps) {
  return (
    <div className="nothing">
      <h2 className="poster">{isEmptyShelf ? "Nothing saved yet" : "No job fits all of that"}</h2>
      <p>
        {isEmptyShelf
          ? "Press the star next to a job to keep it here."
          : "Drop one filter to see jobs again:"}
      </p>
      <div className="actions">
        {ways.map(({ label, filters, count }) => (
          <button key={label} type="button" className="button" onClick={() => onPick(filters)}>
            {isEmptyShelf ? "Show all jobs" : `Without ${label}`} <b>{count}</b>
          </button>
        ))}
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
