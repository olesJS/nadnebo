import { useState } from "react";
import { Link } from "react-router";
import { useNightScores } from "../api/night";
import { LocationBar } from "../features/locations/LocationBar";
import { useActiveLocation } from "../features/locations/useActiveLocation";
import { NightCalendar } from "../features/night/NightCalendar";
import { NightDetails } from "../features/night/NightDetails";
import { bestNightDate } from "../lib/night";
import styles from "./NightPage.module.css";

export function NightPage() {
  const active = useActiveLocation();
  // The index needs the light pollution class, so it exists only for saved locations.
  const location = active.saved.find((x) => x.id === active.location.id);
  const scores = useNightScores(location);
  const [picked, setPicked] = useState<string>();

  const nights = scores.data?.nights;
  // Tonight until another night is picked; also when the picked one has passed.
  const night = nights?.find((x) => x.date === picked) ?? nights?.[0];
  const loading = !active.ready || (location !== undefined && scores.isPending);

  return (
    <div className={styles.page}>
      {active.signedIn && <LocationBar active={active} submitLabel="Вибрати точку" />}
      <div className={styles.head}>
        <h1 className={styles.title}>Якість ночі · 7 ночей</h1>
        <p className={styles.hint}>
          Індекс враховує лише години астрономічної темряви (Сонце нижче −18°): хмари, Місяць, світлове забруднення і
          тривалість темряви.
        </p>
      </div>

      {loading && (
        <div className={styles.skeleton} role="status" aria-label="Розрахунок індексу ночі">
          <span />
          <span />
          <span />
        </div>
      )}
      {active.ready && !active.signedIn && (
        <p className={styles.empty}>
          Індекс рахується для збережених локацій. <Link to="/login?next=/night">Увійдіть</Link>, щоб додати свою.
        </p>
      )}
      {active.ready && active.signedIn && !active.savedFailed && !location && (
        <p className={styles.empty}>
          Щоб побачити індекс, збережіть локацію з класом Бортля кнопкою «Зберегти як локацію».
        </p>
      )}
      {scores.isError && !scores.data && (
        <p className={styles.error}>Не вдалося отримати індекс ночі. Перевірте, що бекенд запущено, і оновіть сторінку.</p>
      )}
      {nights && night && (
        <>
          <NightCalendar nights={nights} selected={night.date} best={bestNightDate(nights)} onSelect={setPicked} />
          <NightDetails night={night} coefficients={scores.data!.coefficients} />
        </>
      )}
    </div>
  );
}
