import { type ReactNode, useEffect, useMemo, useState } from "react";
import { Failed, Ready, Waiting } from "./App.tsx";
import { type Account, type Ask, createAccount, createAsk, type Mine } from "./data/account.ts";
import { createLogin, LoggedOut, type Login, type Settings } from "./data/login.ts";
import type { JobFile } from "./data/types.ts";
import { Logo } from "./ui/icons.tsx";

const DEMO = "https://rahulxdagar.github.io/coop-copilot/";
/** The jobs change once an hour. */
const FRESH_FOR = 60 * 60 * 1000;

interface Inside {
  file: JobFile;
  account: Account;
  ask: Ask;
}

type Entry = { login: Login } & (Inside | { note: string | null });

/** Finds out if you are logged in. If so, it gets the jobs and what you saved. */
export async function enter(): Promise<Entry> {
  const response = await fetch("./config.json");
  if (!response.ok) throw new Error(`The settings answered ${response.status}`);
  const login = createLogin((await response.json()) as Settings);
  try {
    await login.finish();
    if (!login.isIn()) return { login, note: null };
    const ask = createAsk(login);
    const [file, mine, user] = await Promise.all([
      ask<JobFile>("jobs"),
      ask<Mine>("mine"),
      login.user(),
    ]);
    return { login, file, ask, account: createAccount(ask, login, user, mine) };
  } catch (error) {
    if (error instanceof LoggedOut) return { login, note: error.message };
    throw error;
  }
}

/** The version for one person: the same pages with real jobs, behind a login. */
export function Private({ entry }: { entry: Promise<Entry> }) {
  const [state, setState] = useState<Entry | { error: string } | null>(null);

  useEffect(() => {
    entry.then(setState, (error: Error) => setState({ error: error.message }));
  }, [entry]);

  if (!state) return <Waiting />;
  if ("error" in state) {
    return (
      <Failed reason={state.error} onRetry={() => location.reload()}>
        Your tracker is safe in your account.
      </Failed>
    );
  }
  const { login } = state;
  if ("note" in state) return <Front login={login} note={state.note} />;
  return <Home {...state} onOut={(note) => setState({ login, note })} />;
}

function Home(props: Inside & { login: Login; onOut: (note: string) => void }) {
  const { account, login, ask, onOut } = props;
  const [file, setFile] = useState(props.file);

  // biome-ignore lint/correctness/useExhaustiveDependencies: onOut only sets a state
  useEffect(() => {
    const stops = [account.start(onOut), login.onLeft(() => onOut("You logged out."))];
    return () => {
      for (const stop of stops) stop();
    };
  }, [account, login]);

  // Somebody who keeps the page open for days still sees the jobs of today.
  useEffect(() => {
    let loadedAt = Date.now();
    async function onVisible() {
      if (document.visibilityState !== "visible" || Date.now() - loadedAt < FRESH_FOR) return;
      try {
        setFile(await ask<JobFile>("jobs"));
        loadedAt = Date.now();
      } catch {
        // The jobs from before are still good. If the login ended, the next change says so.
      }
    }
    document.addEventListener("visibilitychange", onVisible);
    return () => document.removeEventListener("visibilitychange", onVisible);
  }, [ask]);

  const memory = useMemo(
    () => ({ profile: account.profile, applications: account.applications, account }),
    [account],
  );
  return <Ready file={file} memory={memory} />;
}

/** The wall of the job page, one letter for each tile: clear, check or conflict. */
const WALL = "xcxxcxccxxcxxcqxcxcxxxqcxcxxccqxxcxc";
const VERDICTS: Record<string, string> = { c: "clear", q: "check", x: "conflict" };

/** What everybody sees who is not logged in. */
function Front({ login, note }: { login: Login; note: string | null }) {
  const [problem, setProblem] = useState<ReactNode>(note);
  return (
    <main className="hero on-blue plain-page front">
      <div className="inside front-columns">
        <div>
          <p className="brand poster">
            <Logo /> Co-op Copilot
          </p>
          <h1 className="poster">Log in to your jobs</h1>
          <p role="status" className={problem ? "front-note" : undefined}>
            {problem}
          </p>
          <p>
            This copy is for one person. It has real jobs from 40 companies, and a tracker that is
            the same on every device. The demo looks the same with made-up companies, and is open to
            everybody.
          </p>
          <div className="front-ways">
            <button
              type="button"
              className="button"
              onClick={() => login.start().catch((error: Error) => setProblem(error.message))}
            >
              Log in
            </button>
            <a className="top-button" href={DEMO}>
              Try the demo
            </a>
          </div>
        </div>
        <div className="front-wall" aria-hidden="true">
          {[...WALL].map((letter, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: the wall never changes
            <span key={index} className={`tile poster ${VERDICTS[letter]}`} />
          ))}
        </div>
      </div>
    </main>
  );
}
