import { useEffect, useState, type ComponentProps } from "react";

type Props = Omit<ComponentProps<"input">, "value" | "onChange" | "type"> & {
  value: string;
  /** Called after a short pause in typing, so the URL is not rewritten on every key. */
  onChange: (value: string) => void;
};

const SEARCH_DELAY_MS = 250;

/** A search field whose text reaches the owner (and the URL) after a short pause. */
export function SearchInput({ value, onChange, ...input }: Props) {
  const [text, setText] = useState(value);
  const [seen, setSeen] = useState(value);
  if (seen !== value) {
    // The value changed from outside (reset, back button): follow it.
    setSeen(value);
    setText(value);
  }
  useEffect(() => {
    if (text === value) return;
    const timer = window.setTimeout(() => onChange(text), SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [text, value, onChange]);

  return <input type="search" maxLength={100} {...input} value={text} onChange={(e) => setText(e.target.value)} />;
}
