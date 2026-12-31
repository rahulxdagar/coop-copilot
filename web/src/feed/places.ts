import type { Job } from "../data/types.ts";

const CITIES = [
  "Toronto",
  "Ottawa",
  "Montréal",
  "Vancouver",
  "Waterloo",
  "Kitchener",
  "Calgary",
  "Edmonton",
  "Québec",
  "Halifax",
  "Winnipeg",
  "Victoria",
  "Mississauga",
  "Markham",
  "Kanata",
  "Burnaby",
  "London",
  "Hamilton",
  "Regina",
  "Saskatoon",
  "St. John's",
  "Fredericton",
  "Moncton",
  "Brampton",
  "Guelph",
  "Laval",
  "Longueuil",
  "Oakville",
  "Richmond Hill",
  "Richmond",
  "Scarborough",
  "Surrey",
  "Vaughan",
];
const IN_CANADA =
  /\b(canada|ontario|qu[eé]bec|british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick)\b/i;
const ELSEWHERE = /\b(united kingdom|uk|united states|usa?|england)\b/i;

/** Boards write one city in many ways: "Toronto, ON", "Hub - Toronto, Canada", "Toronto Headquarters". */
export function placesOf(job: Pick<Job, "locations">): string[] {
  const places = job.locations.flatMap((location) => {
    if (ELSEWHERE.test(location)) return [];
    // Only the part before the comma, so that "Montréal, Quebec" is not in Québec City.
    const start = plain(location.split(",")[0] ?? "");
    const city = CITIES.find((name) => start.includes(plain(name)));
    if (city) return [city];
    return start.includes("remote") ? ["Remote"] : [];
  });
  return [...new Set(places)];
}

/** Lower case and without accents, so that "montreal" finds "Montréal". */
export function plain(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

/** What to show for a job: its Canadian cities, or the board's own words if there are none. */
export function placeLabel(job: Pick<Job, "locations">): string {
  const places = placesOf(job);
  if (places.length) return places.join(", ");
  return job.locations.find((location) => IN_CANADA.test(location)) ?? "Canada";
}
