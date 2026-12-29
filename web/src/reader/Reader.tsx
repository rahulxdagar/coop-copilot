import { useEffect, useMemo, useRef, useState } from "react";
import { type Day, howLongAgo } from "../data/days.ts";
import { safeUrl } from "../data/load.ts";
import type { FactName, Profile } from "../data/types.ts";
import type { JudgedJob } from "../feed/filter.ts";
import { placeLabel } from "../feed/places.ts";
import { monthOf } from "../profile/describe.ts";
import type { Verdict } from "../profile/flags.ts";
import { Star } from "../ui/icons.tsx";
import { prefersLessMotion } from "../ui/motion.ts";
import { highlight } from "./highlight.ts";
import { LABELS, type Row, readRows } from "./rows.ts";
import { Timeline } from "./Timeline.tsx";

interface Props {
  judged: JudgedJob;
  profile: Profile;
  today: Day;
  isSaved: boolean;
  onSave: () => void;
  /** Only on a phone, where the posting takes the whole screen. */
  onBack?: (() => void) | undefined;
}

const STAMPS: Record<Verdict, string> = {
  clear: "Clear",
  check: "Check first",
  conflict: "Ruled out",
};
const MARKS: Record<Row["state"], [sign: string, meaning: string]> = {
  fits: ["✓", "fits you"],
  check: ["?", "check this"],
  unclear: ["?", "unclear"],
  conflict: ["×", "rules you out"],
  info: ["", ""],
};

export function Reader({ judged, profile, today, isSaved, onSave, onBack }: Props) {
  const { job, flags, verdict } = judged;
  const [marked, setMarked] = useState<FactName | null>(null);
  const sheet = useRef<HTMLElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const lines = useMemo(() => highlight(job.text, job.facts), [job]);
  const { rows, missing } = readRows(job.facts, flags, profile, today);
  const levels = new Map(rows.map((row) => [row.fact, row.state]));
  const url = safeUrl(job.url);
  // Alone on a phone, the job title is the title of the page.
  const [Title, Part, Small] = onBack
    ? (["h1", "h2", "h3"] as const)
    : (["h2", "h3", "h4"] as const);

  // On a phone the list is gone, so move the focus to the posting that replaced it.
  useEffect(() => {
    if (onBack) heading.current?.focus();
  }, [onBack]);

  function show(fact: FactName) {
    setMarked(fact);
    const mark = sheet.current?.querySelector(`.posting [data-facts~="${fact}"]`);
    mark?.scrollIntoView({ block: "center", behavior: prefersLessMotion() ? "auto" : "smooth" });
    mark?.parentElement?.animate?.([{ translate: "10px 0" }, { translate: "0 0" }], {
      duration: 350,
      delay: 250,
      easing: "cubic-bezier(0.2, 0.9, 0.25, 1)",
    });
  }

  return (
    <article className="reader" ref={sheet} aria-labelledby="reader-title">
      {onBack && (
        <button type="button" className="button back" onClick={onBack}>
          ← All jobs
        </button>
      )}
      <header className="reader-head">
        <p className="reader-company">{job.company}</p>
        <Title className="poster reader-title" id="reader-title" ref={heading} tabIndex={-1}>
          {job.title}
        </Title>
        <p className="label reader-meta">
          <span>{placeLabel(job)}</span>
          {job.published && (
            <span>
              Posted {readableDate(job.published)}, {howLongAgo(job.published.slice(0, 10), today)}
            </span>
          )}
        </p>
        <p className={`stamp poster ${verdict}`} key={verdict}>
          {STAMPS[verdict]}
        </p>
        <div className="actions">
          {url && (
            <a className="button main" href={url} target="_blank" rel="noreferrer">
              Open the posting
            </a>
          )}
          <button type="button" className="button" aria-pressed={isSaved} onClick={onSave}>
            <Star filled={isSaved} /> {isSaved ? "Saved" : "Save"}
          </button>
        </div>
      </header>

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

      <section className="posting" aria-labelledby="posting-title">
        <Part className="poster reader-part" id="posting-title">
          The posting
        </Part>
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
    </article>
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

export function readableDate(day: string): string {
  return new Date(`${day.slice(0, 10)}T12:00:00Z`).toLocaleDateString("en-CA", {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  });
}
