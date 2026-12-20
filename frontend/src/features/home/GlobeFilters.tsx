import { ORBIT_TYPES, activeFilters, groupTitle, isFiltered, NO_FILTER, type GlobeFilter } from "../../lib/globeFilter";
import type { OrbitType } from "../../api/catalog";
import { Checkbox } from "../../components/Checkbox/Checkbox";
import { FilterPanel } from "../../components/FilterPanel/FilterPanel";
import { SearchInput } from "../../components/FilterPanel/SearchInput";
import styles from "./GlobeFilters.module.css";

type Props = {
  filter: GlobeFilter;
  groups: string[];
  shown: number;
  total: number;
  onChange: (filter: GlobeFilter) => void;
};

/** Globe filters (SPEC §3 М1): group, orbit type, search by name or NORAD, featured only.
 * The "above the horizon" table follows the same filter. */
export function GlobeFilters({ filter, groups, shown, total, onChange }: Props) {
  return (
    <form className={styles.bar} role="search" aria-label="Фільтри супутників" onSubmit={(e) => e.preventDefault()}>
      <FilterPanel active={activeFilters(filter)} className={styles.fields}>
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
          <SearchInput value={filter.q} placeholder="назва або NORAD" onChange={(q) => onChange({ ...filter, q })} />
        </label>
        <Checkbox
          label="лише обрані"
          labelClassName={styles.check}
          checked={filter.featured}
          onChange={(e) => onChange({ ...filter, featured: e.target.checked })}
        />
        {(isFiltered(filter) || filter.minEl > 0) && (
          <button type="button" className={styles.reset} onClick={() => onChange(NO_FILTER)}>
            Скинути фільтри
          </button>
        )}
      </FilterPanel>
      <span className={styles.count} role="status">
        показано {shown} з {total}
      </span>
    </form>
  );
}
