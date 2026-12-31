import type { FactName, Facts } from "../data/types.ts";

/** A stretch of the posting, with the facts that were read from it. */
export interface Piece {
  text: string;
  facts: FactName[];
}

export interface Line {
  /** Where the line starts in the posting. Used as a key. */
  at: number;
  heading: boolean;
  pieces: Piece[];
}

/**
 * Cuts the posting into lines, and each line where a quote starts or ends. One sentence can answer several
 * questions, and a quote can run over two lines.
 */
export function highlight(text: string, facts: Facts): Line[] {
  const quotes = findQuotes(text, facts);
  const lines = text.split("\n");
  let at = 0;
  return lines.map((line, index) => {
    const start = at;
    const end = start + line.length;
    at = end + 1;
    const cuts = new Set([start, end]);
    for (const quote of quotes) {
      if (quote.start > start && quote.start < end) cuts.add(quote.start);
      if (quote.end > start && quote.end < end) cuts.add(quote.end);
    }
    const sorted = [...cuts].sort((a, b) => a - b);
    const pieces = sorted.slice(0, -1).map((from, i) => ({
      text: text.slice(from, sorted[i + 1]),
      facts: quotes.filter((q) => q.start <= from && from < q.end).map((q) => q.fact),
    }));
    return { at: start, heading: isHeading(line, lines[index + 1]), pieces };
  });
}

function findQuotes(text: string, facts: Facts) {
  return (Object.keys(facts) as FactName[]).flatMap((fact) =>
    (facts[fact]?.quotes ?? []).flatMap((quote) => {
      const start = text.indexOf(quote);
      return start < 0 ? [] : [{ fact, start, end: start + quote.length }];
    }),
  );
}

const LONGEST_HEADING = 45;

/** The boards give plain text, so a heading is guessed: a short line with a longer one under it. */
function isHeading(line: string, next = ""): boolean {
  if (!line || line.length > LONGEST_HEADING || /[.,;!?)]$/.test(line)) return false;
  return line.endsWith(":") || line === line.toUpperCase() || next.length > LONGEST_HEADING;
}
