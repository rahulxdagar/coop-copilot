import { describe, expect, it } from "vitest";
import file from "../../public/data/jobs.json";

import type { Job } from "../data/types.ts";
import { urgency } from "../ui/Due.tsx";
import { demoTracker } from "./demo.ts";
import {
  type Application,
  agenda,
  finish,
  followed,
  inStage,
  isTracker,
  move,
  own,
  restore,
  toBackup,
  track,
} from "./tracker.ts";

const TODAY = "2026-12-29";
const jobs = file.jobs as Job[];
const job = (company: string) => jobs.find((one) => one.company === company) as Job;

describe("the tracker", () => {
  const saved = track(job("Gravy Boat"), TODAY);

  it("starts with the company's deadline and a copy of the posting", () => {
    expect(saved).toMatchObject({ stage: "saved", next_day: "2027-01-05", place: "Montréal" });
    expect(saved.posting?.text).toContain("300 people order lunch");
    expect(track(job("Caribou Compute"), TODAY).next_day).toBeNull();
  });

  it("knows a job again when it comes from another place", () => {
    const moved: Job = { ...job("Gravy Boat"), id: "JOB#lever#new", also: [saved.id] };
    const mine = followed([saved], [moved, job("Caribou Compute")]);
    expect(mine.get(moved.id)).toBe(saved);
    expect(mine.get(job("Caribou Compute").id)).toBeUndefined();
    const both = track(moved, TODAY);
    expect(followed([saved, both], [moved]).get(moved.id)).toBe(both);
  });

  it("gives every stage its own date", () => {
    const applied = move(saved, "applied", TODAY);
    expect(applied).toMatchObject({
      next_day: "2027-01-05",
      moved: { saved: TODAY, applied: TODAY },
    });
    const interview = move(applied, "interview", "2027-01-03");
    expect(interview.next_day).toBeNull();
    expect(move(interview, "saved", "2027-01-03").next_day).toBe("2027-01-05");
    expect(move(interview, "interview", "2027-01-09")).toBe(interview);
  });

  it("forgets the later stages when you go back, and keeps the day you applied", () => {
    const applied = move(saved, "applied", TODAY);
    const offer = move(applied, "offer", "2027-01-20");
    expect(offer.moved).toEqual({ saved: TODAY, applied: TODAY, offer: "2027-01-20" });
    expect(move(offer, "applied", "2027-01-21")).toMatchObject({
      next_day: "2027-01-28",
      moved: { saved: TODAY, applied: TODAY },
    });
    expect(move(offer, "applied", "2027-01-21").moved.offer).toBeUndefined();
  });

  it("finishes a task: apply, then follow up every week", () => {
    const applied = finish(saved, TODAY);
    expect(applied.stage).toBe("applied");
    expect(finish(applied, "2027-01-06")).toMatchObject({
      stage: "applied",
      next_day: "2027-01-13",
      moved: { applied: TODAY },
    });
  });

  it("has nothing left to plan after an interview", () => {
    const interview = { ...move(saved, "interview", TODAY), next_day: TODAY };
    expect(finish(interview, TODAY)).toMatchObject({ stage: "interview", next_day: null });
  });

  it("puts the most urgent first and leaves out what is closed", () => {
    const list = [
      { ...saved, id: "a", next_day: "2027-02-01" },
      { ...saved, id: "b", next_day: "2026-12-01" },
      { ...saved, id: "c", next_day: null },
      { ...saved, id: "d", next_day: "2026-12-30", stage: "closed" as const },
    ];
    expect(agenda(list).map((one) => one.id)).toEqual(["b", "a"]);
    expect(inStage(list, "saved").map((one) => one.id)).toEqual(["b", "a", "c"]);
    expect(
      ["2026-12-28", TODAY, "2027-01-05", "2027-01-06"].map((day) => urgency(day, TODAY)),
    ).toEqual(["late", "soon", "soon", "later"]);
  });

  it("comes back from a backup, and the backup wins", () => {
    const mine = own({ company: "Café", title: "Intern", place: "", url: "" }, TODAY);
    const changed: Application = { ...saved, notes: "older note" };
    const backup = toBackup([changed], new Date());
    expect(restore(backup, [mine, saved])).toEqual([mine, changed]);
  });

  it.each(["", "[]", "{}", '{"applications":[{"id":"x"}]}'])("refuses the file %j", (text) => {
    expect(() => restore(text, [])).toThrow("not a tracker backup");
  });

  it("has a valid demo", () => {
    const demo = demoTracker(jobs, TODAY);
    expect(demo).toHaveLength(7);
    expect(isTracker(JSON.parse(JSON.stringify(demo)))).toBe(true);
  });
});
