import { useState } from "react";
import { useDownloadClubReport } from "../../api/clubs";
import { isReportMonth, MAX_REPORT_MONTH, MIN_REPORT_MONTH } from "../../lib/reportMonth";
import { kyivMonth } from "../../lib/time";
import styles from "./clubs.module.css";
import { ErrorText } from "./states";

export function ClubReport({ clubId }: { clubId: number }) {
  const [month, setMonth] = useState(() => kyivMonth(new Date()));
  const download = useDownloadClubReport(clubId);
  const valid = isReportMonth(month);

  return (
    <section className={styles.section}>
      <h2 className={`label ${styles.heading}`}>Звіт за місяць</h2>
      <div className={styles.row} style={{ marginTop: "var(--sp-14)" }}>
        <label className={styles.field}>
          Місяць
          <input
            type="month"
            min={MIN_REPORT_MONTH}
            max={MAX_REPORT_MONTH}
            aria-invalid={month !== "" && !valid}
            className={`${styles.control} mono`}
            value={month}
            onChange={(e) => setMonth(e.target.value)}
          />
        </label>
        <button
          type="button"
          className={styles.primary}
          disabled={!valid || download.isPending}
          onClick={() => download.mutate(month)}
        >
          {download.isPending ? "Формування…" : "Завантажити XLSX"}
        </button>
      </div>
      <p className={styles.hint}>Події, відвідуваність і бронювання обладнання за обраний місяць.</p>
      {month !== "" && !valid && (
        <p className={styles.hint} role="alert">
          Оберіть місяць з 2000 по 2100 рік.
        </p>
      )}
      <ErrorText error={download.error} />
    </section>
  );
}
