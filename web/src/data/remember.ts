import { useCallback, useLayoutEffect, useRef, useState } from "react";

type Change<T> = T | ((now: T) => T);

/** Keeps one value: in this browser, or in your account. */
export interface Keeper<T> {
  /** Undefined when there is nothing yet. */
  read: () => T | undefined;
  /** False when the value will be gone with the page. */
  write: (next: T) => boolean;
  /** Hears changes that were made somewhere else, such as in another tab. */
  subscribe: (listener: (next: T) => void) => () => void;
}

/** The last part of the answer is false when the browser refuses to keep the value. */
export function useRemembered<T extends object>(
  keeper: Keeper<T>,
  initial: () => T,
): [T, (change: Change<T>) => void, boolean] {
  const [value, setValue] = useState<T>(() => keeper.read() ?? initial());
  const [isKept, setIsKept] = useState(true);
  const latest = useRef(value);

  const save = useCallback(
    (change: Change<T>) => {
      latest.current = typeof change === "function" ? change(latest.current) : change;
      setValue(latest.current);
      setIsKept(keeper.write(latest.current));
    },
    [keeper],
  );

  // Without this, the next change here would undo a change from another tab. A layout effect listens from the
  // moment the page is there, a normal effect starts a little later.
  useLayoutEffect(
    () =>
      keeper.subscribe((next) => {
        latest.current = next;
        setValue(next);
      }),
    [keeper],
  );

  return [value, save, isKept];
}

/** Keeps a value in this browser. Nothing is sent anywhere. */
export function inBrowser<T>(key: string, isValid: (value: unknown) => value is T): Keeper<T> {
  return {
    read: () => read(key, isValid),
    write(next) {
      try {
        localStorage.setItem(key, JSON.stringify(next));
        return true;
      } catch {
        return false; // For example in a private window.
      }
    },
    subscribe(listener) {
      function onStorage(event: StorageEvent) {
        const next = event.key === key && read(key, isValid);
        if (next) listener(next);
      }
      window.addEventListener("storage", onStorage);
      return () => window.removeEventListener("storage", onStorage);
    },
  };
}

export function read<T>(key: string, isValid: (value: unknown) => value is T): T | undefined {
  try {
    const text = localStorage.getItem(key);
    if (text === null) return undefined;
    const value = parse(text);
    if (isValid(value)) return value;
    // It may be somebody's notes, so put it aside before a new value replaces it.
    localStorage.setItem(`${key}:unreadable`, text);
  } catch {
    // Private windows can refuse storage. The app still works, it just forgets.
  }
  return undefined;
}

export function parse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}
