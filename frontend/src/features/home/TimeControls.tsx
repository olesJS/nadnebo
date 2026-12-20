import { formatLocalTime, formatUtcTime } from "../../lib/time";
import styles from "./TimeControls.module.css";
import { SLIDER_LIMIT_MIN, type SimClock } from "./useSimClock";

const hours = new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 1, signDisplay: "always" });

/** Play/pause, "back to now" and the ±12 h time slider under the globe. */
export function TimeControls({ clock }: { clock: SimClock }) {
  const { now, offsetMin, playing } = clock;
  const shift = offsetMin === 0 ? (playing ? "зараз" : "пауза") : `${hours.format(offsetMin / 60)} год`;

  return (
    <div className={styles.controls}>
      <button type="button" className={styles.play} onClick={clock.togglePlay}>
        {playing ? "Пауза" : "Відтворити"}
      </button>
      <button
        type="button"
        className={styles.play}
        onClick={clock.goLive}
        disabled={clock.isLive}
        title="Повернутися до поточного часу"
      >
        Зараз
      </button>
      <label className={styles.scrub}>
        <span className={styles.edge}>−12 год</span>
        <input
          type="range"
          className={styles.range}
          min={-SLIDER_LIMIT_MIN}
          max={SLIDER_LIMIT_MIN}
          step={5}
          value={offsetMin}
          onChange={(event) => clock.setOffsetMin(Number(event.target.value))}
          aria-label="Зсув часу"
          aria-valuetext={`${shift}, ${formatLocalTime(now)}`}
        />
        <span className={styles.edge}>+12 год</span>
      </label>
      <span className={styles.time}>
        {shift} · {formatLocalTime(now)} <span className={styles.edge}>/ {formatUtcTime(now)} UTC</span>
      </span>
    </div>
  );
}
