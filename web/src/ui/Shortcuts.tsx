import { useEffect, useRef } from "react";

export type Key = "j" | "k" | "s" | "t" | "/" | "Escape";

const KEYS: [key: string, meaning: string][] = [
  ["J", "next job"],
  ["K", "previous job"],
  ["S", "save or remove"],
  ["/", "search"],
  ["T", "tracker and back"],
  ["?", "this list"],
];

/** One key does one thing, as long as you are not typing in a field. */
export function Shortcuts({ actions }: { actions: Partial<Record<Key, () => void>> }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const latest = useRef(actions);
  latest.current = actions;

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (document.querySelector("dialog[open]")) return;
      const target = event.target as HTMLElement;
      if (target.closest("input, select, textarea")) {
        if (event.key === "Escape") target.blur();
        return;
      }
      if (event.key === "?") {
        dialog.current?.showModal();
        return;
      }
      const action = latest.current[event.key as Key];
      if (!action) return;
      event.preventDefault();
      action();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <>
      <button
        type="button"
        className="top-button keys-button"
        onClick={() => dialog.current?.showModal()}
      >
        Keys <kbd>?</kbd>
      </button>
      <dialog ref={dialog} className="keys" aria-labelledby="keys-title">
        <h2 className="poster" id="keys-title">
          Keyboard
        </h2>
        <dl>
          {KEYS.map(([key, meaning]) => (
            <div key={key}>
              <dt>
                <kbd>{key}</kbd>
              </dt>
              <dd>{meaning}</dd>
            </div>
          ))}
        </dl>
        <form method="dialog">
          <button type="submit" className="button">
            Close
          </button>
        </form>
      </dialog>
    </>
  );
}
