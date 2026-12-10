import { Link } from "react-router";
import { useRegistration, type ClubEvent } from "../../api/clubs";
import { registrationState, seatCells, type RegistrationState } from "../../lib/events";
import { loginPath } from "../auth/redirect";
import styles from "./clubs.module.css";
import { ErrorText } from "./states";

type Props = { event: ClubEvent; signedIn: boolean; approvedMember: boolean };

const ACTIONS: Partial<Record<RegistrationState, { label: string; action: "register" | "cancel"; primary?: boolean }>> = {
  open: { label: "Записатися", action: "register", primary: true },
  full: { label: "У лист очікування", action: "register" },
  registered: { label: "Скасувати запис", action: "cancel" },
  waitlisted: { label: "Вийти з листа", action: "cancel" },
};

function hint(state: RegistrationState, event: ClubEvent): string {
  const mine = event.my_registration;
  switch (state) {
    case "cancelled":
      return "Подію скасовано.";
    case "closed":
      if (mine?.status === "attended") return "Запис закрито. Ваша присутність відмічена.";
      if (mine?.status === "registered") return "Запис закрито. Ви записані.";
      return "Запис на цю подію закрито.";
    case "registered":
      return "Ви записані. Якщо скасуєте, місце автоматично отримає перший з листа очікування.";
    case "waitlisted":
      return `Ви в листі очікування: позиція ${mine?.waitlist_position}.`;
    case "full":
      return "Місць немає.";
    case "open":
      return "Безкоштовно для членів клубу.";
    case "not_member":
      return "Записатися можуть лише учасники клубу.";
    case "guest":
      return "Щоб записатися, увійдіть і вступіть у клуб.";
  }
}

/** Seat counter and the visitor's registration (SPEC §3 М5). */
export function RegistrationPanel({ event, signedIn, approvedMember }: Props) {
  const registration = useRegistration(event.id);
  const state = registrationState(
    {
      status: event.status,
      startsAt: new Date(event.starts_at),
      taken: event.taken,
      capacity: event.capacity,
      mine: event.my_registration?.status ?? null,
      signedIn,
      approvedMember,
    },
    new Date(),
  );
  const action = ACTIONS[state];
  const { cells, filled } = seatCells(event.taken, event.capacity);
  const seated = ["registered", "attended"].includes(event.my_registration?.status ?? "");
  const summary = `${event.taken} з ${event.capacity}${event.waitlisted ? ` · лист очікування: ${event.waitlisted}` : ""}`;

  return (
    <>
      <div className={`${styles.row} ${styles.between}`}>
        <div className="label">Місця</div>
        <div className="mono">{summary}</div>
      </div>
      <div className={styles.seats} role="img" aria-label={`Зайнято місць: ${event.taken} з ${event.capacity}`}>
        {Array.from({ length: cells }, (_, i) => (
          <span
            key={i}
            className={i < filled ? `${styles.seat} ${seated && i === filled - 1 ? styles.seatMine : styles.seatTaken}` : styles.seat}
          />
        ))}
      </div>
      <div className={styles.row}>
        {action && (
          <button
            type="button"
            className={`${action.primary ? styles.primary : styles.button} ${styles.big}`}
            disabled={registration.isPending}
            onClick={() => registration.mutate(action.action)}
          >
            {action.label}
          </button>
        )}
        {state === "guest" && (
          <Link className={`${styles.primary} ${styles.big}`} to={loginPath(`/events/${event.id}`)}>
            Увійти
          </Link>
        )}
        {state === "not_member" && (
          <Link className={`${styles.button} ${styles.big}`} to={`/clubs/${event.club_id}`}>
            Сторінка клубу
          </Link>
        )}
        <span className={styles.hint}>{hint(state, event)}</span>
      </div>
      <ErrorText error={registration.error} />
    </>
  );
}
