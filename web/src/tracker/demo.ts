import { addDays, type Day } from "../data/days.ts";
import type { Job } from "../data/types.ts";
import { type Application, type Stage, track } from "./tracker.ts";

interface Example {
  company: string;
  /** Each stage with the day it began, counted from today. */
  moved: Partial<Record<Stage, number>>;
  stage: Stage;
  next?: number;
  resume?: string;
  notes?: string;
}

const EXAMPLES: Example[] = [
  { company: "Gravy Boat", stage: "saved", moved: { saved: -2 }, next: 7 },
  { company: "Two Rivers AI", stage: "saved", moved: { saved: -1 }, next: 3 },
  {
    company: "Ice Road Logistics",
    stage: "applied",
    moved: { saved: -13, applied: -9 },
    next: -2,
    resume: "Testing v1",
  },
  {
    company: "Caribou Compute",
    stage: "applied",
    moved: { saved: -7, applied: -7 },
    next: 0,
    resume: "Platform v2",
    notes: "Met Priya from the night team at the career fair.",
  },
  {
    company: "Portage Maps",
    stage: "interview",
    moved: { saved: -8, applied: -8, interview: -1 },
    next: 9,
    resume: "Full stack v3",
    notes: "Ask how they test on old phones. Show the ski route project.",
  },
  {
    company: "Toque Health",
    stage: "offer",
    moved: { saved: -17, applied: -16, interview: -9, offer: -1 },
    next: 10,
    resume: "Machine learning v2",
  },
  {
    company: "Lockwood Signal",
    stage: "closed",
    moved: { saved: -20, closed: -19 },
    notes: "Needs a security clearance.",
  },
];

/** Fills the tracker of the demo, so that there is something to try. */
export function demoTracker(jobs: Job[], today: Day): Application[] {
  return EXAMPLES.flatMap(({ company, stage, moved, next, resume = "", notes = "" }) => {
    const job = jobs.find((other) => other.company === company);
    if (!job) return [];
    const days = Object.entries(moved).map(([name, day]) => [name, addDays(today, day)]);
    return {
      ...track(job, today),
      stage,
      moved: Object.fromEntries(days),
      next_day: next === undefined ? null : addDays(today, next),
      resume,
      notes,
    };
  });
}
