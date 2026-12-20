import { Link } from "react-router";
import { usePassTrack, usePointPasses, type Pass, type TrackPoint } from "../../api/passes";
import { directionPhrase, formatAzimuth, formatDuration, formatMagnitude } from "../../lib/format";
import { ISS_NORAD_ID } from "../../lib/orbit";
import { formatLocalDay, formatLocalTime, formatLocalTimeSeconds } from "../../lib/time";
import styles from "./SidePanel.module.css";

type Props = { lat: number; lon: number; locationName: string; now: Date };

const SAME_MOMENT_MS = 60_000;

/** Earliest pass that is still visible after `now`; the ISS wins over objects flying with it.
 * Objects of unknown brightness are skipped: they are usually too faint to see. */
function nextVisible(passes: Pass[], now: Date): Pass | undefined {
  const upcoming = passes
    .filter((p) => p.min_magnitude !== null && Date.parse(p.vis_end_at) > now.getTime())
    .sort((a, b) => Date.parse(a.vis_start_at) - Date.parse(b.vis_start_at));
  const first = upcoming[0];
  if (!first) return undefined;
  const iss = upcoming.find((p) => p.norad_id === ISS_NORAD_ID);
  const together = iss && Date.parse(iss.vis_start_at) - Date.parse(first.vis_start_at) < SAME_MOMENT_MS;
  return together ? iss : first;
}

/** Azimuth of the track sample closest to `at`: where to look when the satellite (dis)appears. */
function azimuthAt(track: TrackPoint[] | undefined, at: string): number | undefined {
  const t = Date.parse(at);
  return track?.reduce((best, p) => (Math.abs(Date.parse(p.t) - t) < Math.abs(Date.parse(best.t) - t) ? p : best)).az;
}

/** Countdown to the nearest visible pass (SPEC §3 М1). It follows real time, not the slider. */
export function NextPass({ lat, lon, locationName, now }: Props) {
  const passes = usePointPasses(lat, lon);
  const pass = passes.data && nextVisible(passes.data, now);
  const track = usePassTrack(pass?.id);

  return (
    <section className={styles.section} aria-labelledby="next-pass">
      <h2 id="next-pass" className="label">
        Наступний видимий проліт · {locationName}
      </h2>
      {passes.isPending && <Skeleton text="Розраховуємо прольоти…" />}
      {passes.isError && !passes.data && (
        <p className={styles.error}>Не вдалося отримати прольоти. Оновіть сторінку трохи згодом.</p>
      )}
      {passes.data && !pass && (
        <p className={styles.note}>
          На найближчі 7 діб видимих прольотів немає. <Link to="/passes">Інша локація</Link>
        </p>
      )}
      {pass && <PassDetails pass={pass} track={track.data} now={now} />}
    </section>
  );
}

function PassDetails({ pass, track, now }: { pass: Pass; track: TrackPoint[] | undefined; now: Date }) {
  const start = new Date(pass.vis_start_at);
  const end = new Date(pass.vis_end_at);
  const ongoing = now >= start;
  const startAz = azimuthAt(track, pass.vis_start_at);
  const endAz = azimuthAt(track, pass.vis_end_at);
  const name = pass.norad_id === ISS_NORAD_ID ? "МКС" : pass.name;
  const withAzimuth = (at: Date, az: number | undefined) =>
    az === undefined ? formatLocalTimeSeconds(at) : `${formatLocalTimeSeconds(at)} · ${formatAzimuth(az)}`;

  return (
    <>
      <p className={styles.countdown}>
        {ongoing ? `T+${formatDuration(now.getTime() - start.getTime())}` : `T−${formatDuration(start.getTime() - now.getTime())}`}
      </p>
      <p className={styles.summary}>
        {ongoing
          ? `${name} — видно зараз, до ${formatLocalTime(end)}`
          : `${name} — ${formatLocalDay(start, now)} о ${formatLocalTime(start)}` +
            (startAz === undefined ? "" : `, з'явиться ${directionPhrase(startAz)}`)}
      </p>
      <dl className={styles.facts}>
        <Fact label="Поява" value={withAzimuth(start, startAz)} />
        <Fact label="Кульмінація" value={`${formatLocalTimeSeconds(new Date(pass.culm_at))} · ${Math.round(pass.max_el)}°`} />
        <Fact label="Зникнення" value={withAzimuth(end, endAz)} />
        <Fact label="Яскравість" value={formatMagnitude(pass.min_magnitude)} />
      </dl>
      <Link to="/passes" className={styles.link}>
        Куди дивитися →
      </Link>
    </>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.fact}>
      <dt className={styles.factLabel}>{label.toLowerCase()}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function Skeleton({ text }: { text: string }) {
  return (
    <div className={styles.skeleton} role="status" aria-label={text}>
      <span />
      <span />
      <span />
    </div>
  );
}
