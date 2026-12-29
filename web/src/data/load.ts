import type { JobFile } from "./types.ts";

export async function loadJobs(signal: AbortSignal): Promise<JobFile> {
  const response = await fetch("./data/jobs.json", { signal });
  if (!response.ok) throw new Error(`The job list answered ${response.status}`);
  const file = (await response.json()) as JobFile;
  if (!Array.isArray(file.jobs)) throw new Error("The job list has an unknown shape");
  return file;
}

/** The address comes from the posting, so anything other than a normal web link is dropped. */
export function safeUrl(url: string): string | undefined {
  return URL.parse(url)?.protocol === "https:" ? url : undefined;
}
