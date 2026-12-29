import { describe, expect, it } from "vitest";
import file from "../../public/data/jobs.json";
import type { Fact, Facts } from "../data/types.ts";
import { highlight } from "./highlight.ts";

const nothing: Fact<never> = { status: "unknown", value: null, quotes: [] };
const none: Facts = {
  term_length: nothing,
  start: nothing,
  experience: nothing,
  education: nothing,
  graduation: nothing,
  returns_to_school: nothing,
  school: nothing,
  work_authorization: nothing,
  deadline: nothing,
};
const quoted = (...quotes: string[]) => ({ status: "found" as const, value: null, quotes });

describe("highlight", () => {
  it("marks the exact words, and all facts that share a sentence", () => {
    const [line] = highlight("Hello. Four months in May. Bye.", {
      ...none,
      term_length: quoted("Four months in May."),
      start: quoted("Four months in May."),
    });
    expect(line?.pieces).toEqual([
      { text: "Hello. ", facts: [] },
      { text: "Four months in May.", facts: ["term_length", "start"] },
      { text: " Bye.", facts: [] },
    ]);
  });

  it("marks a quote that runs over two lines", () => {
    const lines = highlight("Duration\n6 months\nOther", {
      ...none,
      term_length: quoted("Duration\n6 months"),
    });
    expect(lines.map((line) => line.pieces.map((piece) => piece.facts.length))).toEqual([
      [1],
      [1],
      [0],
    ]);
  });

  it("ignores words that are only in the title", () => {
    const [line] = highlight("Text", { ...none, start: quoted("Summer 2027") });
    expect(line?.pieces).toEqual([{ text: "Text", facts: [] }]);
  });

  it("never changes a word of any sample posting", () => {
    for (const job of file.jobs) {
      const lines = highlight(job.text, job.facts as Facts);
      const text = lines.map((line) => line.pieces.map((piece) => piece.text).join("")).join("\n");
      expect(text).toBe(job.text);
    }
  });
});
