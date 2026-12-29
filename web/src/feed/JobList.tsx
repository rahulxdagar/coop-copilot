import { Fragment, useRef } from "react";
import { follow, jobAddress } from "../data/address.ts";
import { type Day, howLongAgo } from "../data/days.ts";
import type { Job } from "../data/types.ts";
import { capital, describeMonths, describeStart } from "../profile/describe.ts";
import type { Verdict } from "../profile/flags.ts";
import { type Application, isUntouched, STAGE_NAMES } from "../tracker/tracker.ts";
import { Due } from "../ui/Due.tsx";
import { Star } from "../ui/icons.tsx";
import { useSlide } from "../ui/motion.ts";
import { Tile } from "../ui/Tile.tsx";
import type { JudgedJob } from "./filter.ts";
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

const GROUPS: Record<Verdict, string> = {
  clear: "Nothing against you",
  check: "Check one thing first",
  conflict: "The wording rules you out",
};

export function JobList({ jobs, today, open, tracked, onOpen, onSave }: Props) {
  const list = useRef<HTMLUListElement>(null);
  useSlide(list);
  return (
    <ul className="jobs" ref={list}>
      {jobs.map(({ job, flags, verdict }, index) => {
        const isFirst = verdict !== jobs[index - 1]?.verdict;
        const mine = tracked.get(job.id);
        const isInProgress = mine && !isUntouched(mine);
        const { start, term_length: length, deadline } = job.facts;
        return (
          <Fragment key={job.id}>
            {isFirst && (
              <li className="group" data-slide={verdict}>
                <h2 className="poster">{GROUPS[verdict]}</h2>
                <span className="label">
                  {jobs.filter((other) => other.verdict === verdict).length}
                </span>
              </li>
            )}
            <li className="job" data-slide={job.id} data-open={job.id === open}>
              <a
                href={`?job=${encodeURIComponent(jobAddress(job.id))}`}
                aria-current={job.id === open ? "true" : undefined}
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
                    <span>{placeLabel(job)}</span>
                    {start.value && <span>{capital(describeStart(start.value))}</span>}
                    {length.value && <span>{describeMonths(length.value)}</span>}
                  </span>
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
          </Fragment>
        );
      })}
    </ul>
  );
}
