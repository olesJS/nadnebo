import { useCallback, useMemo, useState } from "react";
import { useCurrentElements } from "../api/catalog";
import { useSubsolarPoint } from "../api/sky";
import { Globe, type GlobeLocation } from "../components/Globe/Globe";
import { SatelliteCard } from "../components/SatelliteCard/SatelliteCard";
import { AboveHorizon } from "../features/home/AboveHorizon";
import { NextPass } from "../features/home/NextPass";
import { TimeControls } from "../features/home/TimeControls";
import { useSimClock } from "../features/home/useSimClock";
import { trackedSatellites } from "../lib/orbit";
import { formatUtcStamp } from "../lib/time";
import styles from "./HomePage.module.css";

// Saved locations arrive with T18; until then the page uses a fixed demo point.
const DEMO_LOCATION: GlobeLocation = { name: "Львів", lat: 49.84, lon: 24.03 };

export function HomePage() {
  const clock = useSimClock();
  // While the clock runs at real time the server's "now" is used; otherwise the minute shown.
  const sunAt = clock.isLive ? undefined : new Date(Math.floor(clock.now.getTime() / 60_000) * 60_000);
  const sun = useSubsolarPoint(sunAt);
  const elements = useCurrentElements();
  const satellites = useMemo(() => trackedSatellites(elements.data ?? []), [elements.data]);
  const newestEpoch = useMemo(
    () => satellites.reduce<Date | null>((max, s) => (max && max > s.epoch ? max : s.epoch), null),
    [satellites],
  );
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const selected = satellites.find((s) => s.noradId === selectedId);
  const closeCard = useCallback(() => setSelectedId(null), []);

  // The night index block (SPEC §3 М1) joins the side column with `/night-scores` (module 6).
  return (
    <div className={styles.page}>
      <section className={styles.globeColumn} aria-labelledby="orbit-title">
        <div className={styles.head}>
          <h1 id="orbit-title" className={styles.title}>
            Орбітальна обстановка
          </h1>
          {newestEpoch && (
            <div className={styles.meta}>
              <span className={styles.muted}>об'єктів у вибірці</span> {satellites.length} ·{" "}
              <span className={styles.muted}>дані CelesTrak, епоха</span> {formatUtcStamp(newestEpoch)}
            </div>
          )}
        </div>
        <div className={styles.globe}>
          <Globe
            sun={sun.data}
            location={DEMO_LOCATION}
            satellites={satellites}
            selectedId={selectedId}
            getTime={clock.getTime}
            onSelect={setSelectedId}
          />
          {selected && (
            <SatelliteCard key={selected.noradId} satellite={selected} at={clock.now} onClose={closeCard} />
          )}
        </div>
        <TimeControls clock={clock} />
        <p className={styles.note} role="status">
          {elements.isPending && "Завантаження орбітальних даних…"}
          {elements.isSuccess && satellites.length === 0 && "Орбітальних даних ще немає: запустіть імпорт CelesTrak."}
          {satellites.length > 0 && "Натисніть на точку, щоб побачити деталі супутника."}
        </p>
        {elements.isError && (
          <p className={styles.error}>Не вдалося отримати орбітальні дані: супутники не показано. Оновіть сторінку.</p>
        )}
        {sun.isError && <p className={styles.error}>Не вдалося отримати положення Сонця: межу дня й ночі не показано.</p>}
      </section>

      <div className={styles.side}>
        <NextPass
          lat={DEMO_LOCATION.lat}
          lon={DEMO_LOCATION.lon}
          locationName={DEMO_LOCATION.name}
          now={clock.realNow}
        />
        <AboveHorizon
          satellites={satellites}
          observer={DEMO_LOCATION}
          locationName={DEMO_LOCATION.name}
          at={clock.now}
          isLive={clock.isLive}
          selectedId={selectedId}
          onSelect={setSelectedId}
        />
      </div>
    </div>
  );
}
