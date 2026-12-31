import { useEffect, useRef } from "react";
import { type Day, describeDay, howLongAgo } from "../data/days.ts";
import { safeUrl } from "../data/load.ts";
import type { Profile } from "../data/types.ts";
import type { JudgedJob } from "../feed/filter.ts";
import { placeLabel } from "../feed/places.ts";
import type { Verdict } from "../profile/flags.ts";
import { type Application, isUntouched, STAGE_NAMES } from "../tracker/tracker.ts";
import { Star } from "../ui/icons.tsx";
import { FitPart } from "./FitPart.tsx";
import { Requirements } from "./Requirements.tsx";

interface Props {
  judged: JudgedJob;
  profile: Profile;
  today: Day;
  /** What your tracker says about this job. */
  application: Application | undefined;
  onSave: () => void;
  onApplied: () => void;
  onSkill: (name: string) => void;
  /** Only on a phone, where the posting takes the whole screen. */
  onBack?: (() => void) | undefined;
}

const STAMPS: Record<Verdict, string> = {
  clear: "Clear",
  check: "Check first",
  conflict: "Ruled out",
};

export function Reader(props: Props) {
  const { judged, profile, today, application, onSave, onApplied, onBack } = props;
  const { job, flags, verdict, fit } = judged;
  const heading = useRef<HTMLHeadingElement>(null);
  const url = safeUrl(job.url);
  const posted = job.published?.slice(0, 10);
  // Alone on a phone, the job title is the title of the page.
  const Title = onBack ? "h1" : "h2";

  // On a phone the list is gone, so move the focus to the posting that replaced it.
  useEffect(() => {
    if (onBack) heading.current?.focus();
  }, [onBack]);

  return (
    <article className="reader" aria-labelledby="reader-title">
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
          {posted && (
            <span>
              Posted {describeDay(posted, today)}, {howLongAgo(posted, today)}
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
          {!application || isUntouched(application) ? (
            <button
              type="button"
              className="button"
              aria-pressed={Boolean(application)}
              onClick={onSave}
            >
              <Star filled={Boolean(application)} /> {application ? "Saved" : "Save"}
            </button>
          ) : (
            <button type="button" className="button" onClick={onSave}>
              <Star filled /> {STAGE_NAMES[application.stage]}, see your notes
            </button>
          )}
          {(!application || application.stage === "saved") && (
            <button type="button" className="button" onClick={onApplied}>
              I applied
            </button>
          )}
        </div>
      </header>
      {fit && (
        <FitPart
          fit={fit}
          skills={job.skills ?? []}
          isUnread={Boolean(job.facts.unread?.value)}
          isRuledOut={verdict === "conflict"}
          profile={profile}
          onSkill={props.onSkill}
          heading={onBack ? "h2" : "h3"}
        />
      )}
      <Requirements
        job={job}
        flags={flags}
        profile={profile}
        today={today}
        headings={onBack ? ["h2", "h3"] : ["h3", "h4"]}
      />
    </article>
  );
}
