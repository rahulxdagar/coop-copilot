import type { CSSProperties, ReactNode } from "react";
import type { Job, Profile, YearMonth } from "../data/types.ts";
import { addMonths, describeYears, fromMonthCount, monthCount, shortMonth } from "./describe.ts";
import { isInCoop, laterThan } from "./flags.ts";
import { SkillsDialog } from "./SkillsDialog.tsx";

interface Props {
  profile: Profile;
  onChange: (profile: Profile) => void;
  /** The month the jobs were collected. Nobody here graduates before it. */
  today: YearMonth;
  /** Their skills are the ones to pick from. */
  jobs: Job[];
}

const MONTHS_AHEAD = 72;
const MOST_YEARS = 20;
const WAIT_MONTHS = 24;
const LENGTHS = Array.from({ length: 16 }, (_, index) => index + 1);

/** The profile as one sentence with blanks. Every change is applied right away. */
export function ProfileSentence({ profile, onChange, today, jobs }: Props) {
  const set = (change: Partial<Profile>) => onChange({ ...profile, ...change });

  const graduation = monthCount(profile.graduation);
  const soonest = Math.min(monthCount(today), graduation);
  const latest = Math.max(monthCount(today) + MONTHS_AHEAD, graduation);
  const { minimum, maximum } = profile.wanted_months;
  const years = profile.years_of_experience;
  const thisMonth = monthCount(today);
  const ready = laterThan(profile.available_from, today);
  const lastStart = Math.max(thisMonth + WAIT_MONTHS, ready ? monthCount(ready) : 0);

  return (
    <div className="sentence">
      I’m a{" "}
      <Choose
        label="Your degree"
        value={profile.degree}
        options={[
          ["bachelor", "bachelor’s"],
          ["master", "master’s"],
          ["phd", "PhD"],
        ]}
        onChange={(degree) => set({ degree: degree as Profile["degree"] })}
      />{" "}
      student at{" "}
      <input
        className="blank school"
        aria-label="Your school"
        placeholder="your school"
        value={profile.school}
        style={{ "--letters": Math.max(profile.school.length, 11) } as CSSProperties}
        onChange={(event) => set({ school: event.target.value })}
      />
      , graduating in{" "}
      <Stepper
        name="graduation"
        onLess={
          graduation > soonest && (() => set({ graduation: addMonths(profile.graduation, -1) }))
        }
        onMore={
          graduation < latest && (() => set({ graduation: addMonths(profile.graduation, 1) }))
        }
      >
        <Choose
          label="Your graduation month"
          value={String(graduation)}
          options={Array.from({ length: latest - soonest + 1 }, (_, index) => [
            String(soonest + index),
            shortMonth(fromMonthCount(soonest + index)),
          ])}
          onChange={(count) => set({ graduation: fromMonthCount(Number(count)) })}
        />
      </Stepper>
      . I have{" "}
      <Stepper
        name="experience"
        onLess={years > 0 && (() => set({ years_of_experience: years - 1 }))}
        onMore={years < MOST_YEARS && (() => set({ years_of_experience: years + 1 }))}
      >
        <Choose
          label="Your years of work experience"
          value={String(years)}
          options={Array.from({ length: MOST_YEARS + 1 }, (_, count) => [
            String(count),
            describeYears(count),
          ])}
          onChange={(count) => set({ years_of_experience: Number(count) })}
        />
      </Stepper>{" "}
      of experience and want{" "}
      <Choose
        label="Shortest job, in months"
        value={String(minimum)}
        options={LENGTHS.map((count) => [String(count), String(count)])}
        onChange={(count) =>
          set({ wanted_months: { minimum: +count, maximum: Math.max(+count, maximum) } })
        }
      />{" "}
      to{" "}
      <Choose
        label="Longest job, in months"
        value={String(maximum)}
        options={LENGTHS.map((count) => [String(count), `${count} months`])}
        onChange={(count) =>
          set({ wanted_months: { minimum: Math.min(+count, minimum), maximum: +count } })
        }
      />
      . I can start{" "}
      <Choose
        label="When you can start"
        value={ready ? String(monthCount(ready)) : "now"}
        options={[
          ["now", "right away"],
          ...Array.from({ length: lastStart - thisMonth }, (_, index): [string, string] => {
            const count = thisMonth + 1 + index;
            return [String(count), `in ${shortMonth(fromMonthCount(count))}`];
          }),
        ]}
        onChange={(count) =>
          set({ available_from: count === "now" ? null : fromMonthCount(Number(count)) })
        }
      />
      . I{" "}
      <Choose
        label="In a co-op program"
        value={isInCoop(profile) ? "yes" : "no"}
        options={[
          ["yes", "am"],
          ["no", "am not"],
        ]}
        onChange={(answer) => set({ in_coop_program: answer === "yes" })}
      />{" "}
      in a co-op program and{" "}
      <Choose
        label="Working in French"
        value={profile.speaks_french ? "yes" : "no"}
        options={[
          ["no", "can’t"],
          ["yes", "can"],
        ]}
        onChange={(answer) => set({ speaks_french: answer === "yes" })}
      />{" "}
      work in French. I{" "}
      <Choose
        label="Canadian citizen or permanent resident"
        value={profile.citizen_or_permanent_resident ? "yes" : "no"}
        options={[
          ["no", "am not"],
          ["yes", "am"],
        ]}
        onChange={(answer) => set({ citizen_or_permanent_resident: answer === "yes" })}
      />{" "}
      a Canadian citizen or permanent resident, and I have{" "}
      <SkillsDialog jobs={jobs} profile={profile} onChange={onChange} />.
    </div>
  );
}

interface ChooseProps {
  label: string;
  value: string;
  options: [value: string, text: string][];
  onChange: (value: string) => void;
}

/** A normal select, so that phones show their own picker and the keyboard works. */
function Choose({ label, value, options, onChange }: ChooseProps) {
  const text = options.find(([option]) => option === value)?.[1] ?? "";
  return (
    <span className="blank choose">
      {/* The select covers this text. The text gives the blank its width. */}
      <span aria-hidden="true">{text}</span>
      <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map(([option, name]) => (
          <option key={option} value={option}>
            {name}
          </option>
        ))}
      </select>
    </span>
  );
}

interface StepperProps {
  name: string;
  onLess: (() => void) | false;
  onMore: (() => void) | false;
  children: ReactNode;
}

function Stepper({ name, onLess, onMore, children }: StepperProps) {
  return (
    <span className="stepper">
      <button
        type="button"
        aria-label={`${name}: less`}
        aria-disabled={!onLess}
        onClick={onLess || undefined}
      >
        −
      </button>
      {children}
      <button
        type="button"
        aria-label={`${name}: more`}
        aria-disabled={!onMore}
        onClick={onMore || undefined}
      >
        +
      </button>
    </span>
  );
}
