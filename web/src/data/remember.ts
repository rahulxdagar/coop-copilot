import { useCallback, useLayoutEffect, useRef, useState } from "react";

type Change<T> = T | ((now: T) => T);

/**
 * Keeps a value in this browser. Nothing is sent anywhere. The last part of the answer is false when the
 * browser refuses to keep it, for example in a private window: then the value is gone with the page.
 */
export function useRemembered<T extends object>(
  key: string,
  initial: () => T,
  isValid: (value: unknown) => value is T,
): [T, (change: Change<T>) => void, boolean] {
  const [value, setValue] = useState<T>(() => read(key, isValid) ?? initial());
  const [isKept, setIsKept] = useState(true);
  const latest = useRef(value);

  const save = useCallback(
    (change: Change<T>) => {
      latest.current = typeof change === "function" ? change(latest.current) : change;
      setValue(latest.current);
      try {
        localStorage.setItem(key, JSON.stringify(latest.current));
        setIsKept(true);
      } catch {
        setIsKept(false);
      }
    },
    [key],
  );

  // Another tab changed it. Without this, the next change here would undo the change there. A layout effect
  // listens from the moment the page is there, a normal effect starts a little later.
  useLayoutEffect(() => {
    function onStorage(event: StorageEvent) {
      if (event.key !== key) return;
      const next = read(key, isValid);
      if (!next) return;
      latest.current = next;
      setValue(next);
    }
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [key, isValid]);

  return [value, save, isKept];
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

function parse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}
