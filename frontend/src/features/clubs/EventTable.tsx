import { Link } from "react-router";
import type { ClubEvent } from "../../api/clubs";
import { formatLocalFullDate, formatLocalTime } from "../../lib/time";
import styles from "./clubs.module.css";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

function mineText(e: ClubEvent): string {
  switch (e.my_registration?.status) {
    case "registered":
      return "ви записані";
    case "waitlisted":
      return `ви в черзі: ${e.my_registration.waitlist_position}`;
    case "attended":
      return "ви були";
    default:
      return "";
  }
}

const STATUS = { planned: "", finished: "завершена", cancelled: "скасована" } as const;

export function EventTable({ events }: { events: ClubEvent[] }) {
  return (
    <ScrollRegion className={styles.scroll} label="Події клубу">
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Дата і час</th>
            <th>Подія</th>
            <th>Місце</th>
            <th>Стан</th>
            <th className={styles.num}>Місця</th>
          </tr>
        </thead>
        <tbody>
          {events.map((e) => (
            <tr key={e.id}>
              <td className="mono">
                {formatLocalFullDate(new Date(e.starts_at))} {formatLocalTime(new Date(e.starts_at))}
              </td>
              <td>
                <Link to={`/events/${e.id}`}>{e.title}</Link>
              </td>
              <td>{e.place_name}</td>
              <td className={e.my_registration ? styles.accent : undefined}>{STATUS[e.status] || mineText(e)}</td>
              <td className={styles.num}>
                {e.taken}/{e.capacity}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </ScrollRegion>
  );
}
