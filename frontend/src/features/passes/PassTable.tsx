import type { Pass } from "../../api/passes";
import { formatAzimuth, formatMagnitude } from "../../lib/format";
import { formatLocalDate, formatLocalTimeSeconds } from "../../lib/time";
import styles from "./PassTable.module.css";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

type Props = {
  passes: Pass[];
  selectedId: number | undefined;
  onSelect: (id: number) => void;
};

/** Visible passes (SPEC §3 М2). Time and azimuths describe the visible part, in Kyiv time. */
export function PassTable({ passes, selectedId, onSelect }: Props) {
  return (
    <ScrollRegion className={styles.scroll} label="Видимі прольоти">
      <table className={styles.table}>
        <thead>
          <tr>
            <th scope="col">Дата, поява</th>
            <th scope="col">Об'єкт</th>
            <th scope="col">Макс. ел.</th>
            <th scope="col">Звідки</th>
            <th scope="col">Куди</th>
            <th scope="col" className={styles.right}>
              mag
            </th>
            <th scope="col" aria-label="Календар" />
          </tr>
        </thead>
        <tbody>
          {passes.map((p) => {
            const start = new Date(p.vis_start_at);
            const selected = p.id === selectedId;
            return (
              <tr
                key={p.id}
                className={selected ? styles.selected : undefined}
                onClick={() => onSelect(p.id)}
              >
                <td>
                  {/* The button makes the row reachable from the keyboard; the click bubbles up. */}
                  <button
                    type="button"
                    className={styles.pick}
                    aria-current={selected || undefined}
                  >
                    {formatLocalDate(start)}{" "}
                    <span className={styles.time}>
                      {formatLocalTimeSeconds(start)}
                    </span>
                  </button>
                </td>
                <td className={styles.name}>
                  {p.name} <span className={styles.muted}>{p.norad_id}</span>
                </td>
                <td>{Math.round(p.max_el)}°</td>
                <td>{formatAzimuth(p.vis_start_az)}</td>
                <td>{formatAzimuth(p.vis_end_az)}</td>
                <td className={styles.right}>
                  {p.min_magnitude === null ? (
                    <span className={styles.muted}>яскравість невідома</span>
                  ) : (
                    formatMagnitude(p.min_magnitude).replace(" mag", "")
                  )}
                </td>
                <td>
                  <a
                    className={styles.calendar}
                    href={`/api/v1/passes/${p.id}.ics`}
                    download
                    onClick={(e) => e.stopPropagation()}
                    aria-label={`У календар: проліт ${p.name}`}
                  >
                    У календар
                  </a>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </ScrollRegion>
  );
}
