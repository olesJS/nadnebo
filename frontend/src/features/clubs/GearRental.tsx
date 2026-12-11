import { useState } from "react";
import { useGear } from "../../api/gear";
import { kyivDay, nightOf, timelineSlots, type Interval } from "../../lib/bookings";
import { formatLocalDate } from "../../lib/time";
import styles from "./clubs.module.css";
import gearStyles from "./gear.module.css";
import { GearTimeline } from "./GearTimeline";
import { ErrorText, Skeleton } from "./states";

type Props = {
  clubId: number;
  /** Approved members see the timeline; others only the list of gear. */
  member: boolean;
  /** On an event page the timeline shows the evening of the event; elsewhere the date is picked. */
  event?: Interval;
};

export function GearRental({ clubId, member, event }: Props) {
  const gear = useGear(clubId);
  const [tonight] = useState(() => nightOf(new Date()));
  const [picked, setPicked] = useState(tonight);
  const day = event ? kyivDay(event.start) : picked;
  const slots = timelineSlots(day, event);
  // The organizer also gets deactivated gear, which takes no bookings.
  const available = gear.data?.filter((g) => g.is_active) ?? [];

  return (
    <section className={styles.section}>
      <div className={`${styles.row} ${styles.between}`}>
        <h2 className={`label ${styles.heading}`}>
          Оренда обладнання клубу{member && ` · ${formatLocalDate(slots[0].start)}`}
        </h2>
        {member && available.length > 0 && (
          <span className={gearStyles.note}>Клікніть початок і кінець інтервалу в рядку телескопа</span>
        )}
      </div>
      {gear.isPending && <Skeleton />}
      <ErrorText error={gear.error} />
      {gear.data && available.length === 0 && <p className={styles.empty}>Клуб ще не додав обладнання.</p>}
      {available.length > 0 && member && (
        <>
          {!event && (
            <label className={`${styles.field} ${gearStyles.date}`}>
              <span>Дата</span>
              <input
                type="date"
                className={styles.control}
                min={tonight}
                value={picked}
                // A cleared field keeps the last date.
                onChange={(e) => e.target.value && setPicked(e.target.value)}
              />
            </label>
          )}
          <GearTimeline key={`${day}-${slots.length}`} gear={available} slots={slots} />
        </>
      )}
      {available.length > 0 && !member && (
        <>
          <p className={styles.empty}>Бронювати обладнання можуть учасники клубу.</p>
          <ul className={gearStyles.list}>
            {available.map((g) => (
              <li key={g.id}>
                {g.name}
                {g.spec && <span className={gearStyles.note}> · {g.spec}</span>}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
