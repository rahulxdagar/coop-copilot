import { type ChangeEvent, useState } from "react";
import { restore, toBackup } from "./tracker.ts";
import type { Tracker } from "./useTracker.ts";

/** The tracker exists only in this browser, so you can take a copy with you. */
export function Copies({ tracker }: { tracker: Tracker }) {
  const [problem, setProblem] = useState<string | null>(null);
  const { applications, isKept } = tracker;

  function download() {
    const url = URL.createObjectURL(
      new Blob([toBackup(applications, new Date())], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = "co-op-tracker.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  async function load(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    try {
      tracker.replaceAll(restore(await file.text(), applications), `Loaded ${file.name}`);
      setProblem(null);
    } catch (error) {
      setProblem(`${(error as Error).message}. Nothing was changed.`);
    }
    input.value = "";
  }

  return (
    <section className="copies" aria-labelledby="copies-title">
      <div>
        <h2 id="copies-title">Keep a copy</h2>
        <p>
          Your tracker is only in this browser, and some browsers clear it when you stay away for a
          week. A copy also moves it to another computer.
        </p>
        {!isKept && (
          <p className="problem" role="alert">
            This browser refuses to keep your changes. Download a copy before you close the page.
          </p>
        )}
        {problem && (
          <p className="problem" role="alert">
            {problem}
          </p>
        )}
      </div>
      <div className="actions">
        <button
          type="button"
          className="button"
          disabled={applications.length === 0}
          onClick={download}
        >
          Download a copy
        </button>
        <label className="button">
          Load a copy
          <input
            type="file"
            accept="application/json,.json"
            className="hidden-text"
            onChange={load}
          />
        </label>
      </div>
    </section>
  );
}
