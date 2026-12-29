import type { RefObject } from "react";
import { type Choice, type Filters, NO_FILTERS } from "./filter.ts";

interface Props {
  filters: Filters;
  places: Choice[];
  terms: Choice[];
  found: number;
  searchBox: RefObject<HTMLInputElement | null>;
  onChange: (filters: Filters) => void;
}

export function FilterBar({ filters, places, terms, found, searchBox, onChange }: Props) {
  const isFiltered =
    filters.search ||
    filters.savedOnly ||
    filters.places.length + filters.terms.length + filters.verdicts.length > 0;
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
  chosen: string[];
  onChange: (chosen: string[]) => void;
}

function Chips({ name, choices, chosen, onChange }: ChipsProps) {
  return (
    <fieldset className="chips">
      <legend className="label">{name}</legend>
      <div>
        {choices.map(({ name: choice, count }) => {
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
              {choice} <span className="label">{count}</span>
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
