"use client";

/** Big tappable choices, used instead of small dropdowns. */

import { Icon } from "./icons";

interface ChoicesProps<T extends string> {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}

export function Choices<T extends string>({ label, options, value, onChange }: ChoicesProps<T>) {
  return (
    <div role="group" aria-label={label}>
      <p className="mb-1 font-bold">{label}</p>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => {
          const isChosen = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={isChosen}
              onClick={() => onChange(option.value)}
              className={`min-h-12 rounded-2xl border-2 px-4 font-bold transition active:scale-95 ${
                isChosen
                  ? "border-ink bg-ink text-white"
                  : "border-ink/30 bg-white text-ink hover:border-ink"
              }`}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </div>
  );
}

interface TagListProps {
  id: string;
  label: string;
  hint: string;
  suggestions: string[];
  values: string[];
  onChange: (values: string[]) => void;
}

/** A list the person builds by tapping common answers or typing their own. */
export function TagList({ id, label, hint, suggestions, values, onChange }: TagListProps) {
  const add = (value: string) => {
    const text = value.trim();
    const isNew = !values.some((item) => item.toLowerCase() === text.toLowerCase());
    if (text && isNew) onChange([...values, text]);
  };
  return (
    <div>
      <label htmlFor={id} className="block font-bold">
        {label}
      </label>
      <p>{hint}</p>
      <ul className="mt-2 flex flex-wrap gap-2">
        {values.map((value) => (
          <li key={value}>
            <button
              type="button"
              onClick={() => onChange(values.filter((item) => item !== value))}
              aria-label={`Remove ${value}`}
              className="flex min-h-12 items-center gap-2 rounded-2xl bg-ink px-4 font-bold text-white"
            >
              {value}
              <Icon name="cross" className="size-5" />
            </button>
          </li>
        ))}
        {suggestions
          .filter((suggestion) => !values.includes(suggestion))
          .map((suggestion) => (
            <li key={suggestion}>
              <button
                type="button"
                onClick={() => add(suggestion)}
                className="min-h-12 rounded-2xl border-2 border-dashed border-ink/40 px-4 hover:border-ink"
              >
                + {suggestion}
              </button>
            </li>
          ))}
      </ul>
      <input
        id={id}
        maxLength={80}
        placeholder="Type another and press Enter"
        className="mt-2 min-h-12 w-full rounded-2xl border-2 border-ink/50 bg-white px-4 text-ink placeholder:text-ink-soft"
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          add(event.currentTarget.value);
          event.currentTarget.value = "";
        }}
        onBlur={(event) => {
          add(event.currentTarget.value);
          event.currentTarget.value = "";
        }}
      />
    </div>
  );
}
