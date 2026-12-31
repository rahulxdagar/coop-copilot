import type { Facts, JobKind, Profile, Skill, YearMonth } from "../data/types.ts";
import { laterThan } from "./flags.ts";

/**
 * How well a job fits you, by the skills that the posting names. The same as `backend/src/coop/fit.py`, which
 * the emails use, and `cases.json` holds both to the same results. Why these numbers: see docs/fit.md.
 */
export interface Fit {
  level: FitLevel;
  points: number;
  /** What most of the job is about. */
  kind: JobKind;
  have: string[];
  missing: string[];
}

export type FitLevel = "strong" | "good" | "long shot";

const HAVE = 2;
const MISSING = -1;
/** For the core of another job, such as chip design. */
const MISSING_CORE = -4;
/** The title says what the job is about, so its skills count three times. */
const IN_TITLE = 3;
const STRONG = 12;
const GOOD = 2;

/** Null for somebody who did not say what they can do, and for files from before skills were read. */
export function findFit(
  skills: Skill[] | undefined,
  facts: Facts,
  me: Profile,
  thisMonth: YearMonth,
): Fit | null {
  if (!skills || !me.skills?.length) return null;
  const mine = new Set(me.skills);
  let points = 0;
  for (const { name, kind, in_title } of skills) {
    const worth = mine.has(name) ? HAVE : kind === "other" ? MISSING_CORE : MISSING;
    points += worth * (in_title ? IN_TITLE : 1);
  }
  // A job is not a strong fit if only its title could be read, or if it probably starts too early.
  const isSure = !facts.unread?.value && !isProbablyTooEarly(facts, me, thisMonth);
  return {
    level: points >= STRONG && isSure ? "strong" : points >= GOOD ? "good" : "long shot",
    points,
    kind: mainKind(skills),
    have: skills.filter(({ name }) => mine.has(name)).map(({ name }) => name),
    missing: skills.filter(({ name }) => !mine.has(name)).map(({ name }) => name),
  };
}

/** They want somebody soon, and do not say when. */
function isProbablyTooEarly(facts: Facts, me: Profile, thisMonth: YearMonth): boolean {
  return (
    facts.start.status === "unknown" &&
    facts.starts_now?.status === "unclear" &&
    laterThan(me.available_from, thisMonth) !== undefined
  );
}

export type Mix = Record<JobKind, number>;

/** How much the posting is about each kind of work. */
export function mixOf(skills: Skill[]): Mix {
  const mix: Mix = { software: 0, data: 0, ai: 0 };
  for (const { kind, in_title } of skills) {
    if (kind === "any" || kind === "other") continue;
    mix[kind] += in_title ? IN_TITLE : 1;
  }
  return mix;
}

/** Software, if nothing points to data or AI more. */
export function mainKind(skills: Skill[]): JobKind {
  const { software, data, ai } = mixOf(skills);
  if (software >= data + ai) return "software";
  return data >= ai ? "data" : "ai";
}

/** The name of the resume to send. */
export function resumeFor(fit: Fit | null, me: Profile): string | null {
  return (fit && me.resumes?.[fit.kind]) || null;
}
