import { type FormEvent, useRef, useState } from "react";
import { follow, jobAddress } from "../data/address.ts";
import { type Day, describeDay } from "../data/days.ts";
import { Due } from "../ui/Due.tsx";
import { useDrag } from "../ui/drag.ts";
import { useSlide } from "../ui/motion.ts";
import { RollingNumber } from "../ui/RollingNumber.tsx";
import { Tile } from "../ui/Tile.tsx";
import type { Tracked, TrackerActions } from "./TrackerPage.tsx";
import {
  type Application,
  inStage,
  NEXT,
  own,
  STAGE_NAMES,
  STAGES,
  STEPS,
  type Stage,
} from "./tracker.ts";

interface Props {
  all: Tracked[];
  today: Day;
  does: TrackerActions;
  onAdd: (one: Application) => void;
}

const EMPTY: Record<Stage, string> = {
  saved: "Star a job to keep it here.",
  applied: "Jobs you applied to.",
  interview: "Companies that want to talk.",
  offer: "Offers to answer.",
  closed: "They said no, or you did.",
};

export function Board({ all, today, does, onAdd }: Props) {
  const board = useRef<HTMLDivElement>(null);
  const lift = useSlide(board);
  const applications = all.map(({ one }) => one);
  const { dragged, start } = useDrag(({ name, target, x, y }) => {
    lift(name, x, y);
    const one = applications.find((other) => other.id === name);
    const [kind, value = ""] = target?.split(":") ?? [];
    if (!one) return;
    if (kind === "stage") does.move(one, value as Stage);
    if (kind === "day") does.plan(one, value);
  });

  return (
    <div className="board" ref={board} data-dragging={dragged !== null}>
      {STAGES.map((stage) => {
        const mine = inStage(applications, stage);
        return (
          <section
            key={stage}
            className={`stage ${stage}`}
            aria-labelledby={`stage-${stage}`}
            data-drop={`stage:${stage}`}
            data-empty={mine.length === 0}
          >
            <h2 className="poster" id={`stage-${stage}`}>
              {STAGE_NAMES[stage]} <RollingNumber value={mine.length} />
            </h2>
            <ul>
              {mine.map((one) => (
                <li
                  key={one.id}
                  className="card"
                  data-slide={one.id}
                  data-dragged={dragged === one.id}
                  onPointerDown={(event) => start(event, one.id)}
                >
                  <Card
                    tracked={all.find((other) => other.one.id === one.id) as Tracked}
                    today={today}
                    does={does}
                  />
                </li>
              ))}
            </ul>
            {mine.length === 0 && <p className="stage-empty">{EMPTY[stage]}</p>}
            {stage === "saved" && <AddJob today={today} onAdd={onAdd} />}
          </section>
        );
      })}
    </div>
  );
}

interface CardProps {
  tracked: Tracked;
  today: Day;
  does: TrackerActions;
}

function Card({ tracked: { one, verdict, isGone }, today, does }: CardProps) {
  const step = STEPS[one.stage];
  const next = NEXT[one.stage];
  const closed = one.moved.closed;
  return (
    <>
      <a
        href={`?view=tracker&job=${encodeURIComponent(jobAddress(one.id))}`}
        draggable={false}
        onClick={(event) => follow(event, () => does.open(one.id))}
      >
        <span className="card-top">
          <Tile company={one.company} verdict={verdict} />
          <span className="job-company">{one.company}</span>
        </span>
        <span className="card-title">{one.title}</span>
        {next && one.next_day && <Due field={next.field} day={one.next_day} today={today} />}
        {next && !one.next_day && one.stage !== "saved" && (
          <span className="due label">{next.field}: add the day</span>
        )}
        {one.stage === "closed" && closed && (
          <span className="label card-small">Closed {describeDay(closed, today)}</span>
        )}
        {one.resume && <span className="label card-small">Resume: {one.resume}</span>}
        {isGone && <span className="label card-small">The company took the posting down</span>}
        {one.notes && <span className="card-notes">{one.notes}</span>}
        {one.stage === "offer" && <span className="stamp poster clear">Offer</span>}
      </a>
      {step && (
        <button
          type="button"
          className="card-step"
          aria-label={`${step.label}: ${one.company}`}
          onClick={() => does.move(one, step.to)}
        >
          {step.label} <span aria-hidden="true">→</span>
        </button>
      )}
    </>
  );
}

/** For a job from another website, a career fair or a friend. */
function AddJob({ today, onAdd }: { today: Day; onAdd: (one: Application) => void }) {
  const [isOpen, setIsOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);

  function close() {
    setIsOpen(false);
    requestAnimationFrame(() => button.current?.focus());
  }

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    onAdd(
      own({ company: text("company"), title: text("title"), place: "", url: text("url") }, today),
    );
    close();
  }

  if (!isOpen) {
    return (
      <button ref={button} type="button" className="add-job" onClick={() => setIsOpen(true)}>
        + Add a job from elsewhere
      </button>
    );
  }
  return (
    <form
      className="add-form"
      onSubmit={add}
      onKeyDown={(event) => event.key === "Escape" && close()}
    >
      <label>
        <span className="label">Company</span>
        {/* biome-ignore lint/a11y/noAutofocus: you just pressed the button that opens this form */}
        <input name="company" required pattern=".*\S.*" autoFocus autoComplete="off" />
      </label>
      <label>
        <span className="label">Job title</span>
        <input name="title" required pattern=".*\S.*" autoComplete="off" />
      </label>
      <label>
        <span className="label">Link, if there is one</span>
        <input
          name="url"
          type="url"
          pattern="https://.+"
          title="A link that starts with https://"
          placeholder="https://"
          autoComplete="off"
        />
      </label>
      <div className="actions">
        <button type="submit" className="button main">
          Add
        </button>
        <button type="button" className="button" onClick={close}>
          Cancel
        </button>
      </div>
    </form>
  );
}
