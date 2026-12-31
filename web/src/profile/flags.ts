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
  const add = (level: Flag["level"], fact: FactName, message: string) =>
    flags.push({ level, fact, message, quotes: facts[fact]?.quotes ?? [] });
  const conflict = (fact: FactName, message: string) => add("conflict", fact, message);
  const check = (fact: FactName, message: string) => add("check", fact, message);
  const isUnclear = (fact: FactName) => facts[fact]?.status === "unclear";

  if (facts.unread?.value) check("unread", "Only the title was read, so open the posting");

  const deadline = facts.deadline.value;
  if (deadline && deadline < today) {
    conflict("deadline", `The deadline was ${describeDay(deadline)}`);
  } else if (isUnclear("deadline")) {
    check("deadline", "The deadline is not clear");
  }

  const school = facts.school.value;
  if (school && !sameSchool(school, me.school)) {
    conflict("school", `Only for students of ${school}`);
  }

  const education = facts.education.value && educationProblem(facts.education.value, me);
  if (education) conflict("education", education);
  else if (isUnclear("education")) {
    check("education", "Says something about degrees that this app cannot judge");
  }

  const experience = facts.experience.value && experienceProblem(facts.experience.value, me);
  if (experience) conflict("experience", experience);
  else if (facts.experience.value && isAbove(facts.experience.value, me)) {
    // "1 to 2 years" says what is enough, and seldom shuts the door for more.
    const { minimum, maximum } = facts.experience.value;
    const asked = `${minimum} to ${describeYears(maximum ?? 0)}`;
    check("experience", `Asks for ${asked} of experience, you have ${me.years_of_experience}`);
  } else if (isUnclear("experience")) {
    check("experience", "Asks for experience that this app cannot compare with yours");
  }

  const graduation = facts.graduation.value;
  if (graduation && !accepts(graduation, me.graduation)) {
    const wanted = describeGraduation(graduation);
    const mine = describeMonth(me.graduation);
    conflict("graduation", `Wants graduation ${wanted}, yours is ${mine}`);
  } else if (isUnclear("graduation")) {
    check("graduation", "Only for students in a certain year, so compare it with yours");
  }

  const length = facts.term_length.value;
  if (length && !overlap(length, me.wanted_months)) {
    const message = `Lasts ${describeMonths(length)}, you want ${describeMonths(me.wanted_months)}`;
    if (length.maximum === me.wanted_months.minimum - 1) {
      // Many summer internships last 12 weeks, and some schools count that as a term of 4 months.
      check("term_length", `${message}. Ask if your school accepts it`);
    } else conflict("term_length", message);
  } else if (isUnclear("term_length")) {
    check("term_length", "The length is not clear");
  }

  const thisMonth = monthOf(today);
  const ready = laterThan(me.available_from, thisMonth);
  const start = facts.start.value;
  if (start) {
    const [first, last] = startRange(start);
    if (monthCount(last) < monthCount(thisMonth)) {
      conflict("start", `Started already (${describeStart(start)})`);
    } else {
      if (ready && monthCount(last) < monthCount(ready)) {
        const month = describeMonth(ready);
        conflict("start", `Starts in ${describeStart(start)}, you can start in ${month}`);
      } else if (ready && monthCount(first) < monthCount(ready) && start.season === "spring") {
        check("start", `Spring can mean January, and you can start in ${describeMonth(ready)}`);
      }
      const end = length && addMonths(first, length.minimum);
      if (facts.returns_to_school.value && end && monthCount(end) >= monthCount(me.graduation)) {
        const month = describeMonth(end);
        conflict(
          "returns_to_school",
          `You must return to school after it, but it ends in ${month} or later`,
        );
      }
    }
  } else if (isUnclear("start")) {
    check("start", "The start is not clear");
  } else if (ready && facts.starts_now?.value) {
    conflict("starts_now", `Starts right away, you can start in ${describeMonth(ready)}`);
  } else if (ready && isUnclear("starts_now")) {
    check("starts_now", `They want somebody soon, you can start in ${describeMonth(ready)}`);
  }

  if (!me.speaks_french) {
    if (facts.french?.value) conflict("french", "Asks for French");
    else if (isUnclear("french")) check("french", "You may need French");
  }
  if (facts.other_language?.value) {
    check("other_language", `Asks for ${facts.other_language.value}`);
  }
  if (facts.coop_program?.value && !isInCoop(me)) {
    conflict("coop_program", "Only for students in a co-op program");
  }
  if (facts.publications?.value) {
    check("publications", "Asks for research papers that you have published");
  }
  if (facts.waiting_list?.value) {
    check("waiting_list", "There is no job yet, only a list for later");
  }

  if (!me.citizen_or_permanent_resident) {
    const fact = "work_authorization";
    const permission = facts[fact].value;
    if (permission === "citizens or permanent residents only") {
      conflict(fact, "Only for citizens or permanent residents");
    } else if (permission === "paid by a program for citizens and permanent residents") {
      conflict(fact, "Paid by a program for citizens and permanent residents");
    } else if (permission === "export control rules apply") {
      check(fact, "Export rules can exclude some nationalities");
    } else if (permission === "no sponsorship") {
      check(fact, "No sponsorship, so your own work permit must cover this job");
    } else if (isUnclear(fact)) {
      check(fact, "Says something about citizenship that this app cannot judge");
    }
    if (facts.clearance?.value) {
      check("clearance", "Needs a security clearance, so ask if your status allows it");
    }
  }
  return flags;
}

/** The month, if you have to wait for it. Undefined means that you can start right away. */
export function laterThan(
  ready: YearMonth | null | undefined,
  thisMonth: YearMonth,
): YearMonth | undefined {
  return ready && monthCount(ready) > monthCount(thisMonth) ? ready : undefined;
}

/** Profiles without an answer count as yes, as in the Python version. */
export function isInCoop(me: Profile): boolean {
  return me.in_coop_program ?? true;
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

function isAbove({ maximum }: Experience, me: Profile): boolean {
  return maximum !== null && me.years_of_experience > maximum;
}

function experienceProblem({ minimum, maximum }: Experience, me: Profile): string | undefined {
  const mine = me.years_of_experience;
  if (minimum === null && maximum !== null && mine > maximum) {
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
