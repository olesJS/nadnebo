import { useMarkAttendance, useRegistrations, type ClubEvent, type Registration } from "../../api/clubs";
import { formatLocalDate } from "../../lib/time";
import styles from "./clubs.module.css";
import { ErrorText, Skeleton } from "./states";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

const STATUS = { registered: "записаний", attended: "прийшов", no_show: "не прийшов" } as const;
const MARKS = [
  { status: "attended", label: "Прийшов" },
  { status: "no_show", label: "Не прийшов" },
] as const;

function statusText(row: Registration, queue: Registration[]): string {
  if (row.status === "waitlisted") return `у черзі: ${queue.indexOf(row) + 1}`;
  return STATUS[row.status as keyof typeof STATUS];
}

/** The organizer's list of participants, with attendance marks once the event has started. */
export function Participants({ event }: { event: ClubEvent }) {
  const registrations = useRegistrations(event.id, true);
  const mark = useMarkAttendance(event.id);
  const canMark = event.status !== "cancelled" && new Date(event.starts_at) <= new Date();

  if (registrations.isPending) return <Skeleton />;
  if (registrations.isError) return <ErrorText error={registrations.error} />;

  const rows = registrations.data.filter((r) => r.status !== "cancelled");
  const queue = rows.filter((r) => r.status === "waitlisted"); // the API sorts in queue order
  if (rows.length === 0) return <p className={styles.empty}>Ще ніхто не записався.</p>;
  // Seat holders first, then the queue.
  const ordered = [...rows.filter((r) => r.status !== "waitlisted"), ...queue];

  return (
    <ScrollRegion className={styles.scroll} label="Учасники події">
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Учасник</th>
            <th>Статус</th>
            {canMark && <th>Присутність</th>}
            <th className={styles.num}>Записався</th>
          </tr>
        </thead>
        <tbody>
          {ordered.map((row) => (
            <tr key={row.user_id}>
              <td>{row.display_name}</td>
              <td>{statusText(row, queue)}</td>
              {canMark && (
                <td>
                  {row.status !== "waitlisted" && (
                    <span className={styles.row}>
                      {MARKS.map((m) => (
                        <button
                          key={m.status}
                          type="button"
                          className={styles.button}
                          aria-pressed={row.status === m.status}
                          aria-label={`${m.label}: ${row.display_name}`}
                          disabled={mark.isPending}
                          onClick={() => mark.mutate({ user_id: row.user_id, status: m.status })}
                        >
                          {m.label}
                        </button>
                      ))}
                    </span>
                  )}
                </td>
              )}
              <td className={styles.num}>{formatLocalDate(new Date(row.created_at))}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ErrorText error={mark.error} />
    </ScrollRegion>
  );
}
