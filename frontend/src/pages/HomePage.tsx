import { useCallback, useMemo, useState } from "react";
import { useCurrentElements } from "../api/catalog";
import { useSubsolarPoint } from "../api/sky";
import { Globe, type GlobeLocation } from "../components/Globe/Globe";
import { SatelliteCard } from "../components/SatelliteCard/SatelliteCard";
import { trackedSatellites } from "../lib/orbit";
import styles from "./HomePage.module.css";

// Saved locations arrive with T18; until then the marker shows a fixed demo point.
const DEMO_LOCATION: GlobeLocation = { name: "Львів", lat: 49.84, lon: 24.03 };

export function HomePage() {
  const sun = useSubsolarPoint();
  const elements = useCurrentElements();
  const satellites = useMemo(() => trackedSatellites(elements.data ?? []), [elements.data]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const selected = satellites.find((s) => s.noradId === selectedId);
  const closeCard = useCallback(() => setSelectedId(null), []);

  return (
    <section className={styles.page}>
      <div className="label">Небо зараз</div>
      <div className={styles.globe}>
        <Globe
          sun={sun.data}
          location={DEMO_LOCATION}
          satellites={satellites}
          selectedId={selectedId}
          onSelect={setSelectedId}
        />
        {selected && <SatelliteCard key={selected.noradId} satellite={selected} onClose={closeCard} />}
      </div>
      <p className={styles.status} role="status">
        {elements.isPending && "Завантаження орбітальних даних…"}
        {elements.isSuccess && satellites.length === 0 && "Орбітальних даних ще немає: запустіть імпорт CelesTrak."}
        {satellites.length > 0 && (
          <>
            Супутників на глобусі: <span className="mono">{satellites.length}</span>. Натисніть на точку, щоб побачити
            деталі.
          </>
        )}
      </p>
      {elements.isError && (
        <p className={styles.error}>Не вдалося отримати орбітальні дані: супутники не показано. Оновіть сторінку.</p>
      )}
      {sun.isError && <p className={styles.error}>Не вдалося отримати положення Сонця: межу дня й ночі не показано.</p>}
    </section>
  );
}
