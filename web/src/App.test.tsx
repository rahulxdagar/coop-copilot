import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import file from "../public/data/jobs.json";
import { App } from "./App.tsx";
import type { Application } from "./tracker/tracker.ts";

let isWide = true;

beforeEach(() => {
  isWide = true;
  localStorage.clear();
  history.replaceState(null, "", "/");
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  Element.prototype.scrollIntoView = vi.fn<typeof Element.prototype.scrollIntoView>();
  Element.prototype.animate = vi.fn<typeof Element.prototype.animate>();
  window.matchMedia = (query: string) =>
    ({
      matches: query.includes("min-width") && isWide,
      addEventListener() {},
      removeEventListener() {},
    }) as unknown as MediaQueryList;
  answer(file);
});
afterEach(() => vi.unstubAllGlobals());

function answer(body: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(body), { status })),
  );
}

async function open() {
  render(<App />);
  await screen.findByRole("heading", { level: 1, name: /skip the co-ops/i });
  return userEvent.setup();
}

const sent = (company: string) =>
  (JSON.parse(localStorage.getItem("demo:applications") ?? "[]") as Application[]).find(
    (one) => one.company === company,
  )?.resume;
const possible = () => screen.getByText(/jobs do not rule you out/).textContent;
const reader = () => screen.getByRole("article");
const row = (name: RegExp) => screen.getByRole("link", { name });

describe("the job feed", () => {
  it("counts the jobs that do not rule you out, and changes with your answers", async () => {
    const user = await open();
    const before = possible();
    await user.selectOptions(screen.getByLabelText("Canadian citizen or permanent resident"), "am");
    expect(possible()).not.toBe(before);
    expect(row(/Lockwood Signal/).textContent).not.toContain("Only for citizens");

    await user.click(screen.getByRole("button", { name: "Start over" }));
    expect(possible()).toBe(before);
    expect(row(/Lockwood Signal/).textContent).toContain("Only for citizens");
  });

  it("shows how long a job is open, and the last day to apply", async () => {
    const user = await open();
    expect(row(/Gravy Boat/).textContent).toContain("Posted 8 days ago");
    expect(row(/Gravy Boat/).textContent).toContain("Apply by January 5, in 7 days");
    expect(row(/Sugar Shack/).textContent).toContain("The deadline was December 20");
    expect(row(/Sugar Shack/).textContent).not.toContain("Apply by");
    await user.click(row(/Portage Maps/));
    const deadline = within(reader()).getByRole("button", { name: /Deadline/ });
    expect(deadline.textContent).toContain("January 12, in 14 days");
    expect(deadline.textContent).toContain("From the job board");
  });

  it("steps the graduation month", async () => {
    const user = await open();
    await user.click(screen.getByRole("button", { name: "graduation: less" }));
    expect(screen.getByLabelText("Your graduation month")).toHaveProperty(
      "selectedOptions.0.text",
      "Mar 2028",
    );
    expect(row(/Two Rivers AI/).textContent).toContain("yours is March 2028");
  });

  it("asks when you can start, about French and about a co-op program", async () => {
    const user = await open();
    expect(row(/Sugar Shack/).textContent).not.toContain("Only for students in a co-op program");
    await user.selectOptions(screen.getByLabelText("In a co-op program"), "am not");
    expect(screen.getByLabelText("When you can start")).toHaveProperty(
      "selectedOptions.0.text",
      "in May 2027",
    );
    await user.selectOptions(screen.getByLabelText("When you can start"), "in Sep 2027");
    expect(row(/Snowbank Payments/).textContent).toContain("you can start in September 2027");
    await user.selectOptions(screen.getByLabelText("When you can start"), "right away");
    expect(row(/Snowbank Payments/).textContent).not.toContain("you can start in");
    expect(row(/Maison Tuque/).textContent).toContain("Asks for French");
    await user.selectOptions(screen.getByLabelText("Working in French"), "can");
    expect(row(/Maison Tuque/).textContent).not.toContain("Asks for French");
  });

  it("remembers your answers and your saved jobs in this browser", async () => {
    const user = await open();
    await user.click(screen.getByRole("button", { name: "experience: more" }));
    await user.click(screen.getByRole("button", { name: /^Save .* at Chinook Grid/ }));
    document.body.replaceChildren();
    await open();
    expect(screen.getByLabelText("Your years of work experience")).toHaveProperty("value", "3");
    expect(screen.getByRole("link", { name: "Tracker 7" })).toBeTruthy();
  });

  it("can undo removing a saved job", async () => {
    const user = await open();
    const star = screen.getByRole("button", { name: /^Save .* at Chinook Grid/ });
    await user.click(star);
    await user.click(star);
    expect(star.getAttribute("aria-pressed")).toBe("false");
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(star.getAttribute("aria-pressed")).toBe("true");
  });

  it("never throws your notes away with the star, but opens them", async () => {
    const user = await open();
    expect(row(/Portage Maps/).textContent).toContain("Interview");
    await user.click(screen.getByRole("button", { name: /^Your notes on .* at Portage Maps/ }));
    expect(screen.getByLabelText("Notes")).toHaveProperty(
      "value",
      expect.stringContaining("ski route project"),
    );
  });

  it("moves a job to the tracker when you say that you applied", async () => {
    const user = await open();
    await user.click(row(/Chinook Grid/));
    await user.click(within(reader()).getByRole("button", { name: "I applied" }));
    expect(screen.getByRole("status").textContent).toContain("Follow up January 5, in 7 days");
    expect(row(/Chinook Grid/).textContent).toContain("Applied");
    expect(within(reader()).queryByRole("button", { name: "I applied" })).toBeNull();
  });

  it("filters, and offers a way back when nothing is left", async () => {
    const user = await open();
    await user.click(screen.getByRole("button", { name: /^Halifax/ }));
    expect(screen.getByText("1 job")).toBeTruthy();
    await user.type(screen.getByRole("searchbox"), "bank");
    expect(screen.getByRole("heading", { name: "No job fits all of that" })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: /Without “bank”/ }));
    expect(row(/Tidewater Robotics/)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Clear filters" }));
    expect(screen.getByText(`${file.jobs.length} jobs`)).toBeTruthy();
  });

  it("works with the keyboard", async () => {
    const user = await open();
    const first = within(reader()).getByRole("heading", { level: 2 }).textContent;
    await user.keyboard("j");
    expect(within(reader()).getByRole("heading", { level: 2 }).textContent).not.toBe(first);
    await user.keyboard("k");
    expect(within(reader()).getByRole("heading", { level: 2 }).textContent).toBe(first);
    await user.click(row(/Chinook Grid/));
    await user.keyboard("s");
    expect(screen.getByRole("link", { name: "Tracker 7" })).toBeTruthy();
    await user.keyboard("/jkst");
    expect(screen.getByRole("searchbox")).toHaveProperty("value", "jkst");
    expect(screen.getByRole("link", { name: "Tracker 7" })).toBeTruthy();
    await user.keyboard("{Escape}t");
    expect(document.activeElement?.textContent).toContain("things to do today");
  });
});

