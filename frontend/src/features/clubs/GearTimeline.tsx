import { Fragment, useState, type CSSProperties } from "react";
import { useMe } from "../../api/auth";
import { ApiError } from "../../api/client";
import { useBookingStatus, useCreateBooking, useGearBookings, type Booking, type Gear } from "../../api/gear";
import {
  bookingBlocks,
  findOverlap,
  formatPeriod,
  isActive,
  pickSlot,
  selectedSlots,
  type Interval,
  type Selection,
} from "../../lib/bookings";
import { formatLocalTime } from "../../lib/time";
import styles from "./clubs.module.css";
import gearStyles from "./gear.module.css";
import { ErrorText, Skeleton } from "./states";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

/** The booking the database found in the way, if the request failed with an overlap. */
function serverConflict(error: Error | null): Booking | undefined {
  if (!(error instanceof ApiError) || error.code !== "booking_conflict") return undefined;
  return (error.data.conflict as Booking | null) ?? undefined;
}

/** Gear rows × 30-minute slots (DESIGN.md): click the first and the last slot, then book. */
export function GearTimeline({ gear, slots }: { gear: Gear[]; slots: Interval[] }) {
  const me = useMe();
  const bookings = useGearBookings(
    gear.map((g) => g.id),
    slots[0].start,
    slots[slots.length - 1].end,
  );
  const book = useCreateBooking();
  const cancel = useBookingStatus();
  const [selection, setSelection] = useState<Selection | null>(null);
  const [done, setDone] = useState(false);
  const [openedAt] = useState(() => Date.now());

  if (!bookings.data) return bookings.error ? <ErrorText error={bookings.error} /> : <Skeleton />;

  const active = bookings.data.filter(isActive);
  const range = selection && selectedSlots(selection);
  const wanted = range ? { start: slots[range.lo].start, end: slots[range.hi].end } : null;
  const selected = gear.find((g) => g.id === selection?.gearId);
  const conflict =
    wanted &&
    (findOverlap(
      active.filter((b) => b.gear_id === selection?.gearId),
      wanted,
    ) ??
      serverConflict(book.error));
  const mine = active.filter((b) => b.user_id === me.data?.id);
  // A long window has no room for a label on every half hour (Kyiv is whole hours from UTC).
  const labelled = (slot: Interval) => slots.length <= 20 || slot.start.getTime() % 3_600_000 === 0;
  const nameOf = (b: Booking) => (b.user_id === me.data?.id ? "ви" : b.display_name);

  const pick = (gearId: number, slot: number) => {
    setSelection(pickSlot(selection, gearId, slot));
    setDone(false);
    book.reset();
  };
  const submit = () => {
    if (!selection || !wanted) return;
    book.mutate(
      { gearId: selection.gearId, ...wanted },
      {
        onSuccess: () => {
          setSelection(null);
          setDone(true);
        },
      },
    );
  };

  let message = <span className={styles.hint}>Оберіть інтервал</span>;
  if (conflict) {
    message = (
      <span className={gearStyles.conflictText}>
        Перетин з бронюванням {conflict.display_name} ({formatPeriod(conflict.starts_at, conflict.ends_at)}). Оберіть інший час.
      </span>
    );
  } else if (wanted && selected) {
    message = (
      <span className={styles.hint}>
        {selected.name}: <span className="mono">{formatPeriod(wanted.start.toISOString(), wanted.end.toISOString())}</span>
      </span>
    );
  } else if (done) {
    message = <span className={gearStyles.done}>Заявку створено: статус «очікує підтвердження організатора»</span>;
  }

  return (
    <>
      <ScrollRegion className={gearStyles.scroll} label="Таймлайн бронювань обладнання">
        <div className={gearStyles.grid} style={{ "--slots": slots.length } as CSSProperties}>
          {/* Every cell is placed explicitly, so that booking blocks can lie over the slots. */}
          <div className={gearStyles.corner} style={{ gridRow: 1, gridColumn: 1 }} />
          {slots.map((slot, i) => (
            <div key={slot.start.getTime()} className={gearStyles.hour} style={{ gridRow: 1, gridColumn: i + 2 }}>
              {labelled(slot) && formatLocalTime(slot.start)}
            </div>
          ))}
          {gear.map((g, row) => {
            const booked = active.filter((b) => b.gear_id === g.id);
            const gridRow = row + 2;
            return (
              <Fragment key={g.id}>
                <div className={gearStyles.name} style={{ gridRow, gridColumn: 1 }}>
                  {g.name}
                  {g.spec && <div className={gearStyles.spec}>{g.spec}</div>}
                </div>
                {slots.map((slot, i) => {
                  const booking = findOverlap(booked, slot);
                  const isSelected = selection?.gearId === g.id && range !== null && i >= range.lo && i <= range.hi;
                  const classes = [gearStyles.slot];
                  if (booking) classes.push(gearStyles.busy);
                  if (isSelected) classes.push(conflict ? gearStyles.conflict : gearStyles.selected);
                  return (
                    <button
                      key={slot.start.getTime()}
                      type="button"
                      className={classes.join(" ")}
                      style={{ gridRow, gridColumn: i + 2 }}
                      // A booking must start in the future.
                      disabled={slot.start.getTime() <= openedAt}
                      aria-pressed={isSelected}
                      aria-label={`${g.name} ${formatLocalTime(slot.start)}${booking ? `, зайнято: ${nameOf(booking)}` : ""}`}
                      title={booking && `${booking.display_name}, ${formatPeriod(booking.starts_at, booking.ends_at)}`}
                      onClick={() => pick(g.id, i)}
                    />
                  );
                })}
                {/* The label of a booking spans all of it; clicks go through to the slots. */}
                {bookingBlocks(booked, slots).map(({ booking, first, count }) => (
                  <div
                    key={booking.id}
                    className={gearStyles.block}
                    style={{ gridRow, gridColumn: `${first + 2} / span ${count}` }}
                    aria-hidden="true"
                  >
                    <span>{nameOf(booking)}</span>
                  </div>
                ))}
              </Fragment>
            );
          })}
        </div>
      </ScrollRegion>

      <div className={`${styles.row} ${gearStyles.actions}`}>
        <button
          type="button"
          className={`${styles.primary} ${styles.big}`}
          disabled={!wanted || Boolean(conflict) || book.isPending}
          onClick={submit}
        >
          Забронювати
        </button>
        <span role="status">{message}</span>
      </div>
      {!serverConflict(book.error) && <ErrorText error={book.error} />}
      <ErrorText error={bookings.error ?? cancel.error} />

      {mine.length > 0 && (
<ScrollRegion className={styles.scroll} label="Ваші бронювання">
  <table className={styles.table}>
            <thead>
              <tr>
                <th>Ваші бронювання</th>
                <th>Час</th>
                <th>Статус</th>
                <th className={styles.action}>Дія</th>
              </tr>
            </thead>
            <tbody>
              {mine.map((b) => {
                const name = gear.find((g) => g.id === b.gear_id)?.name;
                const period = formatPeriod(b.starts_at, b.ends_at);
                return (
                  <tr key={b.id}>
                    <td>{name}</td>
                    <td className="mono">{period}</td>
                    <td>{b.status === "confirmed" ? "підтверджено" : "очікує підтвердження"}</td>
                    <td className={styles.action}>
                      <button
                        type="button"
                        className={styles.button}
                        aria-label={`Скасувати бронювання: ${name}, ${period}`}
                        disabled={cancel.isPending}
                        onClick={() => {
                          book.reset();
                          setDone(false);
                          cancel.mutate({ id: b.id, status: "cancelled" });
                        }}
                      >
                        Скасувати
                      </button>
                    </td>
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
