import { useEffect, useState } from "react";
import { type Keeper, useRemembered } from "../data/remember.ts";
import { type Application, put, without } from "./tracker.ts";

export interface Message {
  text: string;
  undo: () => void;
}

export interface Tracker {
  applications: Application[];
  /** False when this browser refuses to keep anything. */
  isKept: boolean;
  message: Message | null;
  /** Adds or changes one. With a text, you see it and can undo it. */
  put: (changed: Application, text?: string) => void;
  remove: (id: string) => void;
  replaceAll: (applications: Application[], text: string) => void;
}

const MESSAGE_TIME = 6000;

export function useTracker(keeper: Keeper<Application[]>, first: () => Application[]): Tracker {
  const [applications, save, isKept] = useRemembered(keeper, first);
  const [message, setMessage] = useState<Message | null>(null);

  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => setMessage(null), MESSAGE_TIME);
    return () => clearTimeout(timer);
  }, [message]);

  function say(text: string, undo: (now: Application[]) => Application[]) {
    setMessage({
      text,
      undo: () => {
        save(undo);
        setMessage(null);
      },
    });
  }

  return {
    applications,
    isKept,
    message,
    put(changed, text) {
      const before = applications.find((one) => one.id === changed.id);
      save((now) => put(now, changed));
      // Without a text it is typing. An older undo would then take back the typing as well.
      if (!text) setMessage(null);
      else say(text, (now) => (before ? put(now, before) : without(now, changed.id)));
    },
    remove(id) {
      const before = applications.find((one) => one.id === id);
      if (!before) return;
      save((now) => without(now, id));
      say(`Removed ${before.company}`, (now) => put(now, before));
    },
    replaceAll(next, text) {
      const before = applications;
      save(next);
      say(text, () => before);
    },
  };
}
