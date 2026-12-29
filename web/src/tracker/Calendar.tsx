import { addDays, type Day, describeDay } from "../data/days.ts";
import { monogram, Tile } from "../ui/Tile.tsx";
import type { Dated } from "./Agenda.tsx";
import type { Tracked, TrackerActions } from "./TrackerPage.tsx";
import { NEXT } from "./tracker.ts";

interface Props {
  dated: Dated[];
  all: Tracked[];
  today: Day;
  does: TrackerActions;
}

const DAYS = 28;
const MOST = 2;
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

/** This week and the next three. Drop a job on a day to plan it. */
export function Calendar({ dated, all, today, does }: Props) {
  const first = addDays(today, -new Date(today).getUTCDay());
  const days = Array.from({ length: DAYS }, (_, index) => addDays(first, index));
  return (
    <div className="calendar">
      <div className="weekdays label" aria-hidden="true">
        {WEEKDAYS.map((name) => (
          <span key={name}>{name}</span>
        ))}
      </div>
      <ol aria-label="The next four weeks">
        {days.map((day, index) => {
          const jobs = dated.filter((one) => one.next_day === day);
          const isPast = day < today;
          return (
            <li
              key={day}
              className={isPast ? "day past" : "day"}
              // An empty day has nothing to say to a screen reader.
              aria-hidden={jobs.length === 0 && day !== today}
              aria-current={day === today ? "date" : undefined}
              data-drop={isPast ? undefined : `day:${day}`}
            >
              <span className="day-name label">
                {index === 0 || day.endsWith("-01")
                  ? describeDay(day, day).replace(/^(...)\w*/, "$1")
                  : Number(day.slice(8))}
              </span>
              <span className="day-jobs">
                {jobs.slice(0, MOST).map((one) => (
                  <button
                    key={one.id}
                    type="button"
                    aria-label={`${monogram(one.company)}, ${NEXT[one.stage]?.task} ${one.company}, ${describeDay(day, today)}`}
                    title={`${NEXT[one.stage]?.task} ${one.company}`}
                    onClick={() => does.open(one.id)}
                  >
                    <Tile
                      company={one.company}
                      verdict={all.find((other) => other.one.id === one.id)?.verdict ?? "own"}
                      arrives
                    />
                  </button>
                ))}
                {jobs.length > MOST && <span className="label">+{jobs.length - MOST}</span>}
              </span>
            </li>
          );
        })}
      </ol>
      {all.length > 0 && (
        <p className="calendar-hint">Drag a job from below onto a day to plan it.</p>
      )}
    </div>
  );
}
