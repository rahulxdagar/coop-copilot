import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import demo from "../public/data/jobs.json";
import type { JobFile, Profile } from "./data/types.ts";
import { enter, Private } from "./Private.tsx";
import { type Application, own } from "./tracker/tracker.ts";

const LOGIN = "https://login.example.com";
const file = { ...demo, sample: false, profile: null } as JobFile;
const TOKEN = `e30.${btoa(JSON.stringify({ sub: "me" }))}.signature`;

/** Stands in for the API and the login page. It remembers what it was told. */
const server = {
  profile: null as Profile | null,
  applications: new Map<string, Application>(),
  requests: [] as { path: string; body: string; token: string | null }[],
  isOnline: true,
  /** Whether the refresh token still works. */
  isLoginGood: true,
  tokens: 0,
  /** Keeps back the answers of these paths, until the promise is done. */
  slow: new Map<string, Promise<void>>(),
};
const asked = (path: string) => server.requests.filter((one) => one.path === path);

async function answer(address: string, init: RequestInit = {}): Promise<Response> {
  const path = address.replace(LOGIN, "").replace("./", "");
  const response = await handle(path, init);
  await server.slow.get(path);
  return response;
}

/** Returns what lets the answers through again. */
function slowDown(path: string): () => void {
  const { promise, resolve } = Promise.withResolvers<void>();
  server.slow.set(path, promise);
  return resolve;
}

async function handle(path: string, init: RequestInit): Promise<Response> {
  const { body } = init;
  const text = ArrayBuffer.isView(body) ? new TextDecoder().decode(body) : String(body ?? "");
  const token = new Headers(init.headers).get("Authorization");
  server.requests.push({ path, body: text, token });
  if (path === "config.json") return Response.json({ login: LOGIN, client: "a-client" });
  if (!server.isOnline) throw new TypeError("Failed to fetch");
  if (path === "/oauth2/token") {
    if (!server.isLoginGood) return Response.json({ error: "invalid_grant" }, { status: 400 });
    server.tokens++;
    const refresh = text.includes("authorization_code") ? { refresh_token: "refresh-1" } : {};
    return Response.json({ access_token: TOKEN, expires_in: 3600, ...refresh });
  }
  if (path === "/oauth2/revoke") return new Response();
  if (path === "api/jobs") return Response.json(file);
  if (path === "api/mine") {
    return Response.json({
      profile: server.profile,
      applications: [...server.applications.values()],
    });
  }
  const changes = JSON.parse(text) as {
    profile?: Profile;
    applications: Record<string, Application | null>;
  };
  if (changes.profile) server.profile = changes.profile;
  for (const [id, one] of Object.entries(changes.applications)) {
    if (one?.notes === "too long") {
      return Response.json({ error: "An application is too long" }, { status: 400 });
    }
    if (one) server.applications.set(id, one);
    else server.applications.delete(id);
  }
  return Response.json({});
}

let visited: string[] = [];

