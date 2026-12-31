import { addDays, type Day, isDay } from "../data/days.ts";
import type { Job } from "../data/types.ts";
import { placeLabel } from "../feed/places.ts";

export const STAGES = ["saved", "applied", "interview", "offer", "closed"] as const;
export type Stage = (typeof STAGES)[number];

export const STAGE_NAMES: Record<Stage, string> = {
  saved: "Saved",
  applied: "Applied",
  interview: "Interview",
  offer: "Offer",
  closed: "Closed",
};

/** One job you follow. This is what is stored, so a change here must still read what is stored already. */
export interface Application {
  /** The id of the job, or "own#..." for a job you found somewhere else. */
  id: string;
  company: string;
  title: string;
  place: string;
  url: string;
  stage: Stage;
  /** The day it came into each stage, up to the one it is in. */
  moved: Partial<Record<Stage, Day>>;
  /** The one date that matters now. What it means depends on the stage, see NEXT. */
  next_day: Day | null;
  resume: string;
  notes: string;
  /** A copy, because companies take postings down, often before the interview. */
  posting: Job | null;
}

interface Next {
  /** The name of the date field. */
  field: string;
  /** What there is to do, before the company's name. */
  task: string;
  /** The button that says it is done, if one press is enough. */
  done?: string;
}

/** What the date means in each stage. A closed job has nothing left to do. */
export const NEXT: Record<Stage, Next | null> = {
  saved: { field: "Apply by", task: "Apply to", done: "I applied" },
  applied: { field: "Follow up on", task: "Follow up with", done: "I followed up" },
  interview: { field: "Interview on", task: "Interview with", done: "It’s done" },
  offer: { field: "Answer by", task: "Answer" },
  closed: null,
};

const FOLLOW_UP_AFTER = 7;

export function track(job: Job, today: Day): Application {
  return {
    ...own({ company: job.company, title: job.title, place: placeLabel(job), url: job.url }, today),
    id: job.id,
    next_day: job.facts.deadline.value,
    posting: job,
  };
}

/** A job from another website, or from a person. */
export function own(
  about: Pick<Application, "company" | "title" | "place" | "url">,
  today: Day,
): Application {
  return {
    ...about,
    id: `own#${crypto.randomUUID()}`,
    stage: "saved",
    moved: { saved: today },
    next_day: null,
    resume: "",
    notes: "",
    posting: null,
  };
}

/**
 * The old date meant something else, so a new stage starts with a new date. Going back forgets the later
 * stages, because it usually means that you pressed the wrong button.
 */
export function move(application: Application, stage: Stage, today: Day): Application {
  if (stage === application.stage) return application;
  const next_day =
    stage === "applied"
      ? addDays(today, FOLLOW_UP_AFTER)
      : stage === "saved"
        ? (application.posting?.facts.deadline.value ?? null)
        : null;
  const moved: Application["moved"] = { [stage]: application.moved[stage] ?? today };
  for (const earlier of STAGES.slice(0, STAGES.indexOf(stage))) {
    const day = application.moved[earlier];
    if (day) moved[earlier] = day;
  }
  return { ...application, stage, next_day, moved };
}

/** The step that usually comes next, and the button for it. */
export const STEPS: Partial<Record<Stage, { to: Stage; label: string }>> = {
  saved: { to: "applied", label: "I applied" },
  applied: { to: "interview", label: "Got an interview" },
  interview: { to: "offer", label: "Got an offer" },
};

/** True if you only pressed the star, so that nothing is lost when you press it again. */
export function isUntouched({ stage, next_day, resume, notes, posting }: Application): boolean {
  return (
    stage === "saved" &&
    !resume &&
    !notes &&
    posting !== null &&
    next_day === posting.facts.deadline.value
  );
}

/** The jobs you follow, by every id that the job has now. Lists can have it under other ids than you saved. */
export function followed(applications: Application[], jobs: Job[]): Map<string, Application> {
  const byId = new Map(applications.map((one) => [one.id, one]));
  for (const { id, also = [] } of jobs) {
    const mine = also.map((other) => byId.get(other)).find(Boolean);
    if (mine && !byId.has(id)) byId.set(id, mine);
  }
  return byId;
}

export function put(applications: Application[], changed: Application): Application[] {
  return applications.some((one) => one.id === changed.id)
    ? applications.map((one) => (one.id === changed.id ? changed : one))
    : [...applications, changed];
}

export function without(applications: Application[], id: string): Application[] {
  return applications.filter((one) => one.id !== id);
}

/** The button next to a task: you applied, you followed up and wait another week, or you had the interview. */
export function finish(application: Application, today: Day): Application {
  if (application.stage === "saved") return move(application, "applied", today);
  const next_day = application.stage === "applied" ? addDays(today, FOLLOW_UP_AFTER) : null;
  return { ...application, next_day };
}

/** Everything with a date, the most urgent first. */
export function agenda(applications: Application[]): (Application & { next_day: Day })[] {
  return applications
    .filter((one): one is Application & { next_day: Day } =>
      Boolean(one.next_day && NEXT[one.stage]),
    )
    .toSorted((a, b) => a.next_day.localeCompare(b.next_day) || a.company.localeCompare(b.company));
}

/** In a column: what has the first date comes first, what has no date comes last. */
export function inStage(applications: Application[], stage: Stage): Application[] {
  return applications
    .filter((one) => one.stage === stage)
    .toSorted(
      (a, b) =>
        (a.next_day ?? "9").localeCompare(b.next_day ?? "9") || a.company.localeCompare(b.company),
    );
}

export function isTracker(value: unknown): value is Application[] {
  return Array.isArray(value) && value.every(isApplication);
}

export function isApplication(value: unknown): value is Application {
  const one = value as Application | null;
  return (
    typeof one === "object" &&
    one !== null &&
    [one.id, one.company, one.title, one.place, one.url, one.resume, one.notes].every(
      (text) => typeof text === "string",
    ) &&
    STAGES.includes(one.stage) &&
    typeof one.moved === "object" &&
    one.moved !== null &&
    Object.values(one.moved).every(isDay) &&
    (one.next_day === null || isDay(one.next_day)) &&
    (one.posting === null || (typeof one.posting === "object" && isPosting(one.posting)))
  );
}

function isPosting({ company, title, locations, text, facts }: Job): boolean {
  return (
    [company, title, text].every((part) => typeof part === "string") &&
    Array.isArray(locations) &&
    typeof facts === "object" &&
    facts !== null &&
    "deadline" in facts &&
    Object.values(facts).every((fact) => Array.isArray(fact?.quotes))
  );
}

/** The file you can download and load again, for example in another browser. */
export function toBackup(applications: Application[], now: Date): string {
  return JSON.stringify({ made_at: now.toISOString(), applications }, null, 1);
}

/** Adds the jobs of a backup. If a job is in both, the backup wins. */
export function restore(backup: string, current: Application[]): Application[] {
  let applications: unknown;
  try {
    applications = (JSON.parse(backup) as { applications?: unknown }).applications;
  } catch {
    applications = null;
  }
  if (!isTracker(applications)) throw new Error("This file is not a tracker backup");
  const loaded = new Set(applications.map((one) => one.id));
  return [...current.filter((one) => !loaded.has(one.id)), ...applications];
}
