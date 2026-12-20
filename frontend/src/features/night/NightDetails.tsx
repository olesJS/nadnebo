import type { Night, NightScores } from "../../api/night";
import { formatShare, nightTitle } from "../../lib/night";
import { formatLocalTime, intervalZones } from "../../lib/time";
import { CloudStrips } from "./CloudStrips";
import styles from "./NightDetails.module.css";

/** Zone labels of the dark interval; the start gets its own only on the night the clocks change. */
function darkZones(start: string, end: string): { start: string; end: string } {
  const zones = intervalZones(new Date(start), new Date(end));
  return { start: zones.start && ` ${zones.start}`, end: zones.end };
}

const decimal = new Intl.NumberFormat("uk-UA", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const hours = new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 1 });

/** The factors of one night's index (F13) and its hourly cloud cover. */
export function NightDetails({ night, coefficients }: { night: Night; coefficients: NightScores["coefficients"] }) {
  const factors = [
    {
      symbol: "c",
      name: "Хмари",
      value: night.w_c,
      note:
        night.mean_cloud_eff === null
          ? "прогнозу на темний час немає"
          : `ефективна хмарність ${Math.round(night.mean_cloud_eff)} %`,
    },
    {
      symbol: "m",
      name: "Місяць",
      value: night.w_m,
      note:
        night.moon_fraction === null || night.moon_up_share === null
          ? "не враховано: не темніє"
          : `освітлено ${formatShare(night.moon_fraction)}, над горизонтом ${formatShare(night.moon_up_share)} темряви`,
    },
    { symbol: "l", name: "Засвічення", value: night.w_l, note: `клас Бортля ${night.bortle}` },
    {
      symbol: "d",
      name: "Тривалість темряви",
      value: night.w_d,
      note: `${hours.format(night.dark_hours)} год із потрібних ${hours.format(coefficients.t_ref_hours)}`,
    },
  ];

  return (
    <section aria-labelledby="night-title">
      <div className={styles.head}>
        <h2 id="night-title" className={styles.title}>
          {nightTitle(night.date)}
        </h2>
        <p className={styles.dark}>
          {night.dark_start && night.dark_end ? (
            <>
              Астрономічна темрява{" "}
              <span className={styles.num}>
                {formatLocalTime(new Date(night.dark_start))}
                {darkZones(night.dark_start, night.dark_end).start}–{formatLocalTime(new Date(night.dark_end))}
              </span>{" "}
              {darkZones(night.dark_start, night.dark_end).end}
            </>
          ) : (
            "Сонце не опускається нижче −18°: астрономічної темряви немає."
          )}
        </p>
      </div>

      <p className={styles.formula}>
        Q = 100 · w<sub>c</sub> · w<sub>m</sub> · w<sub>l</sub> · w<sub>d</sub> ={" "}
        <strong>{night.q === null ? "невідомо" : Math.round(night.q)}</strong>
      </p>

      <dl className={styles.factors}>
        {factors.map((f) => (
          <div key={f.symbol}>
            <dt>
              {f.name} · w<sub>{f.symbol}</sub>
            </dt>
            <dd>
              <span className={styles.value}>{f.value === null ? "—" : decimal.format(f.value)}</span>
              <span className={styles.bar} aria-hidden="true">
                <span style={{ width: `${(f.value ?? 0) * 100}%` }} />
              </span>
              <span className={styles.note}>{f.note}</span>
            </dd>
          </div>
        ))}
      </dl>

      {night.hours.length > 0 && (
        <>
          {night.weather_share > 0 && night.weather_share < 1 && (
            <p className={styles.partial}>
              Прогноз покриває {formatShare(night.weather_share)} темного часу, тож індекс наближений.
            </p>
          )}
          <CloudStrips hours={night.hours} highWeight={coefficients.k_h} />
        </>
      )}
    </section>
  );
}
