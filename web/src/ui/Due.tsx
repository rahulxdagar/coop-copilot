import { type Day, daysBetween, describeDue } from "../data/days.ts";

const SOON = 7;

export type Urgency = "late" | "soon" | "later";

export function urgency(day: Day, today: Day): Urgency {
  const left = daysBetween(today, day);
  return left < 0 ? "late" : left <= SOON ? "soon" : "later";
}

interface Props {
  /** "Apply by", "Interview on". */
  field?: string;
  day: Day;
  today: Day;
}

/** A date you have to do something about, and how far away it is. */
export function Due({ field, day, today }: Props) {
  const text = describeDue(day, today);
  const split = text.lastIndexOf(", ") + 1;
  return (
    <span className="due label" data-urgency={urgency(day, today)}>
      {field && `${field} `}
      <span className="whole">{text.slice(0, split)}</span>
      {text.slice(split)}
    </span>
  );
}
