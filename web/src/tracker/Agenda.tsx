import { useRef } from "react";
import type { Day } from "../data/days.ts";
import { Due, urgency } from "../ui/Due.tsx";
import { useSlide } from "../ui/motion.ts";
import { RollingNumber } from "../ui/RollingNumber.tsx";
import { Tile } from "../ui/Tile.tsx";
import type { Tracked, TrackerActions } from "./TrackerPage.tsx";
import { type Application, NEXT } from "./tracker.ts";

export type Dated = Application & { next_day: Day };

interface Props {
  /** The most urgent first. */
  dated: Dated[];
  all: Tracked[];
  today: Day;
  does: TrackerActions;
  onFindJobs: () => void;
}

const MOST = 4;

/** How much there is to do today, and what comes next. */
export function Agenda({ dated, all, today, does, onFindJobs }: Props) {
  const list = useRef<HTMLUListElement>(null);
  useSlide(list);
  const now = dated.filter((one) => one.next_day <= today).length;
  const near = dated.filter((one) => urgency(one.next_day, today) !== "later");
  // In a quiet week, the first thing after it.
  const shown = (near.length ? near : dated.slice(0, 1)).slice(0, MOST);

  return (
    <div>
      <h1 className="poster" tabIndex={-1}>
        {now ? (
          <>
            <RollingNumber value={now} /> {now === 1 ? "thing" : "things"} to do today
          </>
        ) : all.length ? (
          "Nothing to do today"
        ) : (
          "Nothing to track yet"
        )}
      </h1>
      {!all.length && (
        <div className="agenda-empty">
          <p>
            Press the star next to a job, and it waits here with its deadline, your notes and a copy
            of the posting.
          </p>
          <button type="button" className="button" onClick={onFindJobs}>
            Find a job
          </button>
        </div>
      )}
      <ul className="agenda" ref={list} aria-label="What to do next">
        {shown.map((one) => {
          const next = NEXT[one.stage];
          const judged = all.find((other) => other.one.id === one.id);
          return (
            <li key={one.id} data-slide={one.id}>
              <button type="button" className="agenda-open" onClick={() => does.open(one.id)}>
                <Tile company={one.company} verdict={judged?.verdict ?? "own"} />
                <span>
                  {next?.task} <b>{one.company}</b>
                  <Due day={one.next_day} today={today} />
                </span>
              </button>
              {next?.done && (one.stage !== "interview" || one.next_day <= today) && (
                <button
                  type="button"
                  className="button"
                  aria-label={`${next.done}: ${one.company}`}
                  onClick={() => does.finish(one)}
                >
                  {next.done}
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {near.length > MOST && <p>and {near.length - MOST} more this week</p>}
    </div>
  );
}
