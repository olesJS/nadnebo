import { useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { usePassTrack, usePointPasses } from "../api/passes";
import { SkyDome } from "../components/SkyDome/SkyDome";
import { DEMO_LOCATION } from "../lib/demoLocation";
import { formatLocalDay, formatLocalTime } from "../lib/time";
import styles from "./PassesPage.module.css";

// Until the pass table (T18) the page shows the dome for the next visible pass over the demo
// location. `?at=2026-12-15T20:00:00Z` shows the sky alone for a fixed UTC moment.
function parseAt(value: string | null): Date | null {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function PassesPage() {
  const [params] = useSearchParams();
  const fixedAt = useMemo(() => parseAt(params.get("at")), [params]);
  const [now] = useState(() => new Date());
  const passes = usePointPasses(DEMO_LOCATION.lat, DEMO_LOCATION.lon);
  const next = fixedAt ? undefined : passes.data?.find((p) => Date.parse(p.vis_end_at) > now.getTime());
  const track = usePassTrack(next?.id);

  const culm = useMemo(() => (next ? new Date(next.culm_at) : null), [next]);
  const visible = useMemo(
    () => (next ? { from: new Date(next.vis_start_at), to: new Date(next.vis_end_at) } : null),
    [next],
  );

  return (
    <section className={styles.page} aria-labelledby="passes-title">
      <div className={styles.head}>
        <h1 id="passes-title" className={styles.title}>
          Купол неба
        </h1>
        <p className={styles.meta}>
          {fixedAt
            ? "Небо на заданий момент"
            : next
              ? `Найближчий видимий проліт: ${next.name}, ${formatLocalDay(new Date(next.vis_start_at), now)} о ${formatLocalTime(new Date(next.vis_start_at))}`
              : ""}
        </p>
      </div>
      <div className={styles.body}>
        {fixedAt && <SkyDome lat={DEMO_LOCATION.lat} lon={DEMO_LOCATION.lon} locationName={DEMO_LOCATION.name} at={fixedAt} />}
        {!fixedAt && passes.isPending && (
          <div className={styles.skeleton} role="status" aria-label="Пошук прольотів">
            <span />
            <span />
          </div>
        )}
        {!fixedAt && passes.isError && (
          <p className={styles.error}>Не вдалося отримати прольоти. Перевірте, що бекенд запущено, і оновіть сторінку.</p>
        )}
        {!fixedAt && passes.isSuccess && !next && (
          <p className={styles.empty}>Видимих прольотів над локацією {DEMO_LOCATION.name} у найближчі 7 днів немає.</p>
        )}
        {next && culm && visible && (
          <SkyDome
            lat={DEMO_LOCATION.lat}
            lon={DEMO_LOCATION.lon}
            locationName={DEMO_LOCATION.name}
            at={culm}
            track={track.data}
            visibleFrom={visible.from}
            visibleTo={visible.to}
          />
        )}
        {track.isError && <p className={styles.error}>Не вдалося отримати траєкторію прольоту.</p>}
      </div>
    </section>
  );
}