beforeEach(() => {
  Object.assign(server, { profile: null, isOnline: true, isLoginGood: true, tokens: 0 });
  server.requests = [];
  server.applications.clear();
  server.slow.clear();
  visited = [];
  localStorage.clear();
  sessionStorage.clear();
  history.replaceState(null, "", "/?view=tracker");
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  Element.prototype.scrollIntoView = vi.fn<typeof Element.prototype.scrollIntoView>();
  Element.prototype.animate = vi.fn<typeof Element.prototype.animate>();
  window.matchMedia = () =>
    ({
      matches: true,
      addEventListener() {},
      removeEventListener() {},
    }) as unknown as MediaQueryList;
  vi.stubGlobal("fetch", vi.fn(answer));
  // The app waits 800 ms after the last key. Here it waits 100, so that the tests take less time.
  const wait = globalThis.setTimeout;
  vi.stubGlobal("setTimeout", (run: () => void, time?: number, ...rest: []) =>
    wait(run, time === 800 ? 100 : time, ...rest),
  );
  // jsdom cannot go to another page.
  const { href } = location;
  vi.stubGlobal("location", {
    get href() {
      return new URL(document.location.href).href || href;
    },
    get search() {
      return document.location.search;
    },
    get pathname() {
      return document.location.pathname;
    },
    assign: (to: string) => visited.push(to),
    reload: () => {},
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
});

function application(company: string, change: Partial<Application> = {}): Application {
  const about = { company, title: "Intern", place: "Toronto", url: "" };
  return { ...own(about, "2026-12-29"), ...change };
}

/** Opens the app as somebody who logged in some days ago. */
async function open(...applications: Application[]) {
  localStorage.setItem("login:refresh", "refresh-1");
  for (const one of applications) server.applications.set(one.id, one);
  const page = render(<Private entry={enter()} />);
  await screen.findByRole("navigation", { name: "Pages" });
  // The page can be on the screen a moment before it listens for changes of the tab.
  await act(async () => {});
  return { user: userEvent.setup(), ...page };
}

const outbox = () => Object.keys(localStorage).filter((key) => key.startsWith("mine:"));
const card = (name: RegExp) => screen.getByRole("link", { name });
const sheet = () => within(screen.getByRole("dialog"));
const saved = (id: string) => server.applications.get(id);

describe("logging in", () => {
  it("shows nothing but a login page, and asks for no jobs", async () => {
    render(<Private entry={enter()} />);
    expect(await screen.findByRole("heading", { name: "Log in to your jobs" })).toBeTruthy();
    expect(server.requests.map(({ path }) => path)).toEqual(["config.json"]);
    expect(screen.getByRole("link", { name: "Try the demo" })).toBeTruthy();
  });

  it("goes to the login page and comes back to the same view, with proof that it was us", async () => {
    render(<Private entry={enter()} />);
    await userEvent.click(await screen.findByRole("button", { name: "Log in" }));
    await waitFor(() => expect(visited).toHaveLength(1));
    const question = new URL(visited[0] as string).searchParams;
    expect(Object.fromEntries(question)).toMatchObject({
      response_type: "code",
      client_id: "a-client",
      scope: "openid",
      code_challenge_method: "S256",
      redirect_uri: "http://localhost:3000/",
    });

    document.body.replaceChildren();
    history.replaceState(null, "", `/?code=once&state=${question.get("state")}`);
    render(<Private entry={enter()} />);
    expect(await screen.findByRole("heading", { name: "Nothing to track yet" })).toBeTruthy();
    expect(document.location.search).toBe("?view=tracker");
    const [trade] = asked("/oauth2/token");
    const { code, code_verifier } = Object.fromEntries(new URLSearchParams(trade?.body));
    expect(code).toBe("once");
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(code_verifier));
    const challenge = btoa(String.fromCharCode(...new Uint8Array(hash)));
    expect(question.get("code_challenge")).toBe(
      challenge.replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", ""),
    );
    expect(asked("api/mine")[0]?.token).toBe(`Bearer ${TOKEN}`);
    // The token that opens the API is never written down.
    expect(JSON.stringify({ ...localStorage })).not.toContain(TOKEN);
  });

  it("refuses a login that somebody else started", async () => {
    sessionStorage.setItem(
      "login:trip",
      JSON.stringify({ state: "mine", verifier: "v", back: "" }),
    );
    history.replaceState(null, "", "/?code=theirs&state=theirs");
    render(<Private entry={enter()} />);
    expect(await screen.findByText(/did not finish/)).toBeTruthy();
    expect(asked("/oauth2/token")).toHaveLength(0);
    expect(document.location.search).toBe("");
  });

  it("asks you to log in again when the login ended", async () => {
    server.isLoginGood = false;
    localStorage.setItem("login:refresh", "old");
    render(<Private entry={enter()} />);
    expect(await screen.findByText(/Your login ended/)).toBeTruthy();
    expect(localStorage.getItem("login:refresh")).toBeNull();
  });

  it("says so when there is no connection, and does not log you out", async () => {
    server.isOnline = false;
    localStorage.setItem("login:refresh", "refresh-1");
    render(<Private entry={enter()} />);
    expect((await screen.findByRole("alert")).textContent).toContain("safe in your account");
    expect(localStorage.getItem("login:refresh")).toBe("refresh-1");
  });
});

describe("your account", () => {
  it("saves only the job that you changed, once you stop typing", async () => {
    const [one, other] = [application("Café Nord"), application("Tide")];
    const { user } = await open(one, other);
    await user.click(card(/Café Nord/));
    await user.type(sheet().getByLabelText("Notes"), "Ask");
    expect(outbox()).toEqual([`mine:me:application:${one.id}`]);
    await waitFor(() => expect(saved(one.id)?.notes).toBe("Ask"));
    expect(asked("api/changes")).toHaveLength(1);
    expect(Object.keys(JSON.parse(asked("api/changes")[0]?.body ?? "").applications)).toEqual([
      one.id,
    ]);
    await waitFor(() => expect(outbox()).toEqual([]));
    expect(server.tokens).toBe(1);
  });

  it("saves your answers and removes a job, and Undo brings it back", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    await user.click(card(/Café Nord/));
    await user.click(sheet().getByRole("button", { name: "Remove from tracker" }));
    await waitFor(() => expect(saved(one.id)).toBeUndefined());
    await user.click(screen.getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(saved(one.id)).toEqual(one));

    await user.click(screen.getByRole("link", { name: "Jobs" }));
    await user.click(screen.getByRole("button", { name: "experience: more" }));
    await waitFor(() => expect(server.profile?.years_of_experience).toBe(2));
    // It would replace the answers that the emails use.
    expect(screen.queryByRole("button", { name: "Start over" })).toBeNull();
  });

  it("keeps changes without a connection, says so, and sends them later", async () => {
    const one = application("Café Nord");
    const { user, unmount } = await open(one);
    server.isOnline = false;
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("1 change is not saved yet");
    expect(saved(one.id)?.stage).toBe("saved");

    // The page is closed and opened again. The change is still there, and now it arrives.
    unmount();
    server.isOnline = true;
    await open();
    expect(screen.queryByRole("button", { name: "I applied: Café Nord" })).toBeNull();
    await waitFor(() => expect(saved(one.id)?.stage).toBe("applied"));
    await waitFor(() => expect(outbox()).toEqual([]));
  });

  it("sends at once when the connection is back", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    server.isOnline = false;
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    await screen.findByRole("alert");
    server.isOnline = true;
    fireEvent(window, new Event("online"));
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(saved(one.id)?.stage).toBe("applied");
  });

  it("does not wait when you close the page", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    fireEvent(document, new Event("visibilitychange"));
    await waitFor(() => expect(saved(one.id)?.stage).toBe("applied"));
  });

  it("shows what you did on another device when you come back", async () => {
    const one = application("Café Nord");
    await open(one);
    server.applications.set("own#phone", application("Tide", { id: "own#phone" }));
    const later = Date.now() + 61_000;
    vi.spyOn(Date, "now").mockReturnValue(later);
    fireEvent(document, new Event("visibilitychange"));
    expect(await screen.findByRole("link", { name: /Tide/ })).toBeTruthy();
    expect(card(/Café Nord/)).toBeTruthy();
  });

  it("does not lose what you change while an earlier change is on its way", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    const goOn = slowDown("api/changes");
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    await waitFor(() => expect(saved(one.id)?.stage).toBe("applied"));
    await user.click(screen.getByRole("button", { name: "Got an interview: Café Nord" }));
    goOn();
    await waitFor(() => expect(saved(one.id)?.stage).toBe("interview"));
    await waitFor(() => expect(outbox()).toEqual([]));
  });

  it("does not go back to an old answer that arrives late", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    const goOn = slowDown("api/mine");
    const later = Date.now() + 61_000;
    vi.spyOn(Date, "now").mockReturnValue(later);
    fireEvent(document, new Event("visibilitychange"));
    await waitFor(() => expect(asked("api/mine")).toHaveLength(2));
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    await waitFor(() => expect(outbox()).toEqual([]));
    await act(async () => goOn());
    expect(screen.queryByRole("button", { name: "I applied: Café Nord" })).toBeNull();
  });

  it("follows another tab, and leaves the sending to it", async () => {
    const one = application("Café Nord");
    await open(one);
    const key = `mine:me:application:${one.id}`;
    act(() => {
      const newValue = JSON.stringify({ ...one, company: "Café Sud" });
      window.dispatchEvent(new StorageEvent("storage", { key, newValue }));
    });
    expect(card(/Café Sud/)).toBeTruthy();
    expect(asked("api/changes")).toHaveLength(0);
  });

  it("explains a change that the server does not want, and does not send it forever", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    await user.click(card(/Café Nord/));
    await user.type(sheet().getByLabelText("Notes"), "too long");
    await waitFor(() =>
      expect(document.querySelector(".not-saved")?.textContent).toContain("is too long"),
    );
    const count = asked("api/changes").length;
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(asked("api/changes")).toHaveLength(count);
  });

  it("stops and keeps the change when the login ends while you work", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    server.isLoginGood = false;
    vi.spyOn(Date, "now").mockReturnValue(Date.now() + 2 * 60 * 60 * 1000);
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    expect(await screen.findByRole("heading", { name: "Log in to your jobs" })).toBeTruthy();
    expect(outbox()).toHaveLength(1);
    const count = asked("/oauth2/token").length;
    await new Promise((resolve) => setTimeout(resolve, 400));
    expect(asked("/oauth2/token")).toHaveLength(count);
  });
});

