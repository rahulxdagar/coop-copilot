import { describe, expect, it } from "vitest";
import type { Facts, Profile } from "../data/types.ts";
import cases from "./cases.json";
import { findFlags } from "./flags.ts";

describe("the profile check gives the same answers as the Python version", () => {
  it.each(cases.profiles.map((profile, index) => ({ profile, index })))(
    "profile $index",
    ({ profile, index }) => {
      for (const posting of cases.postings) {
        const flags = findFlags(posting.facts as Facts, profile as Profile, cases.today);
        const answers = flags.map(({ level, message, quotes }) => ({ level, message, quotes }));
        expect(answers).toEqual(posting.flags[index]);
      }
    },
  );
});
