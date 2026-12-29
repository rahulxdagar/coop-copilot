import { type RefObject, useLayoutEffect, useRef, useSyncExternalStore } from "react";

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
 * that moves to another group. Children are recognized by `data-slide`.
 */
export function useSlide(list: RefObject<HTMLElement | null>): void {
  const places = useRef(new Map<string, number>());
  useLayoutEffect(() => {
    if (!list.current) return;
    const before = places.current;
    const after = new Map<string, number>();
    const still = prefersLessMotion();
    for (const child of list.current.querySelectorAll<HTMLElement>("[data-slide]")) {
      const name = child.dataset.slide ?? "";
      const top = child.offsetTop;
      after.set(name, top);
      if (still || !before.size) continue;
      const old = before.get(name);
      if (old === undefined) {
        child.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 250, easing: "ease-out" });
      } else if (old !== top) {
        child.animate([{ translate: `0 ${old - top}px` }, { translate: "0 0" }], {
          duration: 420,
          easing: "cubic-bezier(0.2, 0.9, 0.25, 1)",
        });
      }
    }
    places.current = after;
  });
}
