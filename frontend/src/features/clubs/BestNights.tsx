import { useState } from "react";
import { useSuggestedNights, type SuggestedNight } from "../../api/clubs";
import { suggestQuery, type SuggestForm } from "../../lib/events";
import { nightShortDate, nightWeekday } from "../../lib/night";
import { formatLocalTime, toKyivInput } from "../../lib/time";
import styles from "./clubs.module.css";
import { ErrorText, Skeleton } from "./states";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

type Props = {
  clubId: number;
  form: SuggestForm;
  onPick: (night: SuggestedNight) => void;
};

/** "Найкращі ночі" (F15): ranked on request, because the first calculation of a place is slow. */
export function BestNights({ clubId, form, onPick }: Props) {
  const [query, setQuery] = useState<string>();
  const current = suggestQuery(form, toKyivInput(new Date()).slice(0, 10));
  const nights = useSuggestedNights(clubId, query);

  return (
    <div className={styles.wide}>
      <div className={styles.row}>
        <span className="label">Найкращі ночі</span>
        <button type="button" className={styles.button} disabled={current === null} onClick={() => setQuery(current ?? undefined)}>
          Підібрати
        </button>
        <span className={styles.hint}>
          {current === null
            ? "Вкажіть координати місця."
            : "7 найближчих ночей для цих координат; без годин у формі — 20:00–23:00."}
        </span>
      </div>
      {query !== undefined && nights.isPending && <Skeleton />}
      <ErrorText error={nights.error} />
      {nights.data?.length === 0 && <p className={styles.empty}>Для цих ночей ще немає прогнозу. Спробуйте пізніше.</p>}
      {nights.data && nights.data.length > 0 && (
<ScrollRegion className={styles.scroll} label="Найкращі ночі">
  <table className={styles.table}>
            <thead>
              <tr>
                <th>Ніч</th>
                <th>Години</th>
                <th className={styles.num}>Індекс ночі</th>
                <th className={styles.num}>Яскраві прольоти</th>
                <th className={styles.num}>Бал</th>
                <th className={styles.action} />
              </tr>
            </thead>
            <tbody>
              {nights.data.map((night) => {
                const start = new Date(night.starts_at);
                const chosen = form.startsAt === toKyivInput(start);
                return (
                  <tr key={night.date}>
                    <td className="mono">
                      {nightWeekday(night.date)} {nightShortDate(night.date)}
                    </td>
                    <td className="mono">
                      {formatLocalTime(start)}–{formatLocalTime(new Date(night.ends_at))}
                    </td>
                    <td className={styles.num}>{Math.round(night.q)}</td>
                    <td className={styles.num}>{night.bright_passes}</td>
                    <td className={styles.num}>{Math.round(night.score)}</td>
                    <td className={styles.action}>
                      <button type="button" className={styles.button} aria-pressed={chosen} onClick={() => onPick(night)}>
                        {chosen ? "Обрано" : "Обрати"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
</ScrollRegion>
      )}
    </div>
  );
}
