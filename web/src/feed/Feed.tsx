import { useCallback, useLayoutEffect, useMemo, useRef } from "react";
import { canGoBack, jobAddress, type SetView, type View } from "../data/address.ts";
import type { Day } from "../data/days.ts";
import type { Job, Profile } from "../data/types.ts";
import { Wall } from "../hero/Wall.tsx";
import { monthOf } from "../profile/describe.ts";
import type { Verdict } from "../profile/flags.ts";
import { ProfileSentence } from "../profile/ProfileSentence.tsx";
import { withSkill } from "../profile/SkillsDialog.tsx";
import { Reader } from "../reader/Reader.tsx";
import type { Application } from "../tracker/tracker.ts";
import { useMedia } from "../ui/motion.ts";
import type { Key } from "../ui/Shortcuts.tsx";
import { FilterBar } from "./FilterBar.tsx";
import { choices, type Filters, judge, matches, order, waysOut } from "./filter.ts";
import { JobList } from "./JobList.tsx";

interface Props {
  jobs: Job[];
  profile: Profile;
  /** The profile that "start over" goes back to. */
  initialProfile: Profile;
  onProfile: (profile: Profile) => void;
  today: Day;
  view: View;
  setView: SetView;
  tracked: Map<string, Application>;
  onSave: (job: Job) => void;
  onApplied: (job: Job) => void;
  top: (actions: Partial<Record<Key, () => void>>) => React.ReactNode;
  /** False when your answers are only in this browser. */
  isInAccount: boolean;
  children: React.ReactNode;
}

/** The first page: who you are, all open jobs, and one posting. */
export function Feed(props: Props) {
  const { jobs, profile, initialProfile, onProfile, today, view, setView, tracked } = props;
  const { filters, job: address } = view;
  const isWide = useMedia("(min-width: 1000px)");
  const searchBox = useRef<HTMLInputElement>(null);
  const feed = useRef<HTMLElement>(null);
  const listPosition = useRef(0);

  const judged = useMemo(
    () => order(jobs.map((job) => judge(job, profile, today))),
    [jobs, profile, today],
  );
  const shown = judged.filter((job) => matches(job, filters));
  const chosen = judged.find(({ job }) => jobAddress(job.id) === address);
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
    const isStillShown = chosen && matches(chosen, next);
    setView({ filters: next, job: isStillShown ? address : null });
  }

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

  const top = props.top({
    j: () => step(1),
    k: () => step(-1),
    s: () => open && props.onSave(open.job),
    "/": () => searchBox.current?.focus(),
    Escape: () => !isWide && chosen && closeJob(),
  });

  const reader = open && (
    <Reader
      key={open.job.id}
      judged={open}
      profile={profile}
      today={today}
      application={tracked.get(open.job.id)}
      onSave={() => props.onSave(open.job)}
      onApplied={() => props.onApplied(open.job)}
      onSkill={(name) => {
        // The job moves in the list, and another one could be the first. This one stays open.
        setView({ job: jobAddress(open.job.id) });
        onProfile(withSkill(profile, name));
      }}
      onBack={isWide ? undefined : closeJob}
    />
  );

  if (isReadingAlone) {
    return (
      <>
        <header className="hero on-blue">{top}</header>
        <main className="inside alone">{reader}</main>
      </>
    );
  }

  const isChanged = JSON.stringify(profile) !== JSON.stringify(initialProfile);
  return (
    <>
      <header className="hero on-blue">
        {top}
        <div className="inside hero-columns">
          <div>
            <h1 className="poster" tabIndex={-1}>
              Skip the <span className="whole">co-ops</span> that rule you out
            </h1>
            <ProfileSentence
              profile={profile}
              onChange={onProfile}
              today={monthOf(today)}
              jobs={jobs}
            />
            <p className="sentence-note">
              {props.isInAccount
                ? "Your answers are saved in your account, and the emails use them too."
                : "Your answers stay in this browser."}{" "}
              {isChanged && !props.isInAccount && (
                <button
                  type="button"
                  className="link-button"
                  onClick={() => onProfile(initialProfile)}
                >
                  Start over
                </button>
              )}
            </p>
          </div>
          <Wall
            jobs={judged}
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
          places={choices(judged, filters, "places")}
          terms={choices(judged, filters, "terms")}
          kinds={choices(judged, filters, "kinds")}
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
              tracked={tracked}
              onOpen={openJob}
              onSave={props.onSave}
            />
            {isWide && reader}
          </div>
        ) : (
          <Nothing ways={waysOut(judged, filters)} onPick={filterBy} />
        )}
      </main>
      {props.children}
    </>
  );
}

interface NothingProps {
  ways: ReturnType<typeof waysOut>;
  onPick: (filters: Filters) => void;
}

function Nothing({ ways, onPick }: NothingProps) {
  return (
    <div className="nothing">
      <h2 className="poster">No job fits all of that</h2>
      <p>Drop one filter to see jobs again:</p>
      <div className="actions">
        {ways.map(({ label, filters, count }) => (
          <button key={label} type="button" className="button" onClick={() => onPick(filters)}>
            Without {label} <b>{count}</b>
          </button>
        ))}
      </div>
    </div>
  );
}
