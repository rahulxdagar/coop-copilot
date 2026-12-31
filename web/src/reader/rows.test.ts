import { describe, expect, it } from "vitest";
import file from "../../public/data/jobs.json";
import type { FactName, Facts, Job, Profile } from "../data/types.ts";
import { findFlags, verdict } from "../profile/flags.ts";
import { highlight } from "./highlight.ts";
import { readRows } from "./rows.ts";

const TODAY = "2026-12-29";
const jobs = file.jobs as Job[];
const me = file.profile as Profile;

function read(company: string, change: Partial<Profile> = {}) {
  const { facts } = jobs.find((job) => job.company === company) as Job;
  const profile = { ...me, ...change };
  const flags = findFlags(facts, profile, TODAY);
  const { rows, missing } = readRows(facts, flags, profile, TODAY);
  const row = (fact: FactName) => rows.find((one) => one.fact === fact);
  return { row, missing, verdict: verdict(flags) };
}

describe("what the posting asks", () => {
  it("follows your answer about French", () => {
    const words = "Fluent in French and English, because our shops work in both.";
    expect(read("Maison Tuque").row("french")).toMatchObject({
      state: "conflict",
      message: "Asks for French",
      quotes: [words],
    });
    const speaker = read("Maison Tuque", { speaks_french: true });
    expect(speaker.row("french")).toMatchObject({ state: "fits", asks: "You need it" });
    expect(speaker.verdict).toBe("clear");
  });

  it("knows which programs pay only for citizens and permanent residents", () => {
    expect(read("Accordion Analytics").verdict).toBe("conflict");
    expect(read("Accordion Analytics", { citizen_or_permanent_resident: true }).verdict).toBe(
      "clear",
    );
  });

  it("compares the start with the month you can start in", () => {
    expect(read("Snowbank Payments").row("start")?.state).toBe("fits");
    const later = read("Snowbank Payments", { available_from: { year: 2027, month: 9 } });
    expect(later.row("start")?.message).toBe("Starts in May 2027, you can start in September 2027");
  });

  it("does not list a rare condition as missing", () => {
    expect(read("Lighthouse Hosting").missing).toContain("deadline");
    expect(read("Lighthouse Hosting").missing).not.toContain("french");
  });

  it("still reads a job that was saved before the newer conditions existed", () => {
    const { facts, text } = jobs.find((job) => job.company === "Snowbank Payments") as Job;
    const old = Object.fromEntries(Object.entries(facts).slice(0, 9)) as unknown as Facts;
    expect(Object.keys(old).at(-1)).toBe("deadline");
    const flags = findFlags(old, me, TODAY);
    expect(flags).toEqual([]);
    expect(readRows(old, flags, me, TODAY).rows.length).toBeGreaterThan(3);
    expect(highlight(text, old).length).toBeGreaterThan(5);
  });
});
