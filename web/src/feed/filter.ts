import type { Day } from "../data/days.ts";
import type { Facts, Job, JobKind, Profile, Start } from "../data/types.ts";
import { capital, monthOf } from "../profile/describe.ts";
import { type Fit, type FitLevel, findFit, mainKind } from "../profile/fit.ts";
import { type Flag, findFlags, type Verdict, verdict } from "../profile/flags.ts";
import { placesOf, plain } from "./places.ts";

/** A job, and what it means for this person. */
export interface JudgedJob {
  job: Job;
  flags: Flag[];
  verdict: Verdict;
  /** Null for somebody without a list of skills. */
  fit: Fit | null;
}

export function judge(job: Job, me: Profile, today: Day): JudgedJob {
  const flags = findFlags(job.facts, me, today);
  const fit = findFit(job.skills, job.facts, me, monthOf(today));
  return { job, flags, verdict: verdict(flags), fit };
}

export interface Filters {
  search: string;
  /** Several choices in one list mean "or". The lists together mean "and". An empty list means "any". */
  places: string[];
  terms: string[];
  kinds: JobKind[];
  verdicts: Verdict[];
}

export const NO_FILTERS: Filters = {
  search: "",
  places: [],
  terms: [],
  kinds: [],
  verdicts: [],
};

export const KIND_NAMES: Record<JobKind, string> = { software: "Software", data: "Data", ai: "AI" };

function kindsOf({ skills }: Job): JobKind[] {
  return skills ? [mainKind(skills)] : [];
}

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

export function matches({ job, verdict }: JudgedJob, filters: Filters) {
  return (
    (!filters.verdicts.length || filters.verdicts.includes(verdict)) &&
    (!filters.terms.length || filters.terms.includes(termOf(job.facts.start.value))) &&
    (!filters.kinds.length || kindsOf(job).some((kind) => filters.kinds.includes(kind))) &&
    (!filters.places.length || placesOf(job).some((place) => filters.places.includes(place))) &&
    contains(job, filters.search)
  );
}

function contains(job: Job, search: string): boolean {
  const words = plain(search).split(/\s+/).filter(Boolean);
  if (!words.length) return true;
  let text = searchTexts.get(job);
  if (text === undefined) {
    text = plain(`${job.company} ${job.title} ${job.locations.join(" ")} ${job.text}`);
    searchTexts.set(job, text);
  }
  return words.every((word) => text.includes(word));
}

/** Making a text plain takes much longer than searching it, so it happens once and not for every key. */
const searchTexts = new WeakMap<Job, string>();

export interface Choice {
  name: string;
  /** How many jobs this choice would show, with the other filters as they are. */
  count: number;
}

export function choices(
  jobs: JudgedJob[],
  filters: Filters,
  list: "places" | "terms" | "kinds",
): Choice[] {
  const namesOf = ({ job }: JudgedJob): string[] => {
    if (list === "kinds") return kindsOf(job);
    return list === "places" ? placesOf(job) : [termOf(job.facts.start.value)];
  };
  const counts = new Map(jobs.flatMap(namesOf).map((name) => [name, 0]));
  const others = { ...filters, [list]: [] };
  for (const job of jobs) {
    if (!matches(job, others)) continue;
    for (const name of namesOf(job)) counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  const all = [...counts].map(([name, count]) => ({ name, count }));
  if (list === "kinds") return all.sort((a, b) => kindOrder(a.name) - kindOrder(b.name));
  // Places by size. Terms by date, with "doesn't say" last.
  return list === "places"
    ? all.sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
    : all.sort((a, b) => termOrder(a.name) - termOrder(b.name));
}

const kindOrder = (name: string) => Object.keys(KIND_NAMES).indexOf(name);

function termOrder(name: string): number {
  const [season = "", year] = name.split(" ");
  const place = ["Winter", "Spring", "Summer", "Fall"].indexOf(season);
  return place < 0 ? Number.POSITIVE_INFINITY : Number(year) * 4 + place;
}

/** The jobs are listed by how well they fit, or by verdict for somebody without a list of skills. */
export type Group = FitLevel | Verdict;

const GROUPS: Group[] = ["strong", "good", "long shot", "clear", "check", "conflict"];

export function groupOf({ verdict, fit }: JudgedJob): Group {
  return verdict === "conflict" || !fit ? verdict : fit.level;
}

/**
 * Jobs that rule you out go last. Inside a group, first those that name a start, then the best fit, then the
 * newest. The emails have the same order, see matches.py, and cases.json holds both to it.
 */
export function order(jobs: JudgedJob[]): JudgedJob[] {
  const place = new Map(jobs.map((one) => [one, GROUPS.indexOf(groupOf(one))]));
  return jobs.toSorted(
    (a, b) =>
      (place.get(a) ?? 0) - (place.get(b) ?? 0) ||
      (a.fit && b.fit
        ? startOrder(a.job.facts) - startOrder(b.job.facts) || b.fit.points - a.fit.points
        : 0) ||
      (b.job.published ?? "").localeCompare(a.job.published ?? "") ||
      a.job.company.localeCompare(b.job.company) ||
      a.job.title.localeCompare(b.job.title),
  );
}

/** Jobs that want somebody soon come last. */
function startOrder({ start, starts_now }: Facts): number {
  if (start.value) return 0;
  return (starts_now?.status ?? "unknown") === "unknown" ? 1 : 2;
}

/** For "no results": each filter that, if you drop it, brings jobs back. */
export function waysOut(jobs: JudgedJob[], filters: Filters) {
  const names: { label: string; without: Partial<Filters> }[] = [
    { label: `“${filters.search.trim()}”`, without: { search: "" } },
    { label: filters.places.join(" or "), without: { places: [] } },
    { label: filters.terms.join(" or "), without: { terms: [] } },
    {
      label: filters.kinds.map((kind) => KIND_NAMES[kind]).join(" or "),
      without: { kinds: [] },
    },
    { label: filters.verdicts.join(" or "), without: { verdicts: [] } },
  ];
  return names.flatMap(({ label, without }) => {
    const next = { ...filters, ...without };
    const count = jobs.filter((job) => matches(job, next)).length;
    return count ? [{ label, filters: next, count }] : [];
  });
}
