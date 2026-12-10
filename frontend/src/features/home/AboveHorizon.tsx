import { useMemo } from "react";
import type { Observer } from "../../lib/lookAngles";
import { aboveHorizon, type TrackedSatellite } from "../../lib/orbit";
import { formatLocalTime } from "../../lib/time";
import styles from "./SidePanel.module.css";

type Props = {
  satellites: TrackedSatellite[];
  observer: Observer;
  locationName: string;
  at: Date;
  isLive: boolean;
  selectedId: number | null;
  onSelect: (noradId: number) => void;
};

/** Objects above the horizon at the shown moment; also the keyboard way to pick a satellite. */
export function AboveHorizon({ satellites, observer, locationName, at, isLive, selectedId, onSelect }: Props) {
  const time = at.getTime();
  const rows = useMemo(() => aboveHorizon(satellites, observer, new Date(time)), [satellites, observer, time]);

  return (
    <section className={styles.section} aria-labelledby="above-horizon">
      <h2 id="above-horizon" className="label">
        Над горизонтом {isLive ? "зараз" : `о ${formatLocalTime(at)}`} · {locationName}
        {satellites.length > 0 && <span className="mono"> · {rows.length}</span>}
      </h2>
      {satellites.length === 0 && <p className={styles.note}>Таблиця з'явиться разом з орбітальними даними.</p>}
      {satellites.length > 0 && rows.length === 0 && (
        <p className={styles.note}>Над горизонтом немає об'єктів із вибірки. Перемістіть повзунок часу.</p>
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
