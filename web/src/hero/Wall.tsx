import { type KeyboardEvent, useRef, useState } from "react";
import type { JudgedJob } from "../feed/filter.ts";
import type { Verdict } from "../profile/flags.ts";
import { RollingNumber } from "../ui/RollingNumber.tsx";
import { monogram, Tile } from "../ui/Tile.tsx";

interface Props {
  /** Always in the same order, so that a tile flips in its place. */
  jobs: JudgedJob[];
  /** The jobs that pass the filters. The others turn to their empty side. */
  visible: Set<string>;
  verdicts: Verdict[];
  onVerdict: (verdict: Verdict) => void;
  onOpen: (id: string) => void;
}

export const VERDICT_NAMES: Record<Verdict, string> = {
  clear: "Clear",
  check: "Check first",
  conflict: "Ruled out",
};

/** Every open job as a tile. */
export function Wall({ jobs, visible, verdicts, onVerdict, onOpen }: Props) {
  const [active, setActive] = useState(0);
  const [pointed, setPointed] = useState<string | null>(null);
  const grid = useRef<HTMLDivElement>(null);
  const count = (verdict: Verdict) => jobs.filter((job) => job.verdict === verdict).length;
  const possible = jobs.length - count("conflict");
  const shown = jobs.find(({ job }) => job.id === pointed);

  /** One stop for the Tab key. The arrow keys move inside the wall. */
  function move(event: KeyboardEvent) {
    const tiles = [...(grid.current?.querySelectorAll<HTMLElement>("button") ?? [])];
    const first = tiles[0]?.offsetTop;
    const columns = tiles.filter((tile) => tile.offsetTop === first).length || 1;
    const steps: Record<string, number> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      ArrowUp: -columns,
      ArrowDown: columns,
      Home: -active,
      End: tiles.length - 1 - active,
    };
    const step = steps[event.key];
    if (step === undefined) return;
    event.preventDefault();
    const next = Math.min(Math.max(active + step, 0), tiles.length - 1);
    setActive(next);
    tiles[next]?.focus();
  }

  return (
    <div className="wall">
      <p className="wall-count">
        <span className="poster wall-number">
          <RollingNumber value={possible} />
        </span>
        <span>
          of {jobs.length} open software jobs
          <br />
          don’t rule you out
        </span>
      </p>
      <p className="hidden-text" aria-live="polite">
        {possible} of {jobs.length} jobs do not rule you out
      </p>
      {/* biome-ignore lint/a11y/useSemanticElements: a fieldset is for form fields, and these open jobs */}
      <div
        ref={grid}
        className={jobs.length > 30 ? "wall-grid many" : "wall-grid"}
        role="group"
        aria-label="All jobs. Use the arrow keys to move."
        onKeyDown={move}
        onPointerLeave={() => setPointed(null)}
      >
        {jobs.map(({ job, verdict }, index) => (
          <button
            key={job.id}
            type="button"
            className={visible.has(job.id) ? "wall-tile" : "wall-tile off"}
            tabIndex={index === Math.min(active, jobs.length - 1) ? 0 : -1}
            aria-label={`${monogram(job.company)}, ${job.company}, ${job.title}: ${VERDICT_NAMES[verdict]}`}
            onClick={() => onOpen(job.id)}
            onFocus={() => {
              setActive(index);
              setPointed(job.id);
            }}
            onBlur={() => setPointed(null)}
            onPointerEnter={() => setPointed(job.id)}
          >
            <Tile company={job.company} verdict={verdict} delay={index * 9} arrives />
          </button>
        ))}
      </div>
      <p className="wall-hint" aria-hidden="true">
        {shown ? (
          <>
            <b>{shown.job.company}</b> {shown.flags[0]?.message ?? shown.job.title}
          </>
        ) : (
          "Each tile is a job. Pick one to read why."
        )}
      </p>
      <div className="legend">
        {(["clear", "check", "conflict"] as const).map((verdict) => (
          <button
            key={verdict}
            type="button"
            aria-pressed={verdicts.includes(verdict)}
            onClick={() => onVerdict(verdict)}
          >
            <span className={`swatch tile ${verdict}`} aria-hidden="true" />
            {VERDICT_NAMES[verdict]} <b>{count(verdict)}</b>
          </button>
        ))}
      </div>
    </div>
  );
}