describe("the reader", () => {
  it("shows the words that rule you out, and marks them in the posting", async () => {
    const user = await open();
    await user.click(row(/Granite & Pine Bank/));
    const asks = within(reader()).getByRole("button", { name: /Permission to work/ });
    const words = "Candidates must be Canadian citizens or permanent residents.";
    expect(asks.textContent).toContain(words);
    const mark = reader().querySelector('mark[data-facts~="work_authorization"]');
    expect(mark?.textContent).toBe(words);
    expect(mark?.className).toBe("against");
    await user.click(asks);
    expect(mark?.getAttribute("data-strong")).toBe("true");
    expect(location.search).toBe("?job=lever%2Fsample%2Fbank");
  });

  it("draws the job and your graduation on one line, without guessing the month", async () => {
    const user = await open();
    await user.click(row(/Portage Maps/));
    expect(screen.getByRole("figure").textContent).toContain(
      "Starts in May 2027, ends in December 2027. You graduate in April 2028.",
    );
    await user.click(row(/Granite & Pine Bank/));
    expect(screen.getByRole("figure").textContent).toContain("Starts in summer 2027, drawn here");
    await user.click(row(/Lighthouse Hosting/));
    expect(screen.queryByRole("figure")).toBeNull();
  });

  it("replaces the list on a phone, and Back returns to it", async () => {
    isWide = false;
    const user = await open();
    expect(screen.queryByRole("article")).toBeNull();
    await user.click(row(/Portage Maps/));
    expect(document.activeElement?.textContent).toBe("Full Stack Developer, Co-op");
    expect(screen.queryByRole("searchbox")).toBeNull();
    await user.click(screen.getByRole("button", { name: /All jobs/ }));
    await waitFor(() => expect(screen.getByRole("searchbox")).toBeTruthy());
  });

  it("never turns the text or the link of a posting into code", async () => {
    const [job] = file.jobs;
    const text = '<img src=x onerror="alert(1)">';
    answer({ ...file, jobs: [{ ...job, title: text, text, url: "javascript:alert(1)" }] });
    await open();
    expect(document.querySelector("img")).toBeNull();
    expect(within(reader()).queryByRole("link")).toBeNull();
    expect(within(reader()).getAllByText(text).length).toBe(2);
  });
});

