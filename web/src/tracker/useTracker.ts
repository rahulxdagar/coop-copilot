import { useEffect, useState } from "react";
import type { Day } from "../data/days.ts";
import { read, useRemembered } from "../data/remember.ts";
import type { JobFile } from "../data/types.ts";
import { demoTracker } from "./demo.ts";
import { type Application, isTracker, put, track, without } from "./tracker.ts";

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

const isIdList = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((id) => typeof id === "string");

/** The demo starts with examples. Otherwise it starts with the jobs you saved before there was a tracker. */
function first(space: string, file: JobFile, today: Day): Application[] {
  if (file.sample) return demoTracker(file.jobs, today);
  const saved = read(`${space}:saved`, isIdList) ?? [];
  return file.jobs.filter((job) => saved.includes(job.id)).map((job) => track(job, today));
}

const MESSAGE_TIME = 6000;

export function useTracker(space: string, file: JobFile, today: Day): Tracker {
  const [applications, save, isKept] = useRemembered(
    `${space}:applications`,
    () => first(space, file, today),
    isTracker,
  );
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
