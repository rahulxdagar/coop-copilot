import { type ReactNode, useCallback, useEffect, useMemo, useRef } from "react";
import { canGoBack, jobAddress, type SetView } from "../data/address.ts";
import { type Day, describeDue } from "../data/days.ts";
import type { Job, Profile } from "../data/types.ts";
import { type Flag, findFlags, type Verdict, verdict } from "../profile/flags.ts";
import type { Key } from "../ui/Shortcuts.tsx";
import { Toast } from "../ui/Toast.tsx";
import { Agenda } from "./Agenda.tsx";
import { Board } from "./Board.tsx";
import { Calendar } from "./Calendar.tsx";
import { Copies } from "./Copies.tsx";
import { Sheet } from "./Sheet.tsx";
import {
  type Application,
  agenda,
  finish,
  move,
  NEXT,
  STAGE_NAMES,
  type Stage,
} from "./tracker.ts";
import type { Tracker } from "./useTracker.ts";

/** An application, and what its posting means for this person. */
export interface Tracked {
  one: Application;
  flags: Flag[];
  verdict: Verdict | "own";
  /** The company took the posting down. */
  isGone: boolean;
}

/** Everything the parts of the page can do. */
export interface TrackerActions {
  open: (id: string) => void;
  /** Applied, or followed up. */
  finish: (one: Application) => void;
  move: (one: Application, stage: Stage) => void;
  plan: (one: Application, day: Day) => void;
}

interface Props {
  tracker: Tracker;
  /** The jobs that are open now. */
  openJobs: Job[];
  profile: Profile;
  today: Day;
  address: string | null;
  setView: SetView;
  top: (actions: Partial<Record<Key, () => void>>) => ReactNode;
  onFindJobs: () => void;
  /** False when the tracker is only in this browser. */
  isInAccount: boolean;
  children: ReactNode;
}

/** " Follow up on January 5, in 7 days.", or nothing. */
function when({ stage, next_day }: Application, today: Day): string {
  const next = NEXT[stage];
  return next && next_day ? ` ${next.field} ${describeDue(next_day, today)}.` : "";
}

/** The second page: what to do next, and every job you follow. */
export function TrackerPage(props: Props) {
  const { tracker, openJobs, profile, today, address, setView } = props;
  const { applications } = tracker;

  const all = useMemo<Tracked[]>(() => {
    const open = new Set(openJobs.flatMap(({ id, also = [] }) => [id, ...also]));
    return applications.map((one) => {
      if (!one.posting) return { one, flags: [], verdict: "own", isGone: false };
      // A deadline that passed after you applied is no longer against you.
      const flags = findFlags(one.posting.facts, profile, one.moved.applied ?? today);
      return { one, flags, verdict: verdict(flags), isGone: !open.has(one.id) };
    });
  }, [applications, openJobs, profile, today]);
  const dated = agenda(applications);
  const opened = all.find(({ one }) => jobAddress(one.id) === address);

  const close = useCallback(() => {
    if (canGoBack()) history.back();
    else setView({ job: null });
  }, [setView]);

  // The browser gives the focus back to the card you opened. If the card moved to another stage or was
  // removed meanwhile, that fails, and the keyboard would start again at the top of the page.
  const openId = opened?.one.id;
  const lastOpen = useRef(openId);
  useEffect(() => {
    const id = lastOpen.current;
    lastOpen.current = openId;
    if (openId || !id || document.activeElement !== document.body) return;
    const card = document.querySelector<HTMLElement>(`.card[data-slide="${CSS.escape(id)}"] a`);
    (card ?? document.querySelector<HTMLElement>(".stage a, h1"))?.focus();
  }, [openId]);

  const does: TrackerActions = {
    open: (id) => setView({ job: jobAddress(id) }, "push"),
    finish(one) {
      const next = finish(one, today);
      tracker.put(next, `${one.stage === "saved" ? "Applied" : "Done"}.${when(next, today)}`);
    },
    move(one, stage) {
      if (stage === one.stage) return;
      const changed = move(one, stage, today);
      tracker.put(changed, `Moved to ${STAGE_NAMES[stage]}.${when(changed, today)}`);
    },
    plan(one, day) {
      const next = NEXT[one.stage];
      if (!next || day === one.next_day) return;
      tracker.put(
        { ...one, next_day: day },
        `${one.company}:${when({ ...one, next_day: day }, today)}`,
      );
    },
  };

  const message = <Toast message={tracker.message} />;
  return (
    <>
      <header className="hero on-blue">
        {props.top({})}
        <div className="inside hero-columns tracker-hero">
          <Agenda dated={dated} all={all} today={today} does={does} onFindJobs={props.onFindJobs} />
          <Calendar dated={dated} all={all} today={today} does={does} />
        </div>
      </header>
      <main className="inside tracker">
        <Board
          all={all}
          today={today}
          does={does}
          onAdd={(one) => tracker.put(one, `Added ${one.company}`)}
        />
        <Copies tracker={tracker} isInAccount={props.isInAccount} />
      </main>
      {props.children}
      {opened ? (
        <Sheet
          key={opened.one.id}
          tracked={opened}
          applications={applications}
          profile={profile}
          today={today}
          onChange={(changed) => tracker.put(changed)}
          onMove={(stage) => does.move(opened.one, stage)}
          onRemove={() => {
            close();
            tracker.remove(opened.one.id);
          }}
          onClose={close}
        >
          {message}
        </Sheet>
      ) : (
        message
      )}
    </>
  );
}
