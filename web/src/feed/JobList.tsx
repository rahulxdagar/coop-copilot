import { Fragment, useRef } from "react";
import { jobAddress } from "../data/address.ts";
import { type Day, daysBetween, describeDue, howLongAgo } from "../data/days.ts";
import { capital, describeMonths, describeStart } from "../profile/describe.ts";
import type { Verdict } from "../profile/flags.ts";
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
  saved: Set<string>;
  onOpen: (id: string) => void;
  onSave: (id: string) => void;
}

const GROUPS: Record<Verdict, string> = {
  clear: "Nothing against you",
  check: "Check one thing first",
  conflict: "The wording rules you out",
};

/** Days until a deadline from which it gets the marker. */
const SOON = 14;

export function JobList({ jobs, today, open, saved, onOpen, onSave }: Props) {
  const list = useRef<HTMLUListElement>(null);
  useSlide(list);
  return (
    <ul className="jobs" ref={list}>
      {jobs.map(({ job, flags, verdict }, index) => {
        const isFirst = verdict !== jobs[index - 1]?.verdict;
        const isSaved = saved.has(job.id);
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
                onClick={(event) => {
                  // Leave "open in a new tab" to the browser.
                  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
                  event.preventDefault();
                  onOpen(job.id);
                }}
              >
                <Tile company={job.company} verdict={verdict} />
                <span className="job-words">
                  <span className="job-company">
                    {job.company}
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
                    <span
                      className="due label"
                      data-soon={daysBetween(today, deadline.value) <= SOON}
                    >
                      Apply by {describeDue(deadline.value, today)}
                    </span>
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
                aria-pressed={isSaved}
                aria-label={`Save ${job.title} at ${job.company}`}
                onClick={() => onSave(job.id)}
              >
                <Star filled={isSaved} />
              </button>
            </li>
          </Fragment>
        );
      })}
    </ul>
  );
}
