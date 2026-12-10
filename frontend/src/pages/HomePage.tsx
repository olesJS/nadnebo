import { useCallback, useMemo, useState } from "react";
import { useCurrentElements } from "../api/catalog";
import { useSubsolarPoint } from "../api/sky";
import { Globe } from "../components/Globe/Globe";
import { SatelliteCard } from "../components/SatelliteCard/SatelliteCard";
import { AboveHorizon } from "../features/home/AboveHorizon";
import { NextPass } from "../features/home/NextPass";
import { TimeControls } from "../features/home/TimeControls";
import { useSimClock } from "../features/home/useSimClock";
import { useActiveLocation } from "../features/locations/useActiveLocation";
import { trackedSatellites } from "../lib/orbit";
import { formatUtcStamp } from "../lib/time";
import styles from "./HomePage.module.css";

export function HomePage() {
  const clock = useSimClock();
  const { location, ready } = useActiveLocation();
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
            location={ready ? location : null}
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
        {ready && <NextPass lat={location.lat} lon={location.lon} locationName={location.name} now={clock.realNow} />}
        <AboveHorizon
          satellites={satellites}
          observer={location}
          locationName={location.name}
          at={clock.now}
          isLive={clock.isLive}
          selectedId={selectedId}
          onSelect={setSelectedId}
        />
      </div>
    </div>
  );
}
