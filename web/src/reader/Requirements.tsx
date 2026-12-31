import { useMemo, useRef, useState } from "react";
import type { Day } from "../data/days.ts";
import type { FactName, Job, Profile } from "../data/types.ts";
import { monthOf } from "../profile/describe.ts";
import type { Flag } from "../profile/flags.ts";
import { prefersLessMotion } from "../ui/motion.ts";
import { highlight } from "./highlight.ts";
import { LABELS, type Row, readRows } from "./rows.ts";
import { Timeline } from "./Timeline.tsx";

interface Props {
  job: Job;
  flags: Flag[];
  profile: Profile;
  today: Day;
  /** The headings of the two parts, and those inside the posting. */
  headings: readonly ["h2", "h3"] | readonly ["h3", "h4"];
}

const MARKS: Record<Row["state"], [sign: string, meaning: string]> = {
  fits: ["✓", "fits you"],
  check: ["?", "check this"],
  conflict: ["×", "rules you out"],
  info: ["", ""],
};

/** What the posting asks, and the posting itself with those words marked. */
export function Requirements({ job, flags, profile, today, headings: [Part, Small] }: Props) {
  const [marked, setMarked] = useState<FactName | null>(null);
  const words = useRef<HTMLElement>(null);
  const lines = useMemo(() => (job.text ? highlight(job.text, job.facts) : []), [job]);
  const { rows, missing } = readRows(job.facts, flags, profile, today);
  const levels = new Map(rows.map((row) => [row.fact, row.state]));

  function show(fact: FactName) {
    setMarked(fact);
    const mark = words.current?.querySelector(`[data-facts~="${fact}"]`);
    mark?.scrollIntoView({ block: "center", behavior: prefersLessMotion() ? "auto" : "smooth" });
    mark?.parentElement?.animate?.([{ translate: "10px 0" }, { translate: "0 0" }], {
      duration: 350,
      delay: 250,
      easing: "cubic-bezier(0.2, 0.9, 0.25, 1)",
    });
  }

  return (
    <>
      <section aria-labelledby="asks-title">
        <Part className="poster reader-part" id="asks-title">
          What it asks
        </Part>
        {rows.length > 0 && (
          <ul className="asks">
            {rows.map((row) => (
              <AskRow
                key={row.fact}
                row={row}
                isMarked={marked === row.fact}
                onShow={() => show(row.fact)}
              />
            ))}
          </ul>
        )}
        {missing.length > 0 && (
          <p className="missing">
            <b>It doesn’t say:</b> {missing.map((fact) => LABELS[fact].toLowerCase()).join(", ")}.
          </p>
        )}
        <Timeline facts={job.facts} graduation={profile.graduation} today={monthOf(today)} />
      </section>

      <section className="posting" aria-labelledby="posting-title" ref={words}>
        <Part className="poster reader-part" id="posting-title">
          The posting
        </Part>
        {!job.text && (
          <p>This job is from a list that only has its title. Open the posting to read the rest.</p>
        )}
        {lines.map((line) => {
          const Block = line.heading ? Small : "p";
          return (
            <Block key={line.at} className={line.heading ? "posting-heading" : undefined}>
              {line.pieces.map((piece, index) =>
                piece.facts.length ? (
                  <mark
                    // biome-ignore lint/suspicious/noArrayIndexKey: the pieces of a line never move
                    key={index}
                    data-facts={piece.facts.join(" ")}
                    data-strong={marked !== null && piece.facts.includes(marked)}
                    className={
                      piece.facts.some((fact) => levels.get(fact) === "conflict") ? "against" : ""
                    }
                  >
                    {piece.text}
                  </mark>
                ) : (
                  piece.text
                ),
              )}
            </Block>
          );
        })}
      </section>
    </>
  );
}

function AskRow({ row, isMarked, onShow }: { row: Row; isMarked: boolean; onShow: () => void }) {
  const [sign, meaning] = MARKS[row.state];
  const isProblem = row.state !== "fits" && row.state !== "info";
  return (
    <li className={`ask ${row.state}`}>
      <button type="button" onClick={onShow} aria-pressed={isMarked}>
        <span className="ask-label label">{row.label}</span>
        <span className="ask-words">
          <span className="ask-value">{row.asks}</span>
          {row.message && <span className="ask-message">{row.message}</span>}
          {isProblem &&
            row.quotes.map((quote) => (
              <q className="ask-quote" key={quote}>
                {quote}
              </q>
            ))}
        </span>
        <span className="ask-mark poster" title={meaning}>
          <span aria-hidden="true">{sign}</span>
          <span className="hidden-text">{meaning}</span>
        </span>
      </button>
    </li>
  );
}
