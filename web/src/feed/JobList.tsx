import { Fragment, useRef, useState } from "react";
import { follow, jobAddress } from "../data/address.ts";
import { type Day, howLongAgo } from "../data/days.ts";
import type { Job } from "../data/types.ts";
import { capital, describeMonths, describeStart } from "../profile/describe.ts";
import type { Fit } from "../profile/fit.ts";
import { type Application, isUntouched, STAGE_NAMES } from "../tracker/tracker.ts";
import { Due } from "../ui/Due.tsx";
import { Star } from "../ui/icons.tsx";
import { useSlide } from "../ui/motion.ts";
import { Tile } from "../ui/Tile.tsx";
import { type Group, groupOf, type JudgedJob, KIND_NAMES } from "./filter.ts";
import { placeLabel } from "./places.ts";

interface Props {
  /** In the order they are shown. */
  jobs: JudgedJob[];
  today: Day;
  open: string | null;
  /** The jobs in your tracker, by id. */
  tracked: Map<string, Application>;
  onOpen: (id: string) => void;
  onSave: (job: Job) => void;
}

const GROUPS: Record<Group, string> = {
  strong: "Strong fit",
  good: "Good fit",
  "long shot": "Long shots",
  clear: "Nothing against you",
  check: "Check one thing first",
  conflict: "The wording rules you out",
};

/** Hundreds of rows would make every answer you change feel slow. */
const AT_FIRST = 20;
const MORE = 40;
/** So that the next job is there already when you press J. */
const AHEAD = 5;

export function JobList({ jobs, today, open, tracked, onOpen, onSave }: Props) {
  const list = useRef<HTMLUListElement>(null);
  const [limits, setLimits] = useState<Partial<Record<Group, number>>>({});
  useSlide(list);
  return (
    <ul className="jobs" ref={list}>
      {[...Map.groupBy(jobs, groupOf)].map(([group, members]) => {
        const opened = members.findIndex(({ job }) => job.id === open);
        const limit = Math.max(limits[group] ?? AT_FIRST, opened + 1 + AHEAD);
        const left = members.length - limit;
        return (
          <Fragment key={group}>
            <li className="group" data-slide={group}>
              <h2 className="poster">{GROUPS[group]}</h2>
              <span className="label">{members.length}</span>
            </li>
            {members.slice(0, limit).map((judged) => (
              <Row
                key={judged.job.id}
                judged={judged}
                today={today}
                isOpen={judged.job.id === open}
                mine={tracked.get(judged.job.id)}
                onOpen={onOpen}
                onSave={onSave}
              />
            ))}
            {left > 0 && (
              <li className="more-jobs" data-slide={`${group} more`}>
                <button
                  type="button"
                  className="button"
                  onClick={() => setLimits({ ...limits, [group]: limit + MORE })}
                >
                  Show {Math.min(left, MORE)} more <span className="label">{left} left</span>
                </button>
              </li>
            )}
          </Fragment>
        );
      })}
    </ul>
  );
}

interface RowProps extends Pick<Props, "today" | "onOpen" | "onSave"> {
  judged: JudgedJob;
  isOpen: boolean;
  mine: Application | undefined;
}

function Row({ judged, today, isOpen, mine, onOpen, onSave }: RowProps) {
  const { job, flags, verdict, fit } = judged;
  const isInProgress = mine && !isUntouched(mine);
  const { start, term_length: length, deadline } = job.facts;
  return (
    <li className="job" data-slide={job.id} data-open={isOpen}>
      <a
        href={`?job=${encodeURIComponent(jobAddress(job.id))}`}
        aria-current={isOpen ? "true" : undefined}
        onClick={(event) => follow(event, () => onOpen(job.id))}
      >
        <Tile company={job.company} verdict={verdict} />
        <span className="job-words">
          <span className="job-company">
            {job.company}
            {mine && mine.stage !== "saved" && (
              <span className="job-stage label">{STAGE_NAMES[mine.stage]}</span>
            )}
            {job.published && (
              <span className="job-age label">
                Posted {howLongAgo(job.published.slice(0, 10), today)}
              </span>
            )}
          </span>
          <span className="job-title">{job.title}</span>
          <span className="job-meta label">
            {fit && <span>{KIND_NAMES[fit.kind]}</span>}
            <span>{placeLabel(job)}</span>
            {start.value && <span>{capital(describeStart(start.value))}</span>}
            {length.value && <span>{describeMonths(length.value)}</span>}
          </span>
          {fit && <Skills fit={fit} />}
          {deadline.value && deadline.value >= today && (
            <Due field="Apply by" day={deadline.value} today={today} />
          )}
          {flags[0] && (
            <span className={`job-reason ${verdict}`}>
              {flags[0].message}
              {flags.length > 1 && <b> +{flags.length - 1} more</b>}
            </span>
          )}
        </span>
      </a>
      <button
        type="button"
        className="save"
        aria-pressed={isInProgress ? undefined : Boolean(mine)}
        aria-label={
          isInProgress
            ? `Your notes on ${job.title} at ${job.company}`
            : `Save ${job.title} at ${job.company}`
        }
        onClick={() => onSave(job)}
      >
        <Star filled={Boolean(mine)} />
      </button>
    </li>
  );
}

const MOST_NAMES = 4;

/** "Python, SQL, React + 5 more of your skills". */
function Skills({ fit: { have, missing } }: { fit: Fit }) {
  const all = have.length + missing.length;
  if (!all) return null;
  const more = have.length - MOST_NAMES;
  return (
    <span className="job-skills">
      <b>
        {have.length} of {all} skills
      </b>
      {have.length > 0 && `: ${have.slice(0, MOST_NAMES).join(", ")}`}
      {more > 0 && ` and ${more} more`}
    </span>
  );
}
