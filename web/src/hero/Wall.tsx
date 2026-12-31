import { type KeyboardEvent, useRef, useState } from "react";
import type { JudgedJob } from "../feed/filter.ts";
import type { Verdict } from "../profile/flags.ts";
import { RollingNumber } from "../ui/RollingNumber.tsx";
import { monogram, Tile } from "../ui/Tile.tsx";

interface Props {
  /** The best first. */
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

/** Six rows, so that the jobs below are near. A phone shows fewer (hero.css). */
const MOST_TILES = 60;

/** The best open jobs, one tile each. */
export function Wall({ jobs, visible, verdicts, onVerdict, onOpen }: Props) {
  const [active, setActive] = useState(0);
  const [pointed, setPointed] = useState<string | null>(null);
  const grid = useRef<HTMLDivElement>(null);
  const count = (verdict: Verdict) => jobs.filter((job) => job.verdict === verdict).length;
  const possible = jobs.length - count("conflict");
  // The tiles stay the ones that were best at first, so that a tile flips in its place.
  const [places] = useState(() => jobs.slice(0, MOST_TILES).map(({ job }) => job.id));
  const byId = new Map(jobs.map((judged) => [judged.job.id, judged]));
  const tiles = places.flatMap((id) => byId.get(id) ?? []);
  const shown = pointed === null ? undefined : byId.get(pointed);

  /** One stop for the Tab key. The arrow keys move inside the wall. */
  function move(event: KeyboardEvent) {
    const buttons = [...(grid.current?.querySelectorAll<HTMLElement>("button") ?? [])].filter(
      (button) => getComputedStyle(button).display !== "none",
    );
    const first = buttons[0]?.offsetTop;
    const columns = buttons.filter((button) => button.offsetTop === first).length || 1;
    const steps: Record<string, number> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      ArrowUp: -columns,
      ArrowDown: columns,
      Home: -active,
      End: buttons.length - 1 - active,
    };
    const step = steps[event.key];
    if (step === undefined) return;
    event.preventDefault();
    const next = Math.min(Math.max(active + step, 0), buttons.length - 1);
    setActive(next);
    buttons[next]?.focus();
  }

  return (
    <div className="wall">
      <p className="wall-count">
        <span className="poster wall-number">
          <RollingNumber value={possible} />
        </span>
        <span>
          of {jobs.length} open jobs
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
        className={tiles.length > 30 ? "wall-grid many" : "wall-grid"}
        role="group"
        aria-label="Jobs, the best first. Use the arrow keys to move."
        onKeyDown={move}
        onPointerLeave={() => setPointed(null)}
      >
        {tiles.map(({ job, verdict }, index) => (
          <button
            key={job.id}
            type="button"
            className={visible.has(job.id) ? "wall-tile" : "wall-tile off"}
            tabIndex={index === Math.min(active, tiles.length - 1) ? 0 : -1}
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
          "Each tile is a job, the best first. Pick one."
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
