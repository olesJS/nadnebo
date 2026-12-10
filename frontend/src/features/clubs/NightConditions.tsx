import { useState } from "react";
import { Link } from "react-router";
import { useMe } from "../../api/auth";
import type { ClubEvent } from "../../api/clubs";
import { usePointNight } from "../../api/night";
import { usePointPasses } from "../../api/passes";
import { eveningOf, formatShare, moonNote, passDuring } from "../../lib/night";
import { formatLocalTime, toKyivInput } from "../../lib/time";
import { loginPath } from "../auth/redirect";
import styles from "./clubs.module.css";
import { ErrorText, Skeleton } from "./states";

const ISS = 25544;
const PASS_HORIZON_MS = 7 * 86_400_000; // F1: passes are not predicted further

function IssFact({ event }: { event: ClubEvent }) {
  const passes = usePointPasses(event.lat, event.lon);
  const [openedAt] = useState(() => Date.now());
  if (Date.parse(event.starts_at) > openedAt + PASS_HORIZON_MS) return <>ще немає прогнозу</>;
  if (passes.isError) return <>не вдалося отримати</>;
  if (!passes.data) return <>…</>;
  const pass = passDuring(passes.data, ISS, event.starts_at, event.ends_at);
  if (!pass) return <>не видно під час події</>;
  return (
    <>
      {formatLocalTime(new Date(pass.vis_start_at))} · {Math.round(pass.max_el)}°
    </>
  );
}

function Facts({ event, userId }: { event: ClubEvent; userId: number }) {
  const evening = eveningOf(toKyivInput(new Date(event.starts_at)));
  const night = usePointNight(userId, event.lat, event.lon, evening);
  if (night.isError) return <ErrorText error={night.error} />;
  if (!night.data) return <Skeleton />;

  const { q, mean_cloud_eff: cloud, moon_fraction: fraction, moonrise, moonset, bortle } = night.data;
  const moon = moonNote(moonrise, moonset, event.starts_at);
  const moonText = [
    fraction === null ? null : formatShare(fraction),
    moon && (moon.at ? `${moon.text} ${formatLocalTime(new Date(moon.at))}` : moon.text),
  ]
    .filter(Boolean)
    .join(", ");

  return (
    <>
      <dl className={`${styles.facts} mono`}>
        <div>
          <dt>індекс ночі</dt>
          <dd>{q === null ? "—" : `${Math.round(q)} / 100`}</dd>
        </div>
        <div>
          <dt>хмарність</dt>
          <dd>{cloud === null ? "—" : `${Math.round(cloud)} %`}</dd>
        </div>
        <div>
          <dt>Місяць</dt>
          <dd>{moonText || "—"}</dd>
        </div>
        <div>
          <dt>МКС</dt>
          <dd>
            <IssFact event={event} />
          </dd>
        </div>
      </dl>
      <p className={styles.text}>
        {q === null && "Прогноз погоди з'являється за 7 діб до події. "}
        Індекс розраховано для засвічення Bortle {bortle}.
      </p>
    </>
  );
}

/** "Умови цієї ночі" of an upcoming event, at the event's own coordinates. */
export function NightConditions({ event }: { event: ClubEvent }) {
  const me = useMe();
  return (
    <section className={styles.conditions}>
      <div className="label">Умови цієї ночі</div>
      {me.data === null && (
        <p className={styles.text}>
          <Link to={loginPath(`/events/${event.id}`)}>Увійдіть</Link>, щоб побачити прогноз на цю ніч.
        </p>
      )}
      {me.data && <Facts event={event} userId={me.data.id} />}
    </section>
  );
}
