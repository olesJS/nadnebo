import { useEffect, useState } from "react";
import { ORBIT_TYPES, groupTitle, isFiltered, NO_FILTER, type GlobeFilter } from "../../lib/globeFilter";
import type { OrbitType } from "../../api/catalog";
import { Checkbox } from "../../components/Checkbox/Checkbox";
import styles from "./GlobeFilters.module.css";

type Props = {
  filter: GlobeFilter;
  groups: string[];
  shown: number;
  total: number;
  onChange: (filter: GlobeFilter) => void;
};

const SEARCH_DELAY_MS = 250;

/** Globe filters (SPEC §3 М1): group, orbit type, search by name or NORAD, featured only. */
export function GlobeFilters({ filter, groups, shown, total, onChange }: Props) {
  // The text is typed locally and reaches the URL after a short pause.
  const [text, setText] = useState(filter.q);
  const [seenQ, setSeenQ] = useState(filter.q);
  if (seenQ !== filter.q) {
    // The URL changed from outside (reset, back button): follow it.
    setSeenQ(filter.q);
    setText(filter.q);
  }
  useEffect(() => {
    if (text === filter.q) return;
    const timer = window.setTimeout(() => onChange({ ...filter, q: text }), SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [text, filter, onChange]);

  return (
    <form className={styles.bar} role="search" aria-label="Фільтри супутників" onSubmit={(e) => e.preventDefault()}>
      <label className={styles.field}>
        Група
        <select value={filter.group} onChange={(e) => onChange({ ...filter, group: e.target.value })}>
          <option value="">усі</option>
          {groups.map((code) => (
            <option key={code} value={code}>
              {groupTitle(code)}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        Орбіта
        <select value={filter.orbit} onChange={(e) => onChange({ ...filter, orbit: e.target.value as OrbitType | "" })}>
          <option value="">усі</option>
          {ORBIT_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </label>
      <label className={styles.field}>
        Пошук
        <input
          type="search"
          value={text}
          maxLength={100}
          placeholder="назва або NORAD"
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      <Checkbox
        label="лише обрані"
        labelClassName={styles.check}
        checked={filter.featured}
        onChange={(e) => onChange({ ...filter, featured: e.target.checked })}
      />
      {isFiltered(filter) && (
        <button type="button" className={styles.reset} onClick={() => onChange(NO_FILTER)}>
          Скинути
        </button>
      )}
      <span className={styles.count} role="status">
        показано {shown} з {total}
      </span>
    </form>
  );
}
