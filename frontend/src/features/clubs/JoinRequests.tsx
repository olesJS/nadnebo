import { useDecideRequest, useJoinRequests } from "../../api/clubs";
import { formatLocalDate } from "../../lib/time";
import styles from "./clubs.module.css";
import { ErrorText, Skeleton } from "./states";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

export function JoinRequests({ clubId }: { clubId: number }) {
  const requests = useJoinRequests(clubId, true);
  const decide = useDecideRequest(clubId);

  return (
    <section className={styles.section}>
      <h2 className={`label ${styles.heading}`}>Заявки на вступ</h2>
      {requests.isPending && <Skeleton />}
      <ErrorText error={requests.error ?? decide.error} />
      {requests.data?.length === 0 && <p className={styles.empty}>Нових заявок немає.</p>}
      {requests.data && requests.data.length > 0 && (
<ScrollRegion className={styles.scroll} label="Заявки на вступ">
  <table className={styles.table}>
            <thead>
              <tr>
                <th>Заявник</th>
                <th>Подано</th>
                <th>Рішення</th>
              </tr>
            </thead>
            <tbody>
              {requests.data.map((r) => (
                <tr key={r.user_id}>
                  <td>{r.display_name}</td>
                  <td className="mono">{formatLocalDate(new Date(r.joined_at))}</td>
                  <td>
                    <span className={styles.row}>
                      <button
                        type="button"
                        className={styles.button}
                        aria-label={`Прийняти: ${r.display_name}`}
                        disabled={decide.isPending}
                        onClick={() => decide.mutate({ userId: r.user_id, status: "approved" })}
                      >
                        Прийняти
                      </button>
                      <button
                        type="button"
                        className={styles.button}
                        aria-label={`Відхилити: ${r.display_name}`}
                        disabled={decide.isPending}
                        onClick={() => decide.mutate({ userId: r.user_id, status: "rejected" })}
                      >
                        Відхилити
                      </button>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
</ScrollRegion>
      )}
    </section>
  );
}
