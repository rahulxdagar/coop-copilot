import { type RefObject, useState } from "react";
import type { JobKind } from "../data/types.ts";
import { type Choice, type Filters, KIND_NAMES, NO_FILTERS } from "./filter.ts";

interface Props {
  filters: Filters;
  places: Choice[];
  terms: Choice[];
  kinds: Choice[];
  found: number;
  searchBox: RefObject<HTMLInputElement | null>;
  onChange: (filters: Filters) => void;
}

export function FilterBar({ filters, places, terms, kinds, found, searchBox, onChange }: Props) {
  const { search, ...lists } = filters;
  const isFiltered = search || Object.values(lists).some((list) => list.length > 0);
  return (
    <search className="filters">
      <div className="search">
        <label className="label" htmlFor="search">
          Search
        </label>
        <input
          ref={searchBox}
          id="search"
          type="search"
          placeholder="Python, robotics, a company…"
          value={filters.search}
          onChange={(event) => onChange({ ...filters, search: event.target.value })}
        />
      </div>
      {kinds.length > 1 && (
        <Chips
          name="About"
          choices={kinds}
          labels={KIND_NAMES}
          chosen={filters.kinds}
          onChange={(chosen) => onChange({ ...filters, kinds: chosen as JobKind[] })}
        />
      )}
      <Chips
        name="Starts"
        choices={terms}
        chosen={filters.terms}
        onChange={(chosen) => onChange({ ...filters, terms: chosen })}
      />
      <Chips
        name="Where"
        choices={places}
        chosen={filters.places}
        onChange={(chosen) => onChange({ ...filters, places: chosen })}
      />
      <p className="found" aria-live="polite">
        <b>{found === 1 ? "1 job" : `${found} jobs`}</b>
        {isFiltered && (
          <button type="button" className="link-button" onClick={() => onChange(NO_FILTERS)}>
            Clear filters
          </button>
        )}
      </p>
    </search>
  );
}

interface ChipsProps {
  name: string;
  choices: Choice[];
  /** What to show, if it is not the name itself. */
  labels?: Record<string, string>;
  chosen: string[];
  onChange: (chosen: string[]) => void;
}

/** With many cities, the small ones wait behind a button. */
const MOST_CHIPS = 9;

function Chips({ name, choices, labels = {}, chosen, onChange }: ChipsProps) {
  const [isOpen, setIsOpen] = useState(false);
  const isLong = choices.length > MOST_CHIPS + 1;
  const shown =
    isLong && !isOpen
      ? choices.filter((choice, index) => index < MOST_CHIPS || chosen.includes(choice.name))
      : choices;
  return (
    <fieldset className="chips">
      <legend className="label">{name}</legend>
      <div>
        {shown.map(({ name: choice, count }) => {
          const on = chosen.includes(choice);
          return (
            <button
              key={choice}
              type="button"
              className="chip"
              aria-pressed={on}
              data-empty={count === 0}
              onClick={() =>
                onChange(on ? chosen.filter((other) => other !== choice) : [...chosen, choice])
              }
            >
              {labels[choice] ?? choice} <span className="label">{count}</span>
            </button>
          );
        })}
        {isLong && (
          <button
            type="button"
            className="chip more"
            aria-expanded={isOpen}
            onClick={() => setIsOpen(!isOpen)}
          >
            {isOpen ? "Fewer" : `${choices.length - shown.length} more`}
          </button>
        )}
      </div>
    </fieldset>
  );
}
