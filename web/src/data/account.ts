import { isProfile } from "../profile/profile.ts";
import { type Application, isApplication } from "../tracker/tracker.ts";
import { LoggedOut, type Login } from "./login.ts";
import { type Keeper, parse } from "./remember.ts";
import type { Profile } from "./types.ts";

/** What the server knows about you. */
export interface Mine {
  profile: Profile | null;
  applications: Application[];
}

/** Your answers and your tracker, the same on every device. */
export interface Account {
  profile: Keeper<Profile>;
  applications: Keeper<Application[]>;
  /** Says it when changes are not on the server. Null when all is well. */
  problem: () => string | null;
  onProblem: (listener: () => void) => () => void;
  /** Sends what waits, and looks for changes from other devices. Returns how to stop. */
  start: (onOut: (reason: string) => void) => () => void;
  /** Sends the last changes, then logs out. Stays if they cannot be sent, because they would be lost. */
  logOut: () => Promise<void>;
}

export type Ask = <T>(path: "jobs" | "mine" | "changes", changes?: object) => Promise<T>;

/** The server understood the request and does not want it, so sending it again does not help. */
class Refused extends Error {}

const LARGEST_KEEPALIVE = 60_000;

export function createAsk(login: Login): Ask {
  return async (path, changes) => {
    const body = changes ? new TextEncoder().encode(JSON.stringify(changes)) : null;
    const send = async () =>
      fetch(`./api/${path}`, {
        method: body ? "POST" : "GET",
        headers: {
          Authorization: `Bearer ${await login.token()}`,
          ...(body && { "Content-Type": "application/json" }),
        },
        body,
        // Lets the last change through while you close the page. Browsers allow that for small ones.
        keepalive: body !== null && body.length < LARGEST_KEEPALIVE,
      });
    let response = await send();
    if (response.status === 401) {
      login.drop();
      response = await send();
    }
    if (response.status === 401) throw new LoggedOut("Your login ended. Log in again.");
    if (response.status === 400) {
      throw new Refused(((await response.json()) as { error: string }).error);
    }
    if (!response.ok) throw new Error(`The server answered ${response.status}`);
    return response.json();
  };
}

/** After the last key you press. */
const PAUSE = 800;
const BATCH = 50;
const FRESH_FOR = 60_000;
const FIRST_RETRY = 5_000;
const LAST_RETRY = 60_000;

const PROFILE = "profile";
const APPLICATION = "application:";

/**
 * Every change first goes to an outbox in this browser, one entry per job, and then to the server. So nothing
 * is lost without a connection, and two devices only get in each other's way when both change the same job:
 * then the last one wins.
 */