describe("the fit", () => {
  const list = () => screen.getByRole("list", { name: "Skills it names" });
  const skills = () => screen.getByRole("button", { name: /^\d+ skills?$/ });

  it("shows the skills of a posting and the resume to send, and a skill can be switched on", async () => {
    const user = await open();
    await user.click(row(/Accordion Analytics/));
    expect(within(reader()).getByRole("heading", { name: "Your skills" })).toBeTruthy();
    expect(reader().textContent).not.toContain("Send your");
    await user.click(row(/Chinook Grid/));
    expect(reader().textContent).toContain("Send your Data resume");
    await user.click(row(/Granite & Pine Bank/));
    expect(reader().textContent).toContain("You have 1 of the 3 skills it names");
    expect(skills().textContent).toBe("24 skills");
    await user.click(within(list()).getByRole("button", { name: "Java" }));
    expect(reader().textContent).toContain("You have 2 of the 3 skills it names");
    expect(row(/Granite & Pine Bank/).textContent).toContain("2 of 3 skills");
    expect(skills().textContent).toBe("25 skills");
    expect(localStorage.getItem("demo:profile")).toContain('"Java"');
  });

  it("asks for your skills and resumes in one place", async () => {
    const user = await open();
    await user.click(skills());
    const dialog = screen.getByRole("dialog", { name: "What you can do" });
    const wanted = within(dialog)
      .getByRole("heading", { name: "Asked for most, and not on your list" })
      .closest("section") as HTMLElement;
    const [most] = within(wanted).getAllByRole("button") as [HTMLElement];
    await user.click(most);
    expect(most.getAttribute("aria-pressed")).toBe("true");
    expect(skills().textContent).toBe("25 skills");

    const resume = within(dialog).getByLabelText("Data jobs");
    await user.clear(resume);
    await user.type(resume, "Numbers");
    await user.click(within(dialog).getByRole("button", { name: "Done" }));
    await user.click(row(/Chinook Grid/));
    expect(reader().textContent).toContain("Send your Numbers resume");
  });

  it("writes down which resume you sent", async () => {
    const user = await open();
    await user.click(row(/Chinook Grid/));
    await user.click(within(reader()).getByRole("button", { name: "I applied" }));
    expect(sent("Chinook Grid")).toBe("Data");
  });

  it("asks you to open the posting when only its title is known", async () => {
    const [first] = file.jobs as [(typeof file.jobs)[0]];
    const unread = { status: "explicit", value: true, quotes: [] };
    answer({ ...file, jobs: [{ ...first, text: "", facts: { ...first.facts, unread } }] });
    await open();
    expect(row(/Accordion Analytics/).textContent).toContain("Only the title was read");
    expect(reader().textContent).toContain("Only the title is known, so this is a guess");
  });

  it("still reads a file from before skills were read", async () => {
    const old = file.jobs.map(({ skills: _, also: __, ...job }) => job);
    const { skills: _, resumes: __, ...profile } = file.profile;
    answer({ ...file, profile, jobs: old });
    await open();
    expect(screen.getByRole("heading", { name: "Nothing against you" })).toBeTruthy();
    expect(screen.queryByRole("list", { name: "Skills it names" })).toBeNull();
  });

  it("shows the first jobs of a long list, and more when you ask", async () => {
    const [first] = file.jobs as [(typeof file.jobs)[0]];
    const many = Array.from({ length: 70 }, (_, n) => ({
      ...first,
      id: `job-${n}`,
      title: `Analyst ${n}`,
    }));
    answer({ ...file, jobs: many });
    const user = await open();
    const rows = () => screen.getAllByRole("link", { name: /Analyst \d/ });
    expect(rows()).toHaveLength(20);
    await user.click(screen.getByRole("button", { name: /^Show 40 more/ }));
    expect(rows()).toHaveLength(60);
    await user.click(screen.getByRole("button", { name: /^Show 10 more/ }));
    expect(rows()).toHaveLength(70);
    expect(screen.queryByRole("button", { name: /^Show \d+ more/ })).toBeNull();
  });
});

describe("loading", () => {
  it("says so while it waits, and offers another try when it fails", async () => {
    answer("", 503);
    render(<App />);
    expect(screen.getByRole("status").textContent).toBe("Reading the postings");
    expect((await screen.findByRole("alert")).textContent).toContain("answered 503");
    answer(file);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("article")).toBeTruthy();
  });
});
