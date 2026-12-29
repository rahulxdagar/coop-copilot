import { type Day, describeDay } from "../data/days.ts";
import type {
  Degree,
  Education,
  Experience,
  FactName,
  Facts,
  Graduation,
  Months,
  Profile,
  YearMonth,
} from "../data/types.ts";
import {
  addMonths,
  describeGraduation,
  describeMonth,
  describeMonths,
  describeStart,
  describeYears,
  monthCount,
  monthOf,
  startRange,
} from "./describe.ts";

/**
 * The same check as `backend/src/coop/profile.py`, which writes the emails. It runs here as well, so that the
 * jobs change the moment you change an answer. `cases.json` holds both versions to the same results.
 */
export interface Flag {
  /** "conflict": taken word for word, the posting rules you out. "check": it depends on something else. */
  level: "conflict" | "check";
  fact: FactName;
  message: string;
  quotes: string[];
}

export type Verdict = "clear" | "check" | "conflict";

export function verdict(flags: Flag[]): Verdict {
  if (flags.some((flag) => flag.level === "conflict")) return "conflict";
  return flags.length ? "check" : "clear";
}

export function findFlags(facts: Facts, me: Profile, today: Day): Flag[] {
  const flags: Flag[] = [];
  const add = (fact: FactName, message: string, level: Flag["level"] = "conflict") =>
    flags.push({ level, fact, message, quotes: facts[fact].quotes });

  const deadline = facts.deadline.value;
  if (deadline && deadline < today) add("deadline", `The deadline was ${describeDay(deadline)}`);

  const school = facts.school.value;
  if (school && !sameSchool(school, me.school)) add("school", `Only for students of ${school}`);

  const education = facts.education.value && educationProblem(facts.education.value, me);
  if (education) add("education", education);

  const experience = facts.experience.value && experienceProblem(facts.experience.value, me);
  if (experience) add("experience", experience);

  const graduation = facts.graduation.value;
  if (graduation && !accepts(graduation, me.graduation)) {
    const wanted = describeGraduation(graduation);
    add("graduation", `Wants graduation ${wanted}, yours is ${describeMonth(me.graduation)}`);
  }

  const length = facts.term_length.value;
  if (length && !overlap(length, me.wanted_months)) {
    const wanted = describeMonths(me.wanted_months);
    add("term_length", `Lasts ${describeMonths(length)}, you want ${wanted}`);
  }

  const start = facts.start.value;
  if (start) {
    const [first, last] = startRange(start);
    if (monthCount(last) < monthCount(monthOf(today))) {
      add("start", `Started already (${describeStart(start)})`);
    } else if (facts.returns_to_school.value && length) {
      const end = addMonths(first, length.minimum);
      if (monthCount(end) >= monthCount(me.graduation)) {
        add(
          "returns_to_school",
          `You must return to school after it, but it ends in ${describeMonth(end)} or later`,
        );
      }
    }
  }

  if (!me.citizen_or_permanent_resident) {
    const permission = facts.work_authorization.value;
    if (permission === "citizens or permanent residents only") {
      add("work_authorization", "Only for citizens or permanent residents");
    } else if (permission === "export control rules apply") {
      add("work_authorization", "Export rules can exclude some nationalities", "check");
    } else if (permission === "no sponsorship") {
      add(
        "work_authorization",
        "No sponsorship, so your own work permit must cover this job",
        "check",
      );
    }
  }
  return flags;
}

const RANK: Record<Degree, number> = { any: 0, bachelor: 1, master: 2, phd: 3 };
export const STUDENT: Record<Profile["degree"], string> = {
  bachelor: "bachelor's",
  master: "master's",
  phd: "PhD",
};

export function degreeNames(levels: Degree[]): string {
  return levels.map((level) => (level === "any" ? "any" : STUDENT[level])).join(" or ");
}

function educationProblem({ levels, enrolled }: Education, me: Profile): string | undefined {
  if (levels.includes("any") || levels.includes(me.degree)) return;
  const names = degreeNames(levels);
  if (enrolled) return `Asks for ${names} students, you are a ${STUDENT[me.degree]} student`;
  if (Math.min(...levels.map((level) => RANK[level])) > RANK[me.degree]) {
    return `Asks for a ${names} degree`;
  }
}

function experienceProblem({ minimum, maximum }: Experience, me: Profile): string | undefined {
  const mine = me.years_of_experience;
  if (maximum !== null && mine > maximum) {
    return `Asks for at most ${describeYears(maximum)} of experience, you have ${mine}`;
  }
  if (minimum !== null && mine < minimum) {
    return `Asks for at least ${describeYears(minimum)} of experience, you have ${mine}`;
  }
}

function accepts({ earliest, latest }: Graduation, mine: YearMonth): boolean {
  return (
    (!earliest || monthCount(earliest) <= monthCount(mine)) &&
    (!latest || monthCount(mine) <= monthCount(latest))
  );
}

function overlap(a: Months, b: Months): boolean {
  return (
    (b.maximum === null || a.minimum <= b.maximum) && (a.maximum === null || b.minimum <= a.maximum)
  );
}

/** "Waterloo University" and "University of Waterloo" are the same school. */
function sameSchool(a: string, b: string): boolean {
  const [one, two] = [schoolWords(a), schoolWords(b)];
  return one.size === two.size && one.isSubsetOf(two);
}

function schoolWords(name: string): Set<string> {
  const words = name.toLowerCase().match(/[\p{L}\p{N}_]+/gu) ?? [];
  return new Set(words).difference(new Set(["university", "of", "the"]));
}
