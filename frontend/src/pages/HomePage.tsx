import { useSubsolarPoint } from "../api/sky";
import { Globe, type GlobeLocation } from "../components/Globe/Globe";
import styles from "./HomePage.module.css";

// Saved locations arrive with T18; until then the marker shows a fixed demo point.
const DEMO_LOCATION: GlobeLocation = { name: "Львів", lat: 49.84, lon: 24.03 };

export function HomePage() {
  const sun = useSubsolarPoint();

  return (
    <section className={styles.page}>
      <div className="label">Небо зараз</div>
      <div className={styles.globe}>
        <Globe sun={sun.data} location={DEMO_LOCATION} />
      </div>
      {sun.isError && <p className={styles.error}>Не вдалося отримати положення Сонця: межу дня й ночі не показано.</p>}
    </section>
  );
}
