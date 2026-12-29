import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import file from "../../public/data/jobs.json";
import { App } from "../App.tsx";
import type { Job } from "../data/types.ts";
import { type Application, track } from "./tracker.ts";

const TODAY = "2026-12-29";
const jobs = file.jobs as Job[];

beforeEach(() => {
  localStorage.clear();
  history.replaceState(null, "", "/?view=tracker");
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  Element.prototype.animate = vi.fn<typeof Element.prototype.animate>();
  window.matchMedia = () =>
    ({
      matches: false,
      addEventListener() {},
      removeEventListener() {},
    }) as unknown as MediaQueryList;
  answer(file);
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function answer(body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(body))),
  );
}

async function open() {
  render(<App />);
  await screen.findByRole("heading", { level: 1 });
  return userEvent.setup();
}

const title = () => screen.getByRole("heading", { level: 1 }).textContent;
const stage = (name: string) => screen.getByRole("region", { name: new RegExp(`^${name}`) });
const stored = (space = "demo"): Application[] =>
  JSON.parse(localStorage.getItem(`${space}:applications`) ?? "[]");
const sheet = () => screen.getByRole("dialog");
const day = (text: string) =>
  [...document.querySelectorAll<HTMLElement>("[data-drop]")].find(
    (one) => one.dataset.drop === `day:${text}`,
  );

