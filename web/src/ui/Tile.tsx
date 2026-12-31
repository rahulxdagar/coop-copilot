import { memo, useLayoutEffect, useRef } from "react";
import type { Verdict } from "../profile/flags.ts";
import { prefersLessMotion } from "./motion.ts";

const SMALL_WORDS = new Set(["and", "of", "the", "for"]);

/** "Granite & Pine Bank" becomes "GP". */
export function monogram(company: string): string {
  const words = company
    .split(/[^\p{L}\p{N}]+/u)
    .filter((word) => word && !SMALL_WORDS.has(word.toLowerCase()));
  const [first = "", second] = words;
  return (second ? first.slice(0, 1) + second.slice(0, 1) : first.slice(0, 2)).toUpperCase();
}

const turned = (degrees: number) => `perspective(300px) rotateX(${degrees}deg)`;

interface Props {
  company: string;
  /** "own" is a job without a posting to check. */
  verdict: Verdict | "own";
  /** Tiles on the wall flip one after the other. */
  delay?: number;
  /** Also flip when the tile appears. */
  arrives?: boolean;
}

/** The square that stands for one job. It flips when the verdict changes. */
export const Tile = memo(function Tile({ company, verdict, delay = 0, arrives = false }: Props) {
  const tile = useRef<HTMLSpanElement>(null);
  const shown = useRef<string | null>(null);

  useLayoutEffect(() => {
    const element = tile.current;
    if (!element?.animate) return;
    const now = getComputedStyle(element).backgroundColor;
    const before = shown.current ?? (arrives ? "transparent" : now);
    shown.current = now;
    if (before === now || prefersLessMotion()) return;
    element.animate(
      [
        { transform: turned(0), backgroundColor: before },
        { transform: turned(-90), backgroundColor: before, offset: 0.5, easing: "step-end" },
        { transform: turned(90), backgroundColor: now, offset: 0.501 },
        { transform: turned(0), backgroundColor: now },
      ],
      { duration: 420, delay, easing: "ease-in-out", fill: "backwards" },
    );
  });

  return (
    <span ref={tile} className={`tile poster ${verdict}`} aria-hidden="true">
      {monogram(company)}
    </span>
  );
});
