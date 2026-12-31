import { useMemo, useRef, useState } from "react";
import type { Job, JobKind, Profile, Skill } from "../data/types.ts";

interface Props {
  jobs: Job[];
  profile: Profile;
  onChange: (profile: Profile) => void;
}

const KINDS: [kind: Skill["kind"], title: string][] = [
  ["any", "For every kind of job"],
  ["software", "Software"],
  ["data", "Data"],
  ["ai", "AI"],
  ["other", "The core of other jobs"],
];
const RESUMES: [kind: JobKind, label: string][] = [
  ["software", "Software jobs"],
  ["data", "Data jobs"],
  ["ai", "AI jobs"],
];
/** The server takes no longer names. */
const LONGEST_NAME = 60;
const MOST_WANTED = 8;

interface Asked {
  name: string;
  kind: Skill["kind"];
  jobs: number;
}

/** Your skills and the names of your resumes. Every press counts right away, also behind the dialog. */
export function SkillsDialog({ jobs, profile, onChange }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  const mine = profile.skills ?? [];
  return (
    <>
      <button
        type="button"
        className="blank"
        aria-haspopup="dialog"
        onClick={() => {
          setIsOpen(true);
          dialog.current?.showModal();
        }}
      >
        {mine.length === 1 ? "1 skill" : `${mine.length} skills`}
      </button>
      <dialog
        ref={dialog}
        className="keys skills-dialog"
        aria-labelledby="skills-title"
        onClose={() => setIsOpen(false)}
      >
        {isOpen && <Editor jobs={jobs} profile={profile} onChange={onChange} />}
        <form method="dialog">
          <button type="submit" className="button main">
            Done
          </button>
        </form>
      </dialog>
    </>
  );
}

function Editor({ jobs, profile, onChange }: Props) {
  const asked = useMemo(() => countSkills(jobs), [jobs]);
  const mine = profile.skills ?? [];
  const known = new Set(asked.map(({ name }) => name));
  // Kept as it was, so that a chip does not jump away under your finger.
  const [wanted] = useState(() =>
    asked
      .filter(({ name, kind }) => kind !== "other" && !mine.includes(name))
      .slice(0, MOST_WANTED),
  );
  const unasked = mine.filter((name) => !known.has(name));

  const chips = (list: Asked[]) => (
    <ul className="skills">
      {list.map(({ name, jobs: count }) => (
        <li key={name}>
          <button
            type="button"
            className="skill"
            aria-pressed={mine.includes(name)}
            onClick={() => onChange(withSkill(profile, name))}
          >
            {name} {count > 0 && <span className="label">{count}</span>}
          </button>
        </li>
      ))}
    </ul>
  );

  return (
    <>
      <h2 className="poster" id="skills-title">
        What you can do
      </h2>
      <p>
        Jobs that name these skills come first. The numbers say how many open jobs name each one.
      </p>
      {wanted.length > 0 && (
        <section className="wanted">
          <h3>Asked for most, and not on your list</h3>
          {chips(wanted)}
        </section>
      )}
      {KINDS.map(([kind, title]) => {
        const list = asked.filter((skill) => skill.kind === kind);
        return (
          list.length > 0 && (
            <section key={kind}>
              <h3>{title}</h3>
              {chips(list)}
            </section>
          )
        );
      })}
      {unasked.length > 0 && (
        <section>
          <h3>On your list, but in no open job</h3>
          {chips(unasked.map((name) => ({ name, kind: "any", jobs: 0 })))}
        </section>
      )}
      <section>
        <h3>Your resumes</h3>
        <p>Name the one you send for each kind of job, and every job tells you which to take.</p>
        <div className="resumes">
          {RESUMES.map(([kind, label]) => (
            <label key={kind}>
              <span className="label">{label}</span>
              <input
                value={profile.resumes?.[kind] ?? ""}
                maxLength={LONGEST_NAME}
                placeholder="Name of the resume"
                onChange={(event) => onChange(withResume(profile, kind, event.target.value))}
              />
            </label>
          ))}
        </div>
      </section>
    </>
  );
}

function countSkills(jobs: Job[]): Asked[] {
  const counts = new Map<string, Asked>();
  for (const { name, kind } of jobs.flatMap((job) => job.skills ?? [])) {
    const asked = counts.get(name);
    if (asked) asked.jobs++;
    else counts.set(name, { name, kind, jobs: 1 });
  }
  return [...counts.values()].sort((a, b) => b.jobs - a.jobs || a.name.localeCompare(b.name));
}

/** The profile with one skill more, or one less if it was there. */
export function withSkill(profile: Profile, name: string): Profile {
  const mine = profile.skills ?? [];
  const skills = mine.includes(name) ? mine.filter((other) => other !== name) : [...mine, name];
  return { ...profile, skills };
}

function withResume(profile: Profile, kind: JobKind, name: string): Profile {
  const { [kind]: _, ...others } = profile.resumes ?? {};
  // An empty name is no resume.
  return { ...profile, resumes: name.trim() ? { ...others, [kind]: name } : others };
}
