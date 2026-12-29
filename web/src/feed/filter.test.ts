import { describe, expect, it } from "vitest";
import file from "../../public/data/jobs.json";
import { readView, writeView } from "../data/address.ts";
import type { Job, Profile } from "../data/types.ts";
import { findFlags, verdict } from "../profile/flags.ts";
import { choices, type JudgedJob, matches, NO_FILTERS, order, termOf, waysOut } from "./filter.ts";
import { placeLabel, placesOf } from "./places.ts";

const jobs: JudgedJob[] = (file.jobs as Job[]).map((job) => {
  const flags = findFlags(job.facts, file.profile as Profile, { year: 2026, month: 12 });
  return { job, flags, verdict: verdict(flags) };
});
const nobody = new Set<string>();
const at = (...locations: string[]) => ({ locations });

describe("places", () => {
  it.each([
    [["Toronto, Ontario, Canada"], ["Toronto"]],
    [["Hub - Toronto, Canada", "Hub - New York, United States"], ["Toronto"]],
    [["Toronto Headquarters, Canada"], ["Toronto"]],
    [["Vancouver. BC, Canada"], ["Vancouver"]],
    [["Montreal, Quebec, Canada"], ["Montréal"]],
    [["London, United Kingdom", "Remote US"], []],
    [["Remote, Canada"], ["Remote"]],
    [["Ontario"], []],
  ])("%j is in %j", (locations, places) => {
    expect(placesOf(at(...locations))).toEqual(places);
  });

  it("shows the Canadian place when a job has many", () => {
    expect(placeLabel(at("United States", "Hong Kong", "Canada"))).toBe("Canada");
    expect(placeLabel(at("Ontario"))).toBe("Ontario");
  });
});

describe("terms", () => {
  it.each([
    [{ year: 2027, month: 1, season: null }, "Winter 2027"],
    [{ year: 2027, month: 5, season: null }, "Summer 2027"],
    [{ year: 2027, month: 9, season: null }, "Fall 2027"],
    [{ year: 2027, month: null, season: "fall" as const }, "Fall 2027"],
    [null, "Doesn't say"],
  ])("%j is %s", (start, term) => {
    expect(termOf(start)).toBe(term);
  });
});

describe("filters", () => {
  const find = (filters: Partial<typeof NO_FILTERS>, saved = nobody) =>
    jobs.filter((job) => matches(job, { ...NO_FILTERS, ...filters }, saved));

  it("searches every word, without accents", () => {
    expect(find({ search: "montreal machine" }).map(({ job }) => job.company)).toEqual([
      "Toque Health",
    ]);
    expect(find({ search: "   " })).toHaveLength(jobs.length);
  });

  it("means 'or' inside a list and 'and' between lists", () => {
    const both = find({ places: ["Ottawa", "Montréal"] });
    expect(both.length).toBe(
      find({ places: ["Ottawa"] }).length + find({ places: ["Montréal"] }).length,
    );
    expect(
      find({ places: ["Ottawa"], terms: ["Fall 2027"] }).map(({ job }) => job.company),
    ).toEqual(["Lockwood Signal"]);
  });

  it("counts what each choice would show", () => {
    const filters = { ...NO_FILTERS, places: ["Ottawa"] };
    for (const { name, count } of choices(jobs, filters, nobody, "terms")) {
      expect(find({ ...filters, terms: [name] })).toHaveLength(count);
    }
    // The choice in the list itself does not hide the other choices.
    const places = choices(jobs, filters, nobody, "places");
    expect(places.find(({ name }) => name === "Toronto")?.count).toBeGreaterThan(1);
    expect(choices(jobs, NO_FILTERS, nobody, "terms").map(({ name }) => name)).toEqual([
      "Winter 2027",
      "Summer 2027",
      "Fall 2027",
      "Doesn't say",
    ]);
  });

  it("puts the jobs that rule you out last", () => {
    const verdicts = order(jobs).map((job) => job.verdict);
    expect(verdicts).toEqual(
      verdicts.toSorted((a, b) => {
        const rank = ["clear", "check", "conflict"];
        return rank.indexOf(a) - rank.indexOf(b);
      }),
    );
  });

  it("offers a way out of an empty result", () => {
    const filters = { ...NO_FILTERS, places: ["Halifax"], search: "bank" };
    expect(find(filters)).toHaveLength(0);
    expect(waysOut(jobs, filters, nobody).map(({ label, count }) => [label, count])).toEqual([
      ["“bank”", 1],
      ["Halifax", find({ search: "bank" }).length],
    ]);
  });
});

it("a view survives the trip through the address", () => {
  const view = {
    filters: {
      search: "c++ & rust",
      places: ["Montréal", "Toronto"],
      terms: ["Doesn't say"],
      verdicts: ["clear" as const],
      savedOnly: true,
    },
    job: "lever/a b/1",
  };
  expect(readView(writeView(view))).toEqual(view);
  expect(writeView({ filters: NO_FILTERS, job: null })).toBe("");
  expect(readView("?show=nonsense").filters.verdicts).toEqual([]);
});
