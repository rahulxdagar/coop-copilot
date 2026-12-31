import { describe, expect, it } from "vitest";
import {
  addDays,
  dayOf,
  daysBetween,
  describeDay,
  describeDue,
  describeMoment,
  howFar,
  howLongAgo,
  isDay,
} from "./days.ts";

const TODAY = "2026-12-29";
const inDays = (count: number) => addDays(TODAY, count);

describe("days", () => {
  it("count over the new year and over a clock change", () => {
    expect(inDays(7)).toBe("2027-01-05");
    expect(daysBetween(TODAY, "2027-01-05")).toBe(7);
    expect(addDays("2027-03-13", 1)).toBe("2027-03-14");
    expect(daysBetween("2027-03-13", "2027-03-15")).toBe(2);
  });

  it("are the day where you are, also late in the evening", () => {
    expect(dayOf(new Date(2026, 11, 29, 23, 59))).toBe(TODAY);
  });

  it("say when something happened, on the clock where you are", () => {
    const late = new Date(2026, 11, 29, 23, 27);
    expect(describeMoment(late, TODAY)).toMatch(/^today at 11:27/);
    expect(describeMoment(late, inDays(1))).toMatch(
      /^December 29, 2026 at 11:27|^December 29 at 11:27/,
    );
  });

  it("refuse text that is not a day", () => {
    expect(["2027-02-28", "2027-02-31x", "2027-13-01", "", null].map(isDay)).toEqual([
      true,
      false,
      false,
      false,
      false,
    ]);
  });

  it("read like a person says them", () => {
    expect([-2, -1, 0, 1, 5].map((count) => howFar(inDays(count), TODAY))).toEqual([
      "2 days ago",
      "yesterday",
      "today",
      "tomorrow",
      "in 5 days",
    ]);
    expect([1, 0, -13, -14, -59, -61, -200].map((n) => howLongAgo(inDays(n), TODAY))).toEqual([
      "today",
      "today",
      "13 days ago",
      "2 weeks ago",
      "8 weeks ago",
      "2 months ago",
      "6 months ago",
    ]);
    expect(describeDay(TODAY, TODAY)).toBe("December 29");
    expect(describeDay("2027-01-05", TODAY)).toBe("January 5, 2027");
    expect(describeDue("2027-01-05", TODAY)).toBe("January 5, in 7 days");
    expect(describeDue("2027-08-01", TODAY)).toBe("August 1, 2027, in 215 days");
  });
});
