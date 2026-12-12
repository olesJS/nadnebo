import { useImportRuns, useRunImport, useGroups, type ImportRun } from "../../api/admin";
import { formatLocalFullDate, formatLocalTime } from "../../lib/time";
import shared from "../clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../clubs/states";
import styles from "./admin.module.css";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

const STATUS: Record<ImportRun["status"], string> = { ok: "успішно", error: "помилка", skipped: "пропущено" };

export function ImportsTab() {
  const runs = useImportRuns();
  const groups = useGroups();
  const run = useRunImport();

  const sources = [
    { source: "celestrak", label: "CelesTrak: усі групи" },
    ...(groups.data ?? []).filter((g) => g.is_active).map((g) => ({ source: `celestrak:${g.code}`, label: g.title })),
    { source: "open-meteo", label: "Прогноз погоди" },
  ];

  return (
    <>
      <p className={shared.hint}>
        Запуск вручну підкоряється тим самим правилам: CelesTrak не частіше разу на 2 год на групу, інакше запис «пропущено».
      </p>
      <div className={`${shared.row} ${styles.toolbar}`}>
        {sources.map(({ source, label }) => (
          <button key={source} type="button" className={shared.button} disabled={run.isPending} onClick={() => run.mutate(source)}>
            {label}
          </button>
        ))}
      </div>
      {run.isPending && <p className={shared.hint}>Імпорт триває…</p>}
      {run.data?.length === 0 && <p className={shared.hint}>Нема чого імпортувати: жодної локації чи активної групи.</p>}
      <ErrorText error={run.error} />
      <ErrorText error={runs.error} />
      {runs.isPending && <Skeleton />}
      {runs.data?.length === 0 && <p className={shared.empty}>Імпортів ще не було. Запустіть перший кнопкою вище.</p>}
      {!!runs.data?.length && (
        <ScrollRegion className={shared.scroll} label="Журнал імпорту">
          <table className={shared.table}>
            <thead>
              <tr>
                <th>Початок</th>
                <th>Джерело</th>
                <th>Результат</th>
                <th className={shared.num}>HTTP</th>
                <th className={shared.num}>Отримано</th>
                <th className={shared.num}>Записано</th>
                <th className={shared.action}>Причина</th>
              </tr>
            </thead>
            <tbody>
              {runs.data.map((r) => {
                const started = new Date(r.started_at);
                return (
                  <tr key={r.id}>
                    <td>
                      {formatLocalFullDate(started)} {formatLocalTime(started)}
                    </td>
                    <td>{r.source}</td>
                    <td className={r.status === "error" ? shared.accent : undefined}>{STATUS[r.status]}</td>
                    <td className={shared.num}>{r.http_status ?? "—"}</td>
                    <td className={shared.num}>{r.records_in ?? "—"}</td>
                    <td className={shared.num}>{r.records_upserted ?? "—"}</td>
                    <td className={`${shared.action} ${styles.muted}`}>{r.error}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </ScrollRegion>
      )}
    </>
  );
}
