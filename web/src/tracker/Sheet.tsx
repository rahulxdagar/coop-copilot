import { type ReactNode, useLayoutEffect, useRef } from "react";
import { addDays, type Day, describeDay, isDay } from "../data/days.ts";
import { safeUrl } from "../data/load.ts";
import type { Profile } from "../data/types.ts";
import { Requirements } from "../reader/Requirements.tsx";
import type { Tracked } from "./TrackerPage.tsx";
import { type Application, NEXT, STAGE_NAMES, STAGES, type Stage } from "./tracker.ts";

interface Props {
  tracked: Tracked;
  /** All of them, to suggest the resume versions you used before. */
  applications: Application[];
  profile: Profile;
  today: Day;
  onChange: (changed: Application) => void;
  onMove: (stage: Stage) => void;
  onRemove: () => void;
  onClose: () => void;
  /** Messages have to be inside, because everything outside is out of reach. */
  children: ReactNode;
}

const LATER: [label: string, days: number][] = [
  ["Tomorrow", 1],
  ["In a week", 7],
  ["In 2 weeks", 14],
];

/** One job of your tracker: where it stands, what you know, and the posting as it was. */
export function Sheet(props: Props) {
  const { tracked, applications, profile, today, onChange, onMove, onRemove, onClose } = props;
  const { one, flags, isGone } = tracked;
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const url = safeUrl(one.url);
  const next = NEXT[one.stage];
  const deadline = one.posting?.facts.deadline.value;
  const resumes = [
    ...new Set(applications.filter((other) => other.id !== one.id).map(({ resume }) => resume)),
  ].filter(Boolean);

  useLayoutEffect(() => {
    const element = dialog.current;
    element?.showModal();
    heading.current?.focus();
    // Closing it, and not only removing it, gives the focus back to the card.
    return () => element?.close();
  }, []);

  const change = (part: Partial<Application>) => onChange({ ...one, ...part });

  return (
    // biome-ignore lint/a11y/useKeyWithClickEvents: the Escape key already closes a dialog
    <dialog
      ref={dialog}
      className="sheet"
      aria-labelledby="sheet-title"
      onClose={() => dialog.current && !dialog.current.open && onClose()}
      onClick={(event) => event.target === dialog.current && dialog.current.close()}
    >
      <div className="sheet-paper">
        <header className="reader-head">
          <button
            type="button"
            className="button sheet-close"
            onClick={() => dialog.current?.close()}
          >
            Close
          </button>
          <p className="reader-company">{one.company}</p>
          <h2 className="poster reader-title" id="sheet-title" ref={heading} tabIndex={-1}>
            {one.title}
          </h2>
          <p className="label reader-meta">
            {one.place && <span>{one.place}</span>}
            {!one.posting && <span>Added by you</span>}
            {isGone && <span>The company took the posting down. This is your copy.</span>}
          </p>
          <Stages one={one} today={today} onMove={onMove} />
        </header>

        <section className="fields" aria-label="Your notes">
          {next && (
            <div className="field">
              <label className="label" htmlFor="next-day">
                {next.field}
              </label>
              <div className="field-line">
                <input
                  id="next-day"
                  type="date"
                  value={one.next_day ?? ""}
                  onChange={({ target: { value } }) => {
                    // While you type a year, the browser reports years such as 0002.
                    if (value === "" || (isDay(value) && value > "2000"))
                      change({ next_day: value || null });
                  }}
                />
                {LATER.map(([label, days]) => {
                  const day = addDays(today, days);
                  return (
                    <button
                      key={label}
                      type="button"
                      className="chip"
                      aria-pressed={one.next_day === day}
                      onClick={() => change({ next_day: day })}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
              {one.stage === "saved" && deadline && deadline !== one.next_day && (
                <p className="field-note">
                  The company’s deadline is {describeDay(deadline, today)}.{" "}
                  <button
                    type="button"
                    className="link-button"
                    onClick={() => change({ next_day: deadline })}
                  >
                    Use it
                  </button>
                </p>
              )}
            </div>
          )}
          <div className="field">
            <label className="label" htmlFor="resume">
              Resume version
            </label>
            <input
              id="resume"
              list="resumes"
              autoComplete="off"
              placeholder="Backend v2"
              value={one.resume}
              onChange={(event) => change({ resume: event.target.value })}
            />
            <datalist id="resumes">
              {resumes.map((resume) => (
                <option key={resume} value={resume} />
              ))}
            </datalist>
          </div>
          <div className="field">
            <label className="label" htmlFor="notes">
              Notes
            </label>
            <textarea
              id="notes"
              rows={4}
              placeholder="Who you talked to, what they asked, what to say next time"
              value={one.notes}
              onChange={(event) => change({ notes: event.target.value })}
            />
          </div>
          <div className="actions">
            {url && !isGone && (
              <a className="button main" href={url} target="_blank" rel="noreferrer">
                Open the posting
              </a>
            )}
            <button type="button" className="button" onClick={onRemove}>
              Remove from tracker
            </button>
          </div>
        </section>

        {one.posting && (
          <Requirements
            job={one.posting}
            flags={flags}
            profile={profile}
            today={today}
            headings={["h3", "h4"]}
          />
        )}
      </div>
      {props.children}
    </dialog>
  );
}

interface StagesProps {
  one: Application;
  today: Day;
  onMove: (stage: Stage) => void;
}

/** The way of this application. Each stage it went through shows its day. */
function Stages({ one, today, onMove }: StagesProps) {
  return (
    <fieldset className="stages">
      <legend className="hidden-text">Where it stands</legend>
      {STAGES.map((stage) => {
        const day = one.moved[stage];
        return (
          <label key={stage} data-passed={day !== undefined}>
            <input
              type="radio"
              name="stage"
              value={stage}
              checked={stage === one.stage}
              onChange={() => onMove(stage)}
            />
            <span className="stage-name">{STAGE_NAMES[stage]}</span>
            <span className="label">
              {day && describeDay(day, day).replace(/^(...)\w*/, "$1")}
              {day === today && <span className="hidden-text"> (today)</span>}
            </span>
          </label>
        );
      })}
    </fieldset>
  );
}
