import { useAccuracy } from "../api/meta";
import { formatError, requirementShare } from "../lib/accuracy";
import styles from "./AccuracyPage.module.css";

const DATE = new Intl.DateTimeFormat("uk-UA", { dateStyle: "long", timeZone: "Europe/Kyiv" });

export function AccuracyPage() {
  const { data, isPending, isError } = useAccuracy();

  return (
    <div className={styles.page}>
      <div className={styles.head}>
        <h1 className={styles.title}>Точність розрахунків</h1>
        <p className={styles.hint}>
          Власна математика (формули F1–F12) проти бібліотеки Skyfield на випадкових вибірках. Дані згенеровано
          заздалегідь; сторінка не викликає Skyfield.
        </p>
      </div>

      {isPending && <p className={styles.empty}>Завантаження…</p>}
      {isError && <p className={styles.error}>Не вдалося завантажити дані про точність.</p>}

      {data && (
        <>
          <div className={styles.scroll}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Перевірка</th>
                  <th>Формули</th>
                  <th className={styles.num}>Вимога</th>
                  <th className={styles.num}>Max</th>
                  <th className={styles.num}>Середня</th>
                  <th className={styles.num}>N</th>
                  <th className={styles.stripCol}>Max / вимога</th>
                </tr>
              </thead>
              <tbody>
                {data.checks.map((c) => {
                  const share = requirementShare(c.max, c.requirement);
                  return (
                    <tr key={c.id}>
                      <td>{c.name}</td>
                      <td className={styles.formulas}>{c.formulas}</td>
                      <td className={styles.num}>
                        &lt; {formatError(c.requirement)} {c.unit}
                      </td>
                      <td className={styles.num}>
                        {formatError(c.max)} {c.unit}
                      </td>
                      <td className={styles.num}>
                        {formatError(c.mean)} {c.unit}
                      </td>
                      <td className={styles.num}>{c.n}</td>
                      <td>
                        <div
                          className={styles.track}
                          role="img"
                          aria-label={`${(share * 100).toPrecision(2)} % від вимоги`}
                        >
                          <span className={styles.fill} style={{ width: `${Math.min(share, 1) * 100}%` }} />
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className={styles.foot}>
            Еталон: Skyfield {data.skyfield_version}, {data.reference}. Згенеровано {DATE.format(new Date(data.generated_at))}.
            Освітленість: частка моментів, де висновок «у тіні / на світлі» розійшовся з еталоном (вимога — не більше 1 %).
            Прольоти: помилка кожної з трьох подій (схід, кульмінація, захід) у 4 містах за 7 діб. Смужка: заповнена
            частина — частка вимоги, яку займає найгірший випадок.
          </p>
        </>
      )}
    </div>
  );
}