describe("logging out", () => {
  it("sends the last change, and leaves nothing behind", async () => {
    const one = application("Café Nord");
    const { user } = await open(one);
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    await user.click(screen.getByRole("button", { name: "Log out" }));
    await waitFor(() => expect(visited).toHaveLength(1));
    expect(visited[0]).toContain(`${LOGIN}/logout?client_id=a-client&logout_uri=`);
    expect(saved(one.id)?.stage).toBe("applied");
    expect(asked("/oauth2/revoke")[0]?.body).toContain("token=refresh-1");
    expect(localStorage).toHaveLength(0);
  });

  it("does not throw away a change that cannot be saved", async () => {
    const { user } = await open(application("Café Nord"));
    server.isOnline = false;
    await user.click(screen.getByRole("button", { name: "I applied: Café Nord" }));
    await user.click(screen.getByRole("button", { name: "Log out" }));
    expect((await screen.findByRole("alert")).textContent).toContain("still logged in");
    expect(visited).toEqual([]);
    expect(outbox()).toHaveLength(1);
  });

  it("also logs out the other tabs", async () => {
    await open();
    localStorage.removeItem("login:refresh");
    fireEvent(window, new StorageEvent("storage", { key: "login:refresh" }));
    expect(await screen.findByRole("heading", { name: "Log in to your jobs" })).toBeTruthy();
  });
});
