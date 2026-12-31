/** Days are text such as "2027-01-15", so they sort and compare without time zones. */
export type Day = string;

const DAY_LENGTH = 24 * 60 * 60 * 1000;

/** The calendar day where you are. */
export function dayOf(moment: Date): Day {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${moment.getFullYear()}-${pad(moment.getMonth() + 1)}-${pad(moment.getDate())}`;
}

export function daysBetween(from: Day, to: Day): number {
  return Math.round((Date.parse(to) - Date.parse(from)) / DAY_LENGTH);
}

export function addDays(day: Day, count: number): Day {
  return new Date(Date.parse(day) + count * DAY_LENGTH).toISOString().slice(0, 10);
}

export function isDay(value: unknown): value is Day {
  return (
    typeof value === "string" && /^\d{4}-\d\d-\d\d$/.test(value) && !Number.isNaN(Date.parse(value))
  );
}

/** "January 15", with the year if it is not the current one. */
export function describeDay(day: Day, today?: Day): string {
  return new Date(day).toLocaleDateString("en-CA", {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
    ...(day.slice(0, 4) === today?.slice(0, 4) ? {} : { year: "numeric" }),
  });
}

/** "today at 11:27 p.m.", or "December 29 at 11:27 p.m.", on the clock where you are. */
export function describeMoment(moment: Date, today: Day): string {
  const day = dayOf(moment);
  const time = moment.toLocaleTimeString("en-CA", { hour: "numeric", minute: "2-digit" });
  return `${day === today ? "today" : describeDay(day, today)} at ${time}`;
}

const RELATIVE = new Intl.RelativeTimeFormat("en-CA", { numeric: "auto" });

/** "today", "tomorrow", "in 5 days", "3 days ago". */
export function howFar(day: Day, today: Day): string {
  return RELATIVE.format(daysBetween(today, day), "day");
}

/** "January 15, in 5 days". The year is only there when it is not obvious. */
export function describeDue(day: Day, today: Day): string {
  const isNear = Math.abs(daysBetween(today, day)) < 180;
  return `${describeDay(day, isNear ? day : today)}, ${howFar(day, today)}`;
}

/** The same for the past, in rounder numbers: "12 days ago", "3 weeks ago", "4 months ago". */
export function howLongAgo(day: Day, today: Day): string {
  // A company in a time zone ahead of yours can post "tomorrow".
  const days = Math.min(daysBetween(today, day), 0);
  if (days > -14) return RELATIVE.format(days, "day");
  if (days > -60) return RELATIVE.format(Math.ceil(days / 7), "week");
  return RELATIVE.format(Math.ceil(days / 30.4), "month");
}
