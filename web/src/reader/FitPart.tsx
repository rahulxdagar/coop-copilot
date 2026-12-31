import type { JobKind, Profile, Skill } from "../data/types.ts";
import { KIND_NAMES } from "../feed/filter.ts";
import { type Fit, type FitLevel, mixOf, resumeFor } from "../profile/fit.ts";

interface Props {
  fit: Fit;
  skills: Skill[];
  /** Only the title is known, so there are few skills to compare. */
  isUnread: boolean;
  /** Then it says nothing about sending a resume. */
  isRuledOut: boolean;
  profile: Profile;
  /** Puts a skill on your list, or takes it off. */
  onSkill: (name: string) => void;
  heading: "h2" | "h3";
}

const NAMES: Record<FitLevel, string> = {
  strong: "Strong fit",
  good: "Good fit",
  "long shot": "Long shot",
};

/** Why the job is where it is in the list, and what to send. */
export function FitPart(props: Props) {
  const { fit, skills, isUnread, isRuledOut, profile, onSkill, heading: Part } = props;
  const { level, have } = fit;
  const resume = isRuledOut ? undefined : resumeFor(fit, profile);
  const all = skills.length;
  return (
    <section aria-labelledby="fit-title">
      <Part className="poster reader-part" id="fit-title">
        {isRuledOut ? "Your skills" : NAMES[level]}
      </Part>
      <p className="fit-words">
        {all === 0
          ? "It names no skill that this app knows."
          : `You have ${have.length} of the ${all} skills it names.`}{" "}
        {isUnread && "Only the title is known, so this is a guess. "}
        {resume && (
          <>
            Send your <b className="resume">{resume}</b> resume.
          </>
        )}
      </p>
      <Mix skills={skills} />
      {all > 0 && (
        <>
          <ul className="skills" aria-label="Skills it names">
            {skills
              .toSorted((a, b) => Number(have.includes(b.name)) - Number(have.includes(a.name)))
              .map(({ name, kind, words, in_title }) => (
                <li key={name}>
                  <button
                    type="button"
                    className="skill"
                    aria-pressed={have.includes(name)}
                    data-core={kind === "other"}
                    title={`In the ${in_title ? "title" : "posting"}: “${words}”`}
                    onClick={() => onSkill(name)}
                  >
                    {name}
                  </button>
                </li>
              ))}
          </ul>
          <p className="fit-note">Press a skill to put it on your list, or to take it off.</p>
        </>
      )}
    </section>
  );
}

/** Shows at a glance whether a "data" job is really half software. */
function Mix({ skills }: { skills: Skill[] }) {
  const mix = mixOf(skills);
  const total = mix.software + mix.data + mix.ai;
  const parts = (Object.keys(KIND_NAMES) as JobKind[]).filter((kind) => mix[kind] > 0);
  if (parts.length < 2) return null;
  const percent = (kind: JobKind) => Math.round((100 * mix[kind]) / total);
  return (
    <ul className="mix" aria-label="What the job is about">
      {parts.map((kind) => (
        <li key={kind} className={kind} style={{ flexGrow: mix[kind] }}>
          <span className="label">
            {KIND_NAMES[kind]} {percent(kind)}%
          </span>
        </li>
      ))}
    </ul>
  );
}
