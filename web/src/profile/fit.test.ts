import { describe, expect, it } from "vitest";
import type { Facts, Profile, Skill } from "../data/types.ts";
import cases from "./cases.json";
import { monthOf } from "./describe.ts";
import { findFit, mixOf, resumeFor } from "./fit.ts";

describe("the fit gives the same answers as the Python version", () => {
  it.each(cases.profiles.map((profile, index) => ({ profile: profile as Profile, index })))(
    "profile $index",
    ({ profile, index }) => {
      for (const posting of cases.postings) {
        const facts = posting.facts as Facts;
        const fit = findFit(posting.skills as Skill[], facts, profile, monthOf(cases.today));
        expect(fit).toEqual(posting.fits[index]);
        expect(resumeFor(fit, profile)).toBe(posting.resumes[index]);
      }
    },
  );
});

it("does not guess for files from before skills were read", () => {
  const { facts } = cases.postings[0] as unknown as { facts: Facts };
  const me = cases.profiles[0] as Profile;
  expect(findFit(undefined, facts, me, { year: 2026, month: 12 })).toBeNull();
});

it("mixes what the posting names, and the title counts three times", () => {
  const skill = (name: string, kind: Skill["kind"], in_title = false): Skill => ({
    name,
    kind,
    in_title,
    words: name,
  });
  const skills = [
    skill("LLMs", "ai", true),
    skill("SQL", "data"),
    skill("Java", "software"),
    skill("Python", "any"),
    skill("Verilog", "other"),
  ];
  expect(mixOf(skills)).toEqual({ software: 1, data: 1, ai: 3 });
});
