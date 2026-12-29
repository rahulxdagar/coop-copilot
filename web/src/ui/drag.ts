import { type PointerEvent as CardEvent, useEffect, useRef, useState } from "react";

const STARTS_AFTER = 6;
const EDGE = 70;
const SCROLL_STEP = 14;

interface Drop {
  name: string;
  /** The `data-drop` of what is under the pointer, or null if you let go somewhere else. */
  target: string | null;
  /** How far the card is from its place on the page. */
  x: number;
  y: number;
}

/**
 * Picks a card up with the mouse and drops it on anything with `data-drop`. A finger scrolls the page
 * instead, so every move also needs a button.
 */
export function useDrag(onDrop: (drop: Drop) => void) {
  const [dragged, setDragged] = useState<string | null>(null);
  const latest = useRef(onDrop);
  latest.current = onDrop;
  const stop = useRef<AbortController>(null);
  useEffect(() => () => stop.current?.abort(), []);

  function start(event: CardEvent<HTMLElement>, name: string) {
    if (event.button !== 0 || event.pointerType === "touch") return;
    if ((event.target as HTMLElement).closest("button")) return;
    const card = event.currentTarget;
    const from = { x: event.clientX, y: event.clientY + window.scrollY };
    const pointer = { x: event.clientX, y: event.clientY };
    let over: HTMLElement | null = null;
    let isMoving = false;
    let frame = 0;

    const listening = new AbortController();
    stop.current = listening;
    const { signal } = listening;
    const distance = () => ({ x: pointer.x - from.x, y: pointer.y + window.scrollY - from.y });

    function aim(next: HTMLElement | null) {
      if (next === over) return;
      over?.removeAttribute("data-over");
      next?.setAttribute("data-over", "true");
      over = next;
      // Over something small, such as a day, the card would hide what you aim at.
      card.toggleAttribute("data-tiny", next !== null && next.clientWidth < card.clientWidth / 2);
    }

    function follow() {
      if (pointer.y < EDGE) window.scrollBy(0, -SCROLL_STEP);
      else if (pointer.y > window.innerHeight - EDGE) window.scrollBy(0, SCROLL_STEP);
      const { x, y } = distance();
      card.style.translate = `${x}px ${y}px`;
      aim(
        document.elementFromPoint(pointer.x, pointer.y)?.closest<HTMLElement>("[data-drop]") ??
          null,
      );
      frame = requestAnimationFrame(follow);
    }

    function finish(isReleased: boolean) {
      const place = distance();
      const target = isReleased ? (over?.dataset.drop ?? null) : null;
      listening.abort();
      if (!isMoving) return;
      ignoreClick(isReleased);
      latest.current({ name, target, ...place });
      setDragged(null);
    }

    signal.addEventListener("abort", () => {
      cancelAnimationFrame(frame);
      aim(null);
      card.style.translate = "";
      card.style.transformOrigin = "";
    });
    window.addEventListener(
      "pointermove",
      (move) => {
        pointer.x = move.clientX;
        pointer.y = move.clientY;
        const { x, y } = distance();
        if (isMoving || Math.hypot(x, y) < STARTS_AFTER) return;
        isMoving = true;
        const { left, top } = card.getBoundingClientRect();
        card.style.transformOrigin = `${pointer.x - left}px ${pointer.y - top}px`;
        setDragged(name);
        follow();
      },
      { signal },
    );
    window.addEventListener("pointerup", () => finish(true), { signal });
    window.addEventListener("pointercancel", () => finish(false), { signal });
    window.addEventListener(
      "keydown",
      (key) => {
        if (key.key === "Escape") finish(false);
      },
      { signal },
    );
  }

  return { dragged, start };
}

/** Letting go of a card also counts as a click on it, which would open it. */
function ignoreClick(isReleased: boolean) {
  const ignore = (click: Event) => {
    click.preventDefault();
    click.stopPropagation();
  };
  const stopIgnoring = () =>
    setTimeout(() => window.removeEventListener("click", ignore, { capture: true }));
  window.addEventListener("click", ignore, { capture: true });
  if (isReleased) stopIgnoring();
  else window.addEventListener("pointerup", stopIgnoring, { once: true });
}
