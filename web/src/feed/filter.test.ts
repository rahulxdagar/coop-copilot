import { describe, expect, it } from "vitest";
import file from "../../public/data/jobs.json";
import { readView, writeView } from "../data/address.ts";
import type { Job, Profile } from "../data/types.ts";
import cases from "../profile/cases.json";
import {
  choices,
  groupOf,
  type JudgedJob,
  judge,
  matches,
  NO_FILTERS,
  order,
  termOf,
  waysOut,
} from "./filter.ts";
import { placeLabel, placesOf } from "./places.ts";

const TODAY = "2026-12-29";
const me = file.profile as Profile;
const judgeAll = (profile: Profile): JudgedJob[] =>
  (file.jobs as Job[]).map((job) => judge(job, profile, TODAY));
const jobs = judgeAll(me);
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
  const find = (filters: Partial<typeof NO_FILTERS>) =>
    jobs.filter((job) => matches(job, { ...NO_FILTERS, ...filters }));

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
    for (const { name, count } of choices(jobs, filters, "terms")) {
      expect(find({ ...filters, terms: [name] })).toHaveLength(count);
    }
    // The choice in the list itself does not hide the other choices.
    const places = choices(jobs, filters, "places");
    expect(places.find(({ name }) => name === "Toronto")?.count).toBeGreaterThan(1);
    expect(choices(jobs, NO_FILTERS, "terms").map(({ name }) => name)).toEqual([
      "Winter 2027",
      "Summer 2027",
      "Fall 2027",
      "Doesn't say",
    ]);
  });

  it("puts the best fit first and the jobs that rule you out last", () => {
    const groups = [...new Set(order(jobs).map(groupOf))];
    expect(groups).toEqual(["strong", "good", "long shot", "conflict"]);
    const strong = order(jobs).filter((job) => groupOf(job) === "strong");
    const named = strong.filter(({ job }) => job.facts.start.value);
    expect(strong.slice(0, named.length)).toEqual(named);
    const points = named.map(({ fit }) => fit?.points ?? 0);
    expect(points).toEqual(points.toSorted((a, b) => b - a));
  });

  it.each(cases.orders.map((ids, index) => ({ ids, profile: cases.profiles[index] as Profile })))(
    "has the same order as the emails",
    ({ ids, profile }) => {
      expect(order(judgeAll(profile)).map(({ job }) => job.id)).toEqual(ids);
    },
  );

  it("goes by verdict for somebody without a list of skills", () => {
    const { skills: _, ...before } = me;
    for (const profile of [before, { ...me, skills: [] }]) {
      const groups = [...new Set(order(judgeAll(profile)).map(groupOf))];
      expect(groups).toEqual(["clear", "check", "conflict"]);
    }
  });

  it("finds the jobs about data and AI", () => {
    const some = find({ kinds: ["data", "ai"] });
    expect(some.length).toBeGreaterThan(1);
    expect(some.length + find({ kinds: ["software"] }).length).toBe(jobs.length);
    expect(some.every(({ fit }) => fit?.kind !== "software")).toBe(true);
    expect(choices(jobs, NO_FILTERS, "kinds").map(({ name }) => name)).toEqual([
      "software",
      "data",
      "ai",
    ]);
  });

  it("offers a way out of an empty result", () => {
    const filters = { ...NO_FILTERS, places: ["Halifax"], search: "bank" };
    expect(find(filters)).toHaveLength(0);
    expect(waysOut(jobs, filters).map(({ label, count }) => [label, count])).toEqual([
      ["“bank”", 1],
      ["Halifax", find({ search: "bank" }).length],
    ]);
  });
});

it("a view survives the trip through the address", () => {
  const view = {
    page: "tracker" as const,
    filters: {
      search: "c++ & rust",
      places: ["Montréal", "Toronto"],
      terms: ["Doesn't say"],
      kinds: ["ai" as const],
      verdicts: ["clear" as const],
    },
    job: "lever/a b/1",
  };
  expect(readView(writeView(view))).toEqual(view);
  expect(writeView({ page: "jobs", filters: NO_FILTERS, job: null })).toBe("");
  expect(readView("?show=nonsense&kind=chips").filters).toEqual(NO_FILTERS);
});
