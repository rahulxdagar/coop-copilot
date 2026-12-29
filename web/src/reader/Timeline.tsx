import type { Facts, Season, Start, YearMonth } from "../data/types.ts";
import {
  addMonths,
  describeMonth,
  describeStart,
  fromMonthCount,
  monthCount,
  monthName,
} from "../profile/describe.ts";

interface Props {
  facts: Facts;
  graduation: YearMonth;
  today: YearMonth;
}

const LONGEST = 48;

/** The first month of each school term. "Spring" is left out, because schools do not agree on it. */
const TERM_STARTS: Partial<Record<Season, number>> = { winter: 1, summer: 5, fall: 9 };

function firstMonth({ year, month, season }: Start): YearMonth | null {
  const first = month ?? (season && TERM_STARTS[season]);
  return first ? { year, month: first } : null;
}

function sentence(value: Start, start: YearMonth, end: YearMonth | null): string {
  if (!value.month)
    return `Starts in ${describeStart(value)}, drawn here from ${monthName(start.month)}.`;
  const starts = `Starts in ${describeMonth(start)}`;
  return end ? `${starts}, ends in ${describeMonth(end)}.` : `${starts}. The length is not stated.`;
}

/** The job and your graduation on one line of months. */
export function Timeline({ facts, graduation, today }: Props) {
  const start = facts.start.value && firstMonth(facts.start.value);
  if (!facts.start.value || !start) return null;
  const length = facts.term_length.value;
  const months = length ? (length.maximum ?? length.minimum) : 1;
  const end = addMonths(start, months - 1);

  const first = Math.min(monthCount(today), monthCount(start));
  const last = Math.max(monthCount(end), monthCount(graduation)) + 1;
  if (last - first > LONGEST) return null;
  const cells = Array.from({ length: last - first + 1 }, (_, i) => fromMonthCount(first + i));
  const column = (month: YearMonth) => monthCount(month) - first + 1;

  const words = sentence(facts.start.value, start, length && end);
  const you = `You graduate in ${describeMonth(graduation)}.`;
  return (
    <figure className="timeline">
      <div
        className="months"
        aria-hidden="true"
        style={{ gridTemplateColumns: `repeat(${cells.length}, minmax(0, 1fr))` }}
      >
        {cells.map((cell, index) => (
          <span key={monthCount(cell)} className="month" style={{ gridColumn: index + 1 }}>
            {monthName(cell.month).charAt(0)}
          </span>
        ))}
        {cells.map(
          (cell, index) =>
            (index === 0 || cell.month === 1) &&
            // No room for "2026" above a single December.
            (cell.month < 12 || cells.length < 14) && (
              <span key={cell.year} className="year label" style={{ gridColumnStart: index + 1 }}>
                {cell.year}
              </span>
            ),
        )}
        <span
          className={length ? "bar" : "bar open"}
          key={`${monthCount(start)}-${months}`}
          style={{ gridColumn: `${column(start)} / span ${length ? months : 2}` }}
        />
        <span className="goal" style={{ gridColumn: column(graduation) }} />
      </div>
      <figcaption>
        <b>{words}</b> {you}
      </figcaption>
    </figure>
  );
}
