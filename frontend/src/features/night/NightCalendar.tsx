import type { Night } from "../../api/night";
import { heatLevel, nightShortDate, nightWeekday } from "../../lib/night";
import styles from "./NightCalendar.module.css";

type Props = { nights: Night[]; selected: string; best: string | null; onSelect: (date: string) => void };

/** Heat calendar of the coming nights: the brighter the cell, the better the night. */
export function NightCalendar({ nights, selected, best, onSelect }: Props) {
  return (
    <div className={styles.wrap}>
      <ol className={styles.grid}>
        {nights.map((night) => (
          <li key={night.date}>
            <button
              type="button"
              className={styles.cell}
              aria-pressed={night.date === selected}
              onClick={() => onSelect(night.date)}
            >
              <span className={styles.date}>
                {nightWeekday(night.date)} {nightShortDate(night.date)}
              </span>
              <span className={styles.heat} data-level={night.q === null ? "none" : heatLevel(night.q)}>
                {night.q === null ? "—" : Math.round(night.q)}
              </span>
              <span className={styles.note}>{cellNote(night, best)}</span>
            </button>
          </li>
        ))}
      </ol>
      <p className={styles.legend}>
        <span>Гірше</span>
        {[0, 1, 2, 3, 4].map((level) => (
          <span key={level} className={styles.swatch} data-level={level} aria-hidden="true" />
        ))}
        <span>Краще · індекс від 0 до 100</span>
      </p>
    </div>
  );
}

function cellNote(night: Night, best: string | null): string {
  if (night.dark_hours === 0) return "не темніє";
  if (night.q === null) return "немає прогнозу";
  return night.date === best ? "найкраща" : "";
}