export function createAccount(ask: Ask, login: Login, user: string, mine: Mine): Account {
  const outbox = createOutbox(`mine:${user}:`);
  const hearProfile = new Set<(next: Profile) => void>();
  const hearApplications = new Set<(next: Application[]) => void>();
  const hearProblem = new Set<() => void>();

  let profile: Profile | undefined;
  let applications: Application[] = [];
  let failure: string | null = null;
  /** Counts the changes, to see if there was one while the server was thinking. */
  let version = 0;
  let loadedAt = Date.now();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let retries = 0;
  let sending: Promise<void> | null = null;
  /** Saved by a newer version of this page, in a form that this one does not know. */
  let unknown = 0;
  let isStopped = false;
  let onOut = (_reason: string) => {};

  /** Puts a waiting change on top of what the server said. */
  function apply(name: string, text: string) {
    const value = parse(text);
    if (name === PROFILE) {
      if (isProfile(value)) profile = value;
      return;
    }
    const id = name.slice(APPLICATION.length);
    if (value === null) applications = applications.filter((one) => one.id !== id);
    else if (isApplication(value)) {
      applications = applications.some((one) => one.id === id)
        ? applications.map((one) => (one.id === id ? value : one))
        : [...applications, value];
    }
  }

  function take(next: Mine) {
    profile = isProfile(next.profile) ? next.profile : undefined;
    applications = next.applications.filter(isApplication);
    unknown = next.applications.length - applications.length;
    for (const [name, text] of outbox.all()) apply(name, text);
  }

  function tell() {
    if (profile) for (const listener of hearProfile) listener(profile);
    for (const listener of hearApplications) listener(applications);
  }

  function fail(reason: string | null) {
    failure = reason;
    for (const listener of hearProblem) listener();
  }

  function put(name: string, value: object | null) {
    version++;
    outbox.put(name, JSON.stringify(value));
    if (failure) fail(failure); // The number in the message changed.
    clearTimeout(timer);
    timer = setTimeout(send, PAUSE);
  }

  function send(): Promise<void> {
    clearTimeout(timer);
    sending ??= sendAll().finally(() => {
      sending = null;
      // Something changed while the rest was on its way.
      if (!isStopped && !failure && outbox.all().size) timer = setTimeout(send, PAUSE);
    });
    return sending;
  }

  async function sendAll() {
    const waiting = [...outbox.all()];
    try {
      while (waiting.length) {
        const batch = waiting.splice(0, BATCH);
        const changes: { profile?: unknown; applications: Record<string, unknown> } = {
          applications: {},
        };
        for (const [name, text] of batch) {
          if (name === PROFILE) changes.profile = JSON.parse(text);
          else changes.applications[name.slice(APPLICATION.length)] = JSON.parse(text);
        }
        await ask("changes", changes);
        for (const [name, text] of batch) outbox.sent(name, text);
      }
      retries = 0;
      fail(null);
    } catch (error) {
      if (error instanceof LoggedOut) return onOut(error.message);
      if (error instanceof Refused) return fail(`The server refused it: ${error.message}.`);
      fail("It tries again by itself.");
      if (isStopped) return;
      timer = setTimeout(send, Math.min(FIRST_RETRY * 2 ** retries++, LAST_RETRY));
    }
  }

  async function refresh() {
    if (sending || Date.now() - loadedAt < FRESH_FOR) return;
    const before = version;
    try {
      const next = await ask<Mine>("mine");
      loadedAt = Date.now();
      if (version !== before) return; // You changed something meanwhile, so this answer is old.
      take(next);
      tell();
    } catch (error) {
      if (error instanceof LoggedOut) onOut(error.message);
      // Without a connection the page goes on with what it has.
    }
  }

  take(mine);

  return {
    profile: {
      read: () => profile,
      write(next) {
        profile = next;
        put(PROFILE, next);
        return true;
      },
      subscribe: (listener) => join(hearProfile, listener),
    },
    applications: {
      read: () => applications,
      write(next) {
        const before = new Map(applications.map((one) => [one.id, one]));
        applications = next;
        for (const one of next) {
          const old = before.get(one.id);
          if (old !== one && JSON.stringify(old) !== JSON.stringify(one)) {
            put(APPLICATION + one.id, one);
          }
          before.delete(one.id);
        }
        for (const id of before.keys()) put(APPLICATION + id, null);
        return true;
      },
      subscribe: (listener) => join(hearApplications, listener),
    },
    problem() {
      if (!failure) {
        return unknown
          ? `Reload the page to see all your jobs. ${unknown} came from a newer one.`
          : null;
      }
      const count = outbox.all().size;
      return `${count} ${count === 1 ? "change is" : "changes are"} not saved yet. ${failure}`;
    },
    onProblem: (listener) => join(hearProblem, listener),
    start(listener) {
      onOut = listener;
      isStopped = false;
      function onVisible() {
        if (document.visibilityState === "visible") refresh();
        else if (outbox.all().size) send();
      }
      function onStorage({ key, newValue }: StorageEvent) {
        const name = key === null ? null : outbox.nameOf(key);
        // An entry that is gone was sent by the other tab.
        if (name === null || newValue === null) return;
        version++;
        apply(name, newValue);
        tell();
      }
      window.addEventListener("online", send);
      window.addEventListener("storage", onStorage);
      document.addEventListener("visibilitychange", onVisible);
      if (outbox.all().size) send();
      return () => {
        isStopped = true;
        clearTimeout(timer);
        window.removeEventListener("online", send);
        window.removeEventListener("storage", onStorage);
        document.removeEventListener("visibilitychange", onVisible);
      };
    },
    async logOut() {
      await send();
      if (outbox.all().size) await send(); // What changed during the first one.
      if (outbox.all().size) return fail("So you are still logged in. Try again in a moment.");
      login.leave();
    },
  };
}

function join<T>(listeners: Set<T>, listener: T): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Changes that the server does not have yet. All tabs share it, and it is still there after a crash. */
function createOutbox(prefix: string) {
  /** What the browser had no room for. */
  const refused = new Map<string, string>();
  return {
    all(): Map<string, string> {
      const found = new Map(refused);
      for (const key of Object.keys(localStorage)) {
        const text = key.startsWith(prefix) ? localStorage.getItem(key) : null;
        if (text !== null) found.set(key.slice(prefix.length), text);
      }
      return found;
    },
    put(name: string, text: string) {
      try {
        localStorage.setItem(prefix + name, text);
        refused.delete(name);
      } catch {
        localStorage.removeItem(prefix + name); // It would be older than this one.
        refused.set(name, text);
      }
    },
    /** Forgets an entry, except if it changed on the way. */
    sent(name: string, text: string) {
      if (refused.get(name) === text) refused.delete(name);
      if (localStorage.getItem(prefix + name) === text) localStorage.removeItem(prefix + name);
    },
    nameOf: (key: string) => (key.startsWith(prefix) ? key.slice(prefix.length) : null),
  };
}
