import type { Job, Start } from "../data/types.ts";
import { capital } from "../profile/describe.ts";
import type { Flag, Verdict } from "../profile/flags.ts";
import { placesOf, plain } from "./places.ts";

/** A job, and what it means for this person. */
export interface JudgedJob {
  job: Job;
  flags: Flag[];
  verdict: Verdict;
}

export interface Filters {
  search: string;
  /** Several choices in one list mean "or". The lists together mean "and". An empty list means "any". */
  places: string[];
  terms: string[];
  verdicts: Verdict[];
  savedOnly: boolean;
}

export const NO_FILTERS: Filters = {
  search: "",
  places: [],
  terms: [],
  verdicts: [],
  savedOnly: false,
};

export const UNKNOWN_TERM = "Doesn't say";

/** Schools in Canada have three terms, so every start date becomes one of them. */
export function termOf(start: Start | null): string {
  if (!start) return UNKNOWN_TERM;
  const { year, month, season } = start;
  if (month) return `${month < 5 ? "Winter" : month < 9 ? "Summer" : "Fall"} ${year}`;
  if (!season) return UNKNOWN_TERM;
  // "Spring" stays a term of its own: it is summer in one school and winter in another.
  return `${capital(season)} ${year}`;
}

export function matches({ job, verdict }: JudgedJob, filters: Filters, saved: Set<string>) {
  return (
    (!filters.savedOnly || saved.has(job.id)) &&
    (!filters.verdicts.length || filters.verdicts.includes(verdict)) &&
    (!filters.terms.length || filters.terms.includes(termOf(job.facts.start.value))) &&
    (!filters.places.length || placesOf(job).some((place) => filters.places.includes(place))) &&
    contains(job, filters.search)
  );
}

function contains(job: Job, search: string): boolean {
  const words = plain(search).split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  const text = plain(`${job.company} ${job.title} ${job.locations.join(" ")} ${job.text}`);
  return words.every((word) => text.includes(word));
}

export interface Choice {
  name: string;
  /** How many jobs this choice would show, with the other filters as they are. */
  count: number;
}

export function choices(
  jobs: JudgedJob[],
  filters: Filters,
  saved: Set<string>,
  list: "places" | "terms",
): Choice[] {
  const namesOf = ({ job }: JudgedJob) =>
    list === "places" ? placesOf(job) : [termOf(job.facts.start.value)];
  const counts = new Map(jobs.flatMap(namesOf).map((name) => [name, 0]));
  const others = { ...filters, [list]: [] };
  for (const job of jobs) {
    if (!matches(job, others, saved)) continue;
    for (const name of namesOf(job)) counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  const all = [...counts].map(([name, count]) => ({ name, count }));
  // Places by size. Terms by date, with "doesn't say" last.
  return list === "places"
    ? all.sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
    : all.sort((a, b) => termOrder(a.name) - termOrder(b.name));
}

function termOrder(name: string): number {
  const [season = "", year] = name.split(" ");
  const place = ["Winter", "Spring", "Summer", "Fall"].indexOf(season);
  return place < 0 ? Number.POSITIVE_INFINITY : Number(year) * 4 + place;
}

const VERDICT_ORDER: Verdict[] = ["clear", "check", "conflict"];

/** Jobs that rule you out go last. Inside a group, the newest comes first. */
export function order(jobs: JudgedJob[]): JudgedJob[] {
  return jobs.toSorted(
    (a, b) =>
      VERDICT_ORDER.indexOf(a.verdict) - VERDICT_ORDER.indexOf(b.verdict) ||
      (b.job.published ?? "").localeCompare(a.job.published ?? "") ||
      a.job.company.localeCompare(b.job.company),
  );
}

/** For "no results": each filter that, if you drop it, brings jobs back. */
export function waysOut(jobs: JudgedJob[], filters: Filters, saved: Set<string>) {
  const names: { label: string; without: Partial<Filters> }[] = [
    { label: `“${filters.search.trim()}”`, without: { search: "" } },
    { label: filters.places.join(" or "), without: { places: [] } },
    { label: filters.terms.join(" or "), without: { terms: [] } },
    { label: filters.verdicts.join(" or "), without: { verdicts: [] } },
    { label: "saved only", without: { savedOnly: false } },
  ];
  return names.flatMap(({ label, without }) => {
    const next = { ...filters, ...without };
    const count = jobs.filter((job) => matches(job, next, saved)).length;
    return count ? [{ label, filters: next, count }] : [];
  });
}
