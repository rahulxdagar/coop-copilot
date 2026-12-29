import type { Message } from "../tracker/useTracker.ts";

/** Says what just happened. Nothing asks "are you sure?", because everything can be undone here. */
export function Toast({ message }: { message: Message | null }) {
  return (
    <div className="toast" role="status">
      {message && (
        <p key={message.text}>
          {message.text}
          <button type="button" className="link-button" onClick={message.undo}>
            Undo
          </button>
        </p>
      )}
    </div>
  );
}
