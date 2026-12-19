import type { NightHour } from "../../api/night";
import { formatLocalTime } from "../../lib/time";
import styles from "./CloudStrips.module.css";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

const LABEL_W = 96;
const CELL_W = 40;
const GAP = 2;
const AXIS_H = 20;
const STRIP_H = 32;
const VALUE_H = 18;
const ROW_H = STRIP_H + VALUE_H + 8;

const ROWS = [
  { key: "cloud_eff", label: "Ефективна" },
  { key: "cloud_low", label: "Низькі" },
  { key: "cloud_mid", label: "Середні" },
  { key: "cloud_high", label: "Високі" },
] as const;

/** Hourly cloud cover of the dark time: the taller the fill, the more of the sky is covered. */
export function CloudStrips({ hours, highWeight }: { hours: NightHour[]; highWeight: number }) {
  const width = LABEL_W + hours.length * CELL_W;
  const height = AXIS_H + ROWS.length * ROW_H;

  return (
    <figure className={styles.figure}>
      <figcaption className={styles.caption}>
        Хмарність у темний час, % неба. Година — київська. Ефективна — найбільше з низьких, середніх і{" "}
        {highWeight.toLocaleString("uk-UA")} × високих.
      </figcaption>
      <ScrollRegion className={styles.scroll} label="Хмарність по годинах">
        <svg width={width} height={height} role="img" aria-label="Погодинна хмарність темного часу">
          {hours.map((h, i) => (
            <text key={h.at} className={styles.axis} x={LABEL_W + i * CELL_W + CELL_W / 2} y={12}>
              {formatLocalTime(new Date(h.at))}
            </text>
          ))}
          {ROWS.map((row, r) => {
            const top = AXIS_H + r * ROW_H;
            return (
              <g key={row.key}>
                <text className={styles.label} x={0} y={top + STRIP_H / 2 + 4}>
                  {row.label}
                </text>
                {hours.map((h, i) => {
                  const percent = h[row.key];
                  const x = LABEL_W + i * CELL_W;
                  const fill = ((percent ?? 0) / 100) * STRIP_H;
                  return (
                    <g key={h.at}>
                      <title>
                        {formatLocalTime(new Date(h.at))} · {row.label}:{" "}
                        {percent === null ? "немає прогнозу" : `${Math.round(percent)} %`}
                      </title>
                      <rect className={styles.track} x={x} y={top} width={CELL_W - GAP} height={STRIP_H} />
                      <rect
                        className={styles.fill}
                        x={x}
                        y={top + STRIP_H - fill}
                        width={CELL_W - GAP}
                        height={fill}
                      />
                      <text className={styles.value} x={x + (CELL_W - GAP) / 2} y={top + STRIP_H + VALUE_H - 4}>
                        {percent === null ? "—" : Math.round(percent)}
                      </text>
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>
      </ScrollRegion>
    </figure>
  );
}
