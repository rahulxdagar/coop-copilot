/** The file that `coop export` writes. Postings come from companies, so all their text is untrusted. */
export interface JobFile {
  made_at: string;
  /** True when the companies are made up. */
  sample: boolean;
  profile: Profile | null;
  jobs: Job[];
}

export interface Job {
  id: string;
  company: string;
  title: string;
  locations: string[];
  url: string;
  published: string | null;
  first_seen: string;
  /** Empty if only the title is known. */
  text: string;
  facts: Facts;
  // Jobs that were put in the tracker before these two existed do not have them.
  /** The ids of the same job in other places. */
  also?: string[];
  skills?: Skill[];
}

/** The three kinds of jobs here. Each can have a resume of its own. */
export type JobKind = "software" | "data" | "ai";

export interface Skill {
  name: string;
  /** "any" says nothing about the kind of job. "other" is the core of a different one, like chip design. */
  kind: JobKind | "any" | "other";
  in_title: boolean;
  /** As the posting writes it. */
  words: string;
}

export interface Profile {
  degree: Exclude<Degree, "any">;
  graduation: YearMonth;
  school: string;
  years_of_experience: number;
  wanted_months: { minimum: number; maximum: number };
  citizen_or_permanent_resident: boolean;
  // Profiles that were saved before these existed do not have them.
  /** null means right away. */
  available_from?: YearMonth | null;
  /** Well enough to work in it. */
  speaks_french?: boolean;
  in_coop_program?: boolean;
  /** Names from `backend/src/coop/skills.py`. Without them, jobs are not sorted by how well they fit. */
  skills?: string[];
  /** Which resume to send. */
  resumes?: Partial<Record<JobKind, string>>;
}

export interface Fact<T> {
  /** "unclear" means that the posting mentions it, but not in a way the rules understand. */
  status: "found" | "unclear" | "unknown";
  value: T | null;
  /** The exact words of the posting. */
  quotes: string[];
}

export interface Facts {
  term_length: Fact<Months>;
  start: Fact<Start>;
  experience: Fact<Experience>;
  education: Fact<Education>;
  graduation: Fact<Graduation>;
  returns_to_school: Fact<boolean>;
  school: Fact<string>;
  work_authorization: Fact<WorkAuthorization>;
  /** The last day to apply, such as "2027-01-15". No quotes if it comes from a field of the job board. */
  deadline: Fact<string>;
  // Jobs that were put in the tracker before these existed do not have them.
  /** "found" for "start immediately", "unclear" for "immediate opening". */
  starts_now?: Fact<boolean>;
  french?: Fact<boolean>;
  other_language?: Fact<string>;
  coop_program?: Fact<boolean>;
  clearance?: Fact<boolean>;
  publications?: Fact<boolean>;
  waiting_list?: Fact<boolean>;
  /** Found if only the title and what a list says are known. */
  unread?: Fact<boolean>;
}

export type FactName = keyof Facts;

export interface Months {
  minimum: number;
  /** null means "or longer". */
  maximum: number | null;
}

export interface YearMonth {
  year: number;
  month: number;
}

export type Season = "winter" | "spring" | "summer" | "fall";

export interface Start {
  year: number;
  month: number | null;
  season: Season | null;
}

export interface Experience {
  minimum: number | null;
  maximum: number | null;
}

export type Degree = "bachelor" | "master" | "phd" | "any";

export interface Education {
  levels: Degree[];
  enrolled: boolean;
}

export interface Graduation {
  earliest: YearMonth | null;
  latest: YearMonth | null;
}

export type WorkAuthorization =
  | "citizens or permanent residents only"
  | "paid by a program for citizens and permanent residents"
  | "export control rules apply"
  | "no sponsorship"
  | "must be allowed to work in the country"
  | "sponsorship is possible";
