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
  /** False only when the title clearly names another field. */
  software: boolean;
  text: string;
  facts: Facts;
}

export interface Profile {
  degree: Exclude<Degree, "any">;
  graduation: YearMonth;
  school: string;
  years_of_experience: number;
  wanted_months: { minimum: number; maximum: number };
  citizen_or_permanent_resident: boolean;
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
  | "export control rules apply"
  | "no sponsorship"
  | "must be allowed to work in the country"
  | "sponsorship is possible";
