import { useEffect, useState } from "react";
import { type Day, dayOf } from "./days.ts";
import type { JobFile } from "./types.ts";

/** The made-up jobs always look as they did on the day they were written. */
const now = (file: JobFile) => dayOf(file.sample ? new Date(file.made_at) : new Date());

/** Today, also in a tab that stayed open overnight. */
export function useToday(file: JobFile): Day {
  const [today, setToday] = useState(() => now(file));
  useEffect(() => {
    const look = () => setToday(now(file));
    document.addEventListener("visibilitychange", look);
    window.addEventListener("focus", look);
    return () => {
      document.removeEventListener("visibilitychange", look);
      window.removeEventListener("focus", look);
    };
  }, [file]);
  return today;
}