describe("the tracker page", () => {
  it("counts down as you do what there is to do, and can take it back", async () => {
    const user = await open();
    expect(title()).toMatch(/^2.* things to do today$/);
    await user.click(screen.getByRole("button", { name: "I followed up: Ice Road Logistics" }));
    expect(title()).toMatch(/^1.* thing to do today$/);
    await user.click(screen.getByRole("button", { name: "I followed up: Caribou Compute" }));
    expect(title()).toBe("Nothing to do today");
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(title()).toMatch(/^1.* thing/);
  });

  it("moves a job to its next stage", async () => {
    const user = await open();
    await user.click(within(stage("Saved")).getByRole("button", { name: "I applied: Gravy Boat" }));
    expect(
      within(stage("Applied")).getByRole("link", { name: /Gravy Boat/ }).textContent,
    ).toContain("Follow up on January 5, in 7 days");
    expect(within(stage("Saved")).queryByText("Gravy Boat")).toBeNull();
  });

  it("plans a job on the day where you drop it, and Escape changes nothing", async () => {
    await open();
    const card = within(stage("Interview")).getByRole("link", { name: /Portage Maps/ });
    const target = day("2027-01-11") as HTMLElement;
    document.elementFromPoint = () => target;
    const drag = () => {
      fireEvent.pointerDown(card, { button: 0, clientX: 10, clientY: 300 });
      fireEvent.pointerMove(window, { clientX: 60, clientY: 300 });
    };
    drag();
    expect(target.dataset.over).toBe("true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(target.dataset.over).toBeUndefined();
    expect(within(target).queryByRole("button")).toBeNull();
    fireEvent.pointerUp(window);

    drag();
    fireEvent.pointerUp(window);
    expect(within(target).getByRole("button", { name: /Portage Maps, January 11/ })).toBeTruthy();
    expect(day("2026-12-28")).toBeUndefined();
  });

  it("keeps what you write about a job", async () => {
    const user = await open();
    await user.click(within(stage("Saved")).getByRole("link", { name: /Two Rivers AI/ }));
    expect(document.activeElement?.textContent).toBe("Applied AI Engineer Intern");
    await user.type(within(sheet()).getByLabelText("Notes"), "Ask about housing");
    await user.type(within(sheet()).getByLabelText("Resume version"), "AI v1");
    await user.click(within(sheet()).getByRole("button", { name: "In 2 weeks" }));
    await user.click(within(sheet()).getByRole("radio", { name: /Interview/ }));
    expect(stored().find((one) => one.company === "Two Rivers AI")).toMatchObject({
      stage: "interview",
      notes: "Ask about housing",
      resume: "AI v1",
      next_day: null,
    });
    // The message is inside the sheet, or nobody could press "Undo".
    await user.click(within(sheet()).getByRole("button", { name: "Undo" }));
    expect(stored().find((one) => one.company === "Two Rivers AI")).toMatchObject({
      stage: "saved",
      notes: "Ask about housing",
      next_day: "2027-01-12",
    });
  });

  it("puts the focus on the card again, also when it moved", async () => {
    const user = await open();
    await user.click(within(stage("Saved")).getByRole("link", { name: /Two Rivers AI/ }));
    await user.click(within(sheet()).getByRole("radio", { name: /Applied/ }));
    await user.click(within(sheet()).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(document.activeElement).toBe(
      within(stage("Applied")).getByRole("link", { name: /Two Rivers AI/ }),
    );
  });

  it("offers the company's deadline when you planned another day", async () => {
    const user = await open();
    await user.click(within(stage("Saved")).getByRole("link", { name: /Gravy Boat/ }));
    expect(within(sheet()).queryByRole("button", { name: "Use it" })).toBeNull();
    await user.click(within(sheet()).getByRole("button", { name: "Tomorrow" }));
    await user.click(within(sheet()).getByRole("button", { name: "Use it" }));
    expect(within(sheet()).getByLabelText("Apply by")).toHaveProperty("value", "2027-01-05");
  });

  it("adds a job from elsewhere, and removes it again", async () => {
    const user = await open();
    await user.click(screen.getByRole("button", { name: /Add a job/ }));
    await user.type(screen.getByLabelText("Company"), "Café Nord");
    await user.type(screen.getByLabelText("Job title"), "Web intern{Enter}");
    await user.click(within(stage("Saved")).getByRole("link", { name: /Café Nord/ }));
    expect(within(sheet()).getByText("Added by you")).toBeTruthy();
    expect(within(sheet()).queryByRole("link")).toBeNull();
    await user.click(within(sheet()).getByRole("button", { name: "Remove from tracker" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.queryByRole("link", { name: /Café Nord/ })).toBeNull();
  });

  it("still has the posting after the company took it down", async () => {
    answer({ ...file, jobs: jobs.filter((job) => job.company !== "Portage Maps") });
    const [job] = jobs.filter(({ company }) => company === "Portage Maps");
    localStorage.setItem("demo:applications", JSON.stringify([track(job as Job, TODAY)]));
    const user = await open();
    const card = within(stage("Saved")).getByRole("link", { name: /Portage Maps/ });
    expect(card.textContent).toContain("took the posting down");
    await user.click(card);
    expect(within(sheet()).getByText(/Portage draws maps/)).toBeTruthy();
    expect(within(sheet()).queryByRole("link", { name: "Open the posting" })).toBeNull();
  });

  it("starts empty with real jobs, except for what you saved before", async () => {
    answer({ ...file, sample: false });
    await open();
    expect(title()).toBe("Nothing to track yet");
    document.body.replaceChildren();
    localStorage.clear();
    localStorage.setItem("jobs:saved", JSON.stringify([jobs[0]?.id]));
    await open();
    expect(stage("Saved").textContent).toContain(jobs[0]?.company);
  });

  it("loads a copy, and refuses another file", async () => {
    const user = await open();
    const input = screen.getByLabelText("Load a copy");
    await user.upload(input, new File(["{}"], "other.json", { type: "application/json" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Nothing was changed");
    const copy = JSON.stringify({ applications: [track(jobs[0] as Job, TODAY)] });
    await user.upload(input, new File([copy], "mine.json", { type: "application/json" }));
    await waitFor(() => expect(stage("Saved").textContent).toContain(jobs[0]?.company));
    expect(stored()).toHaveLength(8);
  });

  it("puts a tracker it cannot read aside, and says when the browser keeps nothing", async () => {
    localStorage.setItem("demo:applications", '[{"id": "from the future"}]');
    const user = await open();
    expect(localStorage.getItem("demo:applications:unreadable")).toContain("from the future");
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("full");
    });
    await user.click(within(stage("Saved")).getByRole("button", { name: /I applied: Gravy/ }));
    expect(screen.getByRole("alert").textContent).toContain("refuses to keep your changes");
    expect(stage("Applied").textContent).toContain("Gravy Boat");
  });

  it("follows a change in another tab", async () => {
    await open();
    localStorage.setItem("demo:applications", "[]");
    fireEvent(window, new StorageEvent("storage", { key: "demo:applications" }));
    expect(title()).toBe("Nothing to track yet");
  });
});
