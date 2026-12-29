import type { Day } from "../data/days.ts";
import type { Graduation, Months, Season, Start, YearMonth } from "../data/types.ts";

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
] as const;

export function monthName(month: number): string {
  return MONTHS[month - 1] ?? "";
}

export function describeMonth({ year, month }: YearMonth): string {
  return `${monthName(month)} ${year}`;
}

/** "Aug 2028", for tight places. */
export function shortMonth({ year, month }: YearMonth): string {
  return `${monthName(month).slice(0, 3)} ${year}`;
}

export function describeMonths({ minimum, maximum }: Months): string {
  if (maximum === null) return `${minimum} months or longer`;
  if (minimum === maximum) return minimum === 1 ? "1 month" : `${minimum} months`;
  return `${minimum} to ${maximum} months`;
}

export function describeStart({ year, month, season }: Start): string {
  if (month) return describeMonth({ year, month });
  return season ? `${season} ${year}` : String(year);
}

export function capital(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function describeGraduation({ earliest, latest }: Graduation): string {
  if (earliest && latest) return `between ${describeMonth(earliest)} and ${describeMonth(latest)}`;
  if (earliest) return `in ${describeMonth(earliest)} or later`;
  return latest ? `by ${describeMonth(latest)}` : "";
}

export function describeYears(count: number): string {
  return count === 1 ? "1 year" : `${count} years`;
}

/** The months a term can start in. "Spring" is January in the US and May at Waterloo. */
const SEASON_MONTHS: Record<Season, [first: number, last: number]> = {
  winter: [1, 2],
  spring: [1, 5],
  summer: [4, 7],
  fall: [8, 10],
};

/** The first and last month in which the job can start. */
export function startRange({ year, month, season }: Start): [YearMonth, YearMonth] {
  const [first, last] = month ? [month, month] : season ? SEASON_MONTHS[season] : [1, 12];
  return [
    { year, month: first },
    { year, month: last },
  ];
}

/** Counts months from year 0, so that dates can be compared and subtracted. */
export function monthCount({ year, month }: YearMonth): number {
  return year * 12 + month - 1;
}

export function monthOf(day: Day): YearMonth {
  return { year: Number(day.slice(0, 4)), month: Number(day.slice(5, 7)) };
}

export function fromMonthCount(count: number): YearMonth {
  return { year: Math.floor(count / 12), month: (count % 12) + 1 };
}

export function addMonths(start: YearMonth, months: number): YearMonth {
  return fromMonthCount(monthCount(start) + months);
}
