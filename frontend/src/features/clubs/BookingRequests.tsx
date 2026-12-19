import { useBookingStatus, useGear, useOpenBookings, type BookingStatus } from "../../api/gear";
import { formatPeriod } from "../../lib/bookings";
import styles from "./clubs.module.css";
import { ErrorText, Skeleton } from "./states";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

/** What the organizer can do with an open booking: [new status, button text]. */
const MOVES: Record<"requested" | "confirmed", [BookingStatus, string][]> = {
  requested: [
    ["confirmed", "Підтвердити"],
    ["cancelled", "Відхилити"],
  ],
  confirmed: [
    ["returned", "Повернуто"],
    ["cancelled", "Скасувати"],
  ],
};

export function BookingRequests({ clubId }: { clubId: number }) {
  const bookings = useOpenBookings(clubId);
  const gear = useGear(clubId);
  const change = useBookingStatus();

  return (
    <section className={styles.section}>
      <h2 className={`label ${styles.heading}`}>Заявки на обладнання</h2>
      {bookings.isPending && <Skeleton />}
      <ErrorText error={bookings.error ?? change.error} />
      {bookings.data?.length === 0 && <p className={styles.empty}>Заявок і виданого обладнання немає.</p>}
      {bookings.data && bookings.data.length > 0 && (
        <ScrollRegion className={styles.scroll} label="Заявки на обладнання">
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Учасник</th>
                <th>Обладнання</th>
                <th>Час</th>
                <th>Статус</th>
                <th className={styles.action}>Рішення</th>
              </tr>
            </thead>
            <tbody>
              {bookings.data.map((b) => {
                const name = gear.data?.find((g) => g.id === b.gear_id)?.name;
                const period = formatPeriod(b.starts_at, b.ends_at);
                const status = b.status === "confirmed" ? "confirmed" : "requested";
                return (
                  <tr key={b.id}>
                    <td>{b.display_name}</td>
                    <td>{name}</td>
                    <td className="mono">{period}</td>
                    <td className={status === "requested" ? styles.accent : undefined}>
                      {status === "requested" ? "очікує рішення" : "підтверджено"}
                    </td>
                    <td className={styles.action}>
                      <span className={styles.row}>
                        {MOVES[status].map(([to, label]) => (
                          <button
                            key={to}
                            type="button"
                            className={styles.button}
                            aria-label={`${label}: ${b.display_name}, ${name}, ${period}`}
                            disabled={change.isPending}
                            onClick={() => change.mutate({ id: b.id, status: to })}
                          >
                            {label}
                          </button>
                        ))}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </ScrollRegion>
      )}
    </section>
  );
}
