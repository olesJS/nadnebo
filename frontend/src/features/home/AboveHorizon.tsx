import { useMemo } from "react";
import type { Observer } from "../../lib/lookAngles";
import { HORIZON_MIN_ELEVATIONS, horizonRows } from "../../lib/globeFilter";
import { aboveHorizon, type TrackedSatellite } from "../../lib/orbit";
import { formatLocalTime } from "../../lib/time";
import styles from "./SidePanel.module.css";

type Props = {
  /** Every tracked object: the "of M" count. */
  satellites: TrackedSatellite[];
  /** Objects left by the globe filters. */
  shown: TrackedSatellite[];
  minEl: number;
  onMinEl: (minEl: number) => void;
  /** Whether any filter (globe or table) is on; then an empty table offers a reset. */
  filtered: boolean;
  onReset: () => void;
  observer: Observer;
  locationName: string;
  at: Date;
  isLive: boolean;
  selectedId: number | null;
  onSelect: (noradId: number) => void;
};

/** Objects above the horizon at the shown moment, under the globe filters and a minimum elevation;
 * also the keyboard way to pick a satellite. */
export function AboveHorizon(props: Props) {
  const { satellites, shown, minEl, onMinEl, filtered, onReset } = props;
  const { observer, locationName, at, isLive, selectedId, onSelect } = props;
  const time = at.getTime();
  // One propagation of every object: the total is counted before the filters.
  const sky = useMemo(() => aboveHorizon(satellites, observer, new Date(time)), [satellites, observer, time]);
  const rows = useMemo(() => horizonRows(sky, shown, minEl), [sky, shown, minEl]);

  return (
    <section className={styles.section} aria-labelledby="above-horizon">
      <h2 id="above-horizon" className="label">
        Над горизонтом {isLive ? "зараз" : `о ${formatLocalTime(at)}`} · {locationName}
      </h2>
      {satellites.length > 0 && (
        <div className={styles.tools}>
          <label className={styles.minEl}>
            Висота від
            <select value={minEl} onChange={(e) => onMinEl(Number(e.target.value))}>
              {HORIZON_MIN_ELEVATIONS.map((v) => (
                <option key={v} value={v}>
                  {v}°
                </option>
              ))}
            </select>
          </label>
          <span className={styles.count} role="status">
            {rows.length} з {sky.length}
          </span>
        </div>
      )}
      {satellites.length === 0 && <p className={styles.note}>Таблиця з'явиться разом з орбітальними даними.</p>}
      {satellites.length > 0 && sky.length === 0 && (
        <p className={styles.note}>Над горизонтом немає об'єктів із вибірки. Перемістіть повзунок часу.</p>
      )}
      {sky.length > 0 && rows.length === 0 && (
        <p className={styles.note}>
          За цими фільтрами нічого немає.{" "}
          {filtered && (
            <button type="button" className={styles.reset} onClick={onReset}>
              Скинути фільтри
            </button>
          )}
        </p>
      )}
      {rows.length > 0 && (
        <div className={styles.tableBox}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th scope="col">Об'єкт</th>
                <th scope="col">NORAD</th>
                <th scope="col">Висота</th>
                <th scope="col" title="Елевація — кут над горизонтом">
                  Ел.
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.noradId} className={row.noradId === selectedId ? styles.selected : undefined}>
                  <td>
                    <button
                      type="button"
                      className={styles.pick}
                      aria-pressed={row.noradId === selectedId}
                      onClick={() => onSelect(row.noradId)}
                    >
                      {row.name}
                    </button>
                  </td>
                  <td>{row.noradId}</td>
                  <td>{Math.round(row.altKm)} км</td>
                  <td>{Math.round(row.elDeg)}°</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
