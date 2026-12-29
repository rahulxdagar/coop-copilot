import { type RefObject, useCallback, useLayoutEffect, useRef, useSyncExternalStore } from "react";

export function useMedia(query: string): boolean {
  return useSyncExternalStore(
    (listener) => {
      const media = matchMedia(query);
      media.addEventListener("change", listener);
      return () => media.removeEventListener("change", listener);
    },
    () => matchMedia(query).matches,
  );
}

export function prefersLessMotion(): boolean {
  return matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * When the children change places, each one slides from its old place to the new one, so you can follow a job
 * that moves to another group. Children are recognized by `data-slide`, also when they move to another parent.
 * Places are measured from the nearest positioned parent, which should be `list` itself.
 */
export function useSlide(list: RefObject<HTMLElement | null>) {
  const places = useRef(new Map<string, { x: number; y: number }>());
  useLayoutEffect(() => {
    if (!list.current) return;
    const before = places.current;
    const after: typeof before = new Map();
    const still = prefersLessMotion();
    for (const child of list.current.querySelectorAll<HTMLElement>("[data-slide]")) {
      const name = child.dataset.slide ?? "";
      const place = { x: child.offsetLeft, y: child.offsetTop };
      after.set(name, place);
      if (still || !before.size) continue;
      const old = before.get(name);
      if (!old) {
        child.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 250, easing: "ease-out" });
      } else if (old.x !== place.x || old.y !== place.y) {
        child.animate(
          [
            { translate: `${old.x - place.x}px ${old.y - place.y}px`, zIndex: 1 },
            { translate: "0 0", zIndex: 1 },
          ],
          { duration: 420, easing: "cubic-bezier(0.2, 0.9, 0.25, 1)" },
        );
      }
    }
    places.current = after;
  });

  /** The next slide of this child starts where you dropped it. */
  return useCallback((name: string, x: number, y: number) => {
    const place = places.current.get(name);
    if (place) places.current.set(name, { x: place.x + x, y: place.y + y });
  }, []);
}
