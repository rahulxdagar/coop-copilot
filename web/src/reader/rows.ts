import { type Day, describeDue } from "../data/days.ts";
import type { Education, Experience, FactName, Facts, Profile } from "../data/types.ts";
import {
  capital,
  describeGraduation,
  describeMonths,
  describeStart,
  describeYears,
} from "../profile/describe.ts";
import { type Flag, isInCoop, STUDENT } from "../profile/flags.ts";

export interface Row {
  fact: FactName;
  label: string;
  /** What the posting asks, in a few words. */
  asks: string;
  state: "fits" | "check" | "conflict" | "info";
  message?: string;
  quotes: string[];
}

export const LABELS: Record<FactName, string> = {
  unread: "What is known",
  deadline: "Deadline",
  start: "Start",
  term_length: "Length",
  education: "Degree",
  graduation: "Graduation",
  experience: "Experience",
  returns_to_school: "Back to school after",
  school: "School",
  work_authorization: "Permission to work",
  starts_now: "How soon",
  coop_program: "Co-op program",
  french: "French",
  other_language: "Language",
  clearance: "Security check",
  publications: "Research papers",
  waiting_list: "Is there a job?",
};

const ORDER = Object.keys(LABELS) as FactName[];
/** Few postings mention these, so it is not worth saying that one does not. */
const RARE: FactName[] = [
  "starts_now",
  "coop_program",
  "french",
  "other_language",
  "clearance",
  "publications",
  "waiting_list",
  "unread",
];
const WEIGHT: Record<Row["state"], number> = {
  conflict: 0,
  check: 1,
  fits: 2,
  info: 2,
};

/** What the posting asks, with the problems first, and what it does not mention. */
export function readRows(facts: Facts, flags: Flag[], me: Profile, today: Day) {
  const rows: Row[] = [];
  const missing: FactName[] = [];
  for (const fact of ORDER) {
    const { status, quotes } = facts[fact] ?? { status: "unknown", quotes: [] };
    const flag = flags.find((other) => other.fact === fact);
    if (status === "unknown") {
      if (!RARE.includes(fact)) missing.push(fact);
    } else if (status === "unclear") {
      const asks = RARE.includes(fact) ? "Maybe" : "Unclear";
      const row = { fact, label: LABELS[fact], asks, quotes };
      // Without a flag, it does not matter for you. French does not, if you speak it.
      rows.push(
        flag ? { ...row, state: flag.level, message: flag.message } : { ...row, state: "info" },
      );
    } else {
      const row = { fact, label: LABELS[fact], asks: asks(facts, fact, today), quotes };
      if (flag) rows.push({ ...row, state: flag.level, message: flag.message });
      else if (!quotes.length) {
        rows.push({
          ...row,
          state: "fits",
          message: facts.unread?.value
            ? "From the list that has this job."
            : "From the job board. The text doesn’t say it.",
        });
      } else rows.push({ ...row, state: isCompared(fact, facts, me) ? "fits" : "info" });
    }
  }
  return { rows: rows.toSorted((a, b) => WEIGHT[a.state] - WEIGHT[b.state]), missing };
}

/** A tick needs something in the profile to compare with. Without that, the row is only information. */
function isCompared(fact: FactName, facts: Facts, me: Profile): boolean {
  if (fact === "start") return Boolean(me.available_from);
  if (fact === "clearance") return false;
  if (fact === "coop_program") return isInCoop(me);
  if (fact === "returns_to_school") return Boolean(facts.start.value && facts.term_length.value);
  if (fact === "work_authorization") {
    return (
      me.citizen_or_permanent_resident ||
      facts.work_authorization.value === "sponsorship is possible"
    );
  }
  return true;
}

function asks(facts: Facts, fact: FactName, today: Day): string {
  const { start, term_length, education, graduation, experience, school, work_authorization } =
    facts;
  const deadline = facts.deadline.value;
  switch (fact) {
    case "deadline":
      return deadline ? describeDue(deadline, today) : "";
    case "start":
      return start.value ? capital(describeStart(start.value)) : "";
    case "term_length":
      return term_length.value ? describeMonths(term_length.value) : "";
    case "education":
      return education.value ? describeEducation(education.value) : "";
    case "graduation":
      return graduation.value ? capital(describeGraduation(graduation.value)) : "";
    case "experience":
      return experience.value ? describeExperience(experience.value) : "";
    case "returns_to_school":
      return "Yes, you must return";
    case "school":
      return `Only ${school.value}`;
    case "work_authorization":
      return capital(work_authorization.value ?? "");
    case "starts_now":
      return "Right away";
    case "coop_program":
      return "You must be in one";
    case "french":
      return "You need it";
    case "other_language":
      return facts.other_language?.value ?? "";
    case "clearance":
      return "You need a clearance";
    case "publications":
      return "You need published ones";
    case "waiting_list":
      return "Not yet";
    case "unread":
      return "Only the title";
  }
}

function describeEducation({ levels, enrolled }: Education): string {
  if (levels.includes("any")) return enrolled ? "Students of any level" : "A degree of any level";
  const names = levels.map((level) => (level === "any" ? level : STUDENT[level]));
  const list = new Intl.ListFormat("en-CA", { type: "disjunction" }).format(names);
  return capital(enrolled ? `${list} students` : `${list} degree`);
}

function describeExperience({ minimum, maximum }: Experience): string {
  if (minimum !== null && maximum !== null) return `${minimum} to ${describeYears(maximum)}`;
  if (maximum !== null) return `${describeYears(maximum)} at most`;
  return minimum !== null ? `At least ${describeYears(minimum)}` : "";
}
