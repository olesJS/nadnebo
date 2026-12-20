import { useCallback, useMemo, useState } from "react";
import { useSearchParams } from "react-router";
import { useCurrentElements } from "../api/catalog";
import { useSubsolarPoint } from "../api/sky";
import { Globe } from "../components/Globe/Globe";
import { SatelliteCard } from "../components/SatelliteCard/SatelliteCard";
import {
  applyGlobeFilter,
  isFiltered,
  NO_FILTER,
  parseGlobeFilter,
  writeGlobeFilter,
  type GlobeFilter,
} from "../lib/globeFilter";
import { AboveHorizon } from "../features/home/AboveHorizon";
import { GlobeFilters } from "../features/home/GlobeFilters";
import { NextPass } from "../features/home/NextPass";
import { TimeControls } from "../features/home/TimeControls";
import { useSimClock } from "../features/home/useSimClock";
import { useActiveLocation } from "../features/locations/useActiveLocation";
import { newestPastEpoch } from "../lib/epoch";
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
  // Freshness of the data: an epoch CelesTrak dated ahead (high orbits) is not "newer" than now.
  const [openedAt] = useState(() => new Date());
  const newestEpoch = useMemo(
    () => newestPastEpoch(satellites.map((s) => s.epoch), openedAt),
    [satellites, openedAt],
  );
  const [params, setParams] = useSearchParams();
  const filter = useMemo(() => parseGlobeFilter(params), [params]);
  const changeFilter = useCallback(
    (next: GlobeFilter) => setParams((p) => writeGlobeFilter(p, next), { replace: true }),
    [setParams],
  );
  const shown = useMemo(() => applyGlobeFilter(satellites, filter), [satellites, filter]);
  const groups = useMemo(() => [...new Set(satellites.flatMap((s) => s.groups))].sort(), [satellites]);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  // A satellite the filter hides cannot stay selected.
  const selected = shown.find((s) => s.noradId === selectedId);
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
            satellites={shown}
            selectedId={selected?.noradId ?? null}
            getTime={clock.getTime}
            onSelect={setSelectedId}
          />
          {selected && (
            <SatelliteCard key={selected.noradId} satellite={selected} at={clock.now} onClose={closeCard} />
          )}
        </div>
        <TimeControls clock={clock} />
        {satellites.length > 0 && (
          <GlobeFilters filter={filter} groups={groups} shown={shown.length} total={satellites.length} onChange={changeFilter} />
        )}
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
          shown={shown}
          minEl={filter.minEl}
          onMinEl={(minEl) => changeFilter({ ...filter, minEl })}
          filtered={isFiltered(filter) || filter.minEl > 0}
          onReset={() => changeFilter(NO_FILTER)}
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
