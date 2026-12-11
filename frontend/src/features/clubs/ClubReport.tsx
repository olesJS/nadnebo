import { useState } from "react";
import { useDownloadClubReport } from "../../api/clubs";
import { kyivMonth } from "../../lib/time";
import styles from "./clubs.module.css";
import { ErrorText } from "./states";

export function ClubReport({ clubId }: { clubId: number }) {
  const [month, setMonth] = useState(() => kyivMonth(new Date()));
  const download = useDownloadClubReport(clubId);

  return (
    <section className={styles.section}>
      <h2 className={`label ${styles.heading}`}>Звіт за місяць</h2>
      <div className={styles.row} style={{ marginTop: "var(--sp-14)" }}>
        <label className={styles.field}>
          Місяць
          <input
            type="month"
            className={`${styles.control} mono`}
            value={month}
            onChange={(e) => setMonth(e.target.value)}
          />
        </label>
        <button
          type="button"
          className={styles.primary}
          disabled={!month || download.isPending}
          onClick={() => download.mutate(month)}
        >
          {download.isPending ? "Формування…" : "Завантажити XLSX"}
        </button>
      </div>
      <p className={styles.hint}>Події, відвідуваність і бронювання обладнання за обраний місяць.</p>
      <ErrorText error={download.error} />
    </section>
  );
}
