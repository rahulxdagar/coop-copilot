import type { Profile } from "../data/types.ts";

/** Used when the job file comes without a profile. */
export const DEFAULT_PROFILE: Profile = {
  degree: "master",
  graduation: { year: 2028, month: 4 },
  school: "",
  years_of_experience: 1,
  wanted_months: { minimum: 4, maximum: 8 },
  citizen_or_permanent_resident: false,
  available_from: null,
  speaks_french: false,
  in_coop_program: true,
  skills: [],
  resumes: {},
};

function isTexts(value: unknown): boolean {
  return Array.isArray(value) && value.every((text) => typeof text === "string");
}

export function isProfile(value: unknown): value is Profile {
  const profile = value as Profile | null;
  return (
    typeof profile === "object" &&
    profile !== null &&
    ["bachelor", "master", "phd"].includes(profile.degree) &&
    Number.isInteger(profile.graduation?.year) &&
    Number.isInteger(profile.graduation?.month) &&
    typeof profile.school === "string" &&
    Number.isInteger(profile.years_of_experience) &&
    Number.isInteger(profile.wanted_months?.minimum) &&
    Number.isInteger(profile.wanted_months?.maximum) &&
    typeof profile.citizen_or_permanent_resident === "boolean" &&
    (!profile.available_from ||
      (Number.isInteger(profile.available_from.year) &&
        Number.isInteger(profile.available_from.month))) &&
    ["boolean", "undefined"].includes(typeof profile.speaks_french) &&
    ["boolean", "undefined"].includes(typeof profile.in_coop_program) &&
    (profile.skills === undefined || isTexts(profile.skills)) &&
    (profile.resumes === undefined ||
      (typeof profile.resumes === "object" &&
        profile.resumes !== null &&
        isTexts(Object.values(profile.resumes))))
  );
}
