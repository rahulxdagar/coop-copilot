/**
 * The login of the private version, without a library: the "authorization code" flow of OAuth 2 with PKCE.
 * You type the password on the login page of Amazon Cognito, so this app never sees it.
 */

/** From config.json, which `cloud.py site` writes. */
export interface Settings {
  login: string;
  client: string;
}

export interface Login {
  isIn: () => boolean;
  /** Leaves for the login page. */
  start: () => Promise<void>;
  /** When you come back from the login page, trades the code in the address for a login. */
  finish: () => Promise<void>;
  /** Opens the API for an hour. Gets a new one when the old one is about to end. */
  token: () => Promise<string>;
  /** The server did not accept the token, so the next one has to be new. */
  drop: () => void;
  /** The id of the person, which never changes. */
  user: () => Promise<string>;
  leave: () => void;
  /** Calls back when you log out in another tab. */
  onLeft: (listener: () => void) => () => void;
}

/** You have to log in again. The message says why. */
export class LoggedOut extends Error {}

/** Lives for 30 days, and gets new tokens. The access token itself is only ever in memory. */
const REFRESH = "login:refresh";
/** What we have to remember while you are on the login page. */
const TRIP = "login:trip";
const EARLY = 60;

export function createLogin({ login, client }: Settings): Login {
  let access: { token: string; until: number } | null = null;
  let asking: Promise<string> | null = null;
  const home = () => new URL("./", location.href).href;

  async function trade(values: Record<string, string>): Promise<string> {
    const response = await fetch(`${login}/oauth2/token`, {
      method: "POST",
      body: new URLSearchParams({ client_id: client, ...values }),
    });
    if (response.status === 400) {
      localStorage.removeItem(REFRESH);
      throw new LoggedOut("Your login ended. Log in again, and everything is as you left it.");
    }
    if (!response.ok) throw new Error(`The login answered ${response.status}`);
    const answer = (await response.json()) as {
      access_token: string;
      refresh_token?: string;
      expires_in: number;
    };
    if (answer.refresh_token) localStorage.setItem(REFRESH, answer.refresh_token);
    access = {
      token: answer.access_token,
      until: Date.now() + (answer.expires_in - EARLY) * 1000,
    };
    return access.token;
  }

  async function renew(): Promise<string> {
    const refresh_token = localStorage.getItem(REFRESH);
    if (!refresh_token) throw new LoggedOut("You are logged out.");
    return trade({ grant_type: "refresh_token", refresh_token });
  }

  async function token(): Promise<string> {
    if (access && Date.now() < access.until) return access.token;
    asking ??= renew().finally(() => {
      asking = null;
    });
    return asking;
  }

  return {
    token,
    isIn: () => localStorage.getItem(REFRESH) !== null,
    async start() {
      const trip = { state: random(), verifier: random(), back: location.search };
      sessionStorage.setItem(TRIP, JSON.stringify(trip));
      const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(trip.verifier));
      const question = new URLSearchParams({
        response_type: "code",
        client_id: client,
        redirect_uri: home(),
        scope: "openid",
        state: trip.state,
        code_challenge_method: "S256",
        code_challenge: base64url(new Uint8Array(hash)),
      });
      location.assign(`${login}/oauth2/authorize?${question}`);
    },
    async finish() {
      const answer = new URLSearchParams(location.search);
      if (!answer.has("state") || !(answer.has("code") || answer.has("error"))) return;
      const trip = JSON.parse(sessionStorage.getItem(TRIP) ?? "{}") as Record<string, string>;
      sessionStorage.removeItem(TRIP);
      // The code works only once, so it must not stay in the address or in the history.
      history.replaceState(null, "", `${location.pathname}${trip.back ?? ""}`);
      const code = answer.get("code");
      // Without the check of the state, a link from somebody else could log you in to their account.
      if (!code || !trip.verifier || answer.get("state") !== trip.state) {
        throw new LoggedOut("The login did not finish. Try again.");
      }
      await trade({
        grant_type: "authorization_code",
        code,
        redirect_uri: home(),
        code_verifier: trip.verifier,
      });
    },
    drop() {
      access = null;
    },
    async user() {
      const [, content = ""] = (await token()).split(".");
      const text = atob(content.replaceAll("-", "+").replaceAll("_", "/"));
      return (JSON.parse(text) as { sub: string }).sub;
    },
    leave() {
      const refresh = localStorage.getItem(REFRESH);
      localStorage.removeItem(REFRESH);
      access = null;
      if (refresh) {
        // The answer does not matter, because nothing here knows the token any more.
        fetch(`${login}/oauth2/revoke`, {
          method: "POST",
          mode: "no-cors",
          keepalive: true,
          body: new URLSearchParams({ client_id: client, token: refresh }),
        }).catch(() => {});
      }
      const back = new URLSearchParams({ client_id: client, logout_uri: home() });
      location.assign(`${login}/logout?${back}`);
    },
    onLeft(listener) {
      const onStorage = (event: StorageEvent) => {
        if ((event.key === REFRESH || event.key === null) && !localStorage.getItem(REFRESH)) {
          access = null;
          listener();
        }
      };
      window.addEventListener("storage", onStorage);
      return () => window.removeEventListener("storage", onStorage);
    },
  };
}

function random(): string {
  return base64url(crypto.getRandomValues(new Uint8Array(32)));
}

function base64url(bytes: Uint8Array): string {
  return btoa(String.fromCharCode(...bytes))
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replaceAll("=", "");
}
