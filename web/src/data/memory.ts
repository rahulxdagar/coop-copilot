import { isProfile } from "../profile/profile.ts";
import { demoTracker } from "../tracker/demo.ts";
import { type Application, isTracker, track } from "../tracker/tracker.ts";
import type { Account } from "./account.ts";
import type { Day } from "./days.ts";
import { inBrowser, type Keeper, read } from "./remember.ts";
import type { JobFile, Profile } from "./types.ts";

/** Where the app keeps what is yours. */
export interface Memory {
  profile: Keeper<Profile>;
  applications: Keeper<Application[]>;
  /** Null when everything stays in this browser. */
  account: Account | null;
}

/** Made-up jobs and real jobs each have their own memory in this browser. */
const spaceOf = (file: JobFile) => (file.sample ? "demo" : "jobs");

export function browserMemory(file: JobFile): Memory {
  const space = spaceOf(file);
  return {
    profile: inBrowser(`${space}:profile`, isProfile),
    applications: inBrowser(`${space}:applications`, isTracker),
    account: null,
  };
}

const isIdList = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((id) => typeof id === "string");

/** The demo starts with examples. Otherwise it starts with the jobs you saved before there was a tracker. */
export function firstTracker(file: JobFile, today: Day): Application[] {
  if (file.sample) return demoTracker(file.jobs, today);
  const saved = read(`${spaceOf(file)}:saved`, isIdList) ?? [];
  return file.jobs.filter((job) => saved.includes(job.id)).map((job) => track(job, today));
}
