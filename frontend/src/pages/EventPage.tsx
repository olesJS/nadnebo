import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useMe } from "../api/auth";
import {
  isOrganizer,
  useClub,
  useDeleteEvent,
  useEvent,
  type ClubEvent,
} from "../api/clubs";
import styles from "../features/clubs/clubs.module.css";
import { ConfirmDelete } from "../features/clubs/ConfirmDelete";
import { EventForm } from "../features/clubs/EventForm";
import { GearRental } from "../features/clubs/GearRental";
import { NightConditions } from "../features/clubs/NightConditions";
import { Participants } from "../features/clubs/Participants";
import { RegistrationPanel } from "../features/clubs/RegistrationPanel";
import { ErrorText, Skeleton } from "../features/clubs/states";
import { NotFound } from "../components/NotFound/NotFound";
import { isNotFound, parseId } from "../lib/notFound";
import { formatCoordinates } from "../lib/format";
import {
  formatLocalFullDate,
  formatLocalTime,
  intervalZones,
} from "../lib/time";

function EventView({ event }: { event: ClubEvent }) {
  const me = useMe();
  const club = useClub(event.club_id);
  const remove = useDeleteEvent(event.club_id, event.id);
  const navigate = useNavigate();
  const [editing, setEditing] = useState(false);
  const [openedAt] = useState(() => new Date());

  const organizer = isOrganizer(club.data?.my_membership);
  const start = new Date(event.starts_at);
  const end = new Date(event.ends_at);
  // An event that runs past midnight shows the end date too.
  const zones = intervalZones(start, end);
  const endDate =
    formatLocalFullDate(end) === formatLocalFullDate(start)
      ? ""
      : `${formatLocalFullDate(end)} `;

  return (
    <>
      <div className={styles.head}>
        <div className={styles.crumbs}>
          <Link to="/clubs">Клуби</Link> /{" "}
          <Link to={`/clubs/${event.club_id}`}>{event.club_name}</Link> / Події
        </div>
        <h1 className={styles.title}>{event.title}</h1>
        <div className={styles.meta}>
          <span>
            <b>ДАТА</b> {formatLocalFullDate(start)}
          </span>
          <span>
            <b>ЧАС</b> {formatLocalTime(start)}
            {zones.start && ` ${zones.start}`}–{endDate}
            {formatLocalTime(end)} {zones.end}
          </span>
          <span>
            <b>МІСЦЕ</b> {event.place_name}
          </span>
          <span>
            <b>ОРГАНІЗАТОР</b> {event.organizer_name}
          </span>
        </div>
        <div className={styles.row} style={{ marginTop: "var(--sp-14)" }}>
          <a
            className={styles.button}
            href={`/api/v1/events/${event.id}.ics`}
            download
          >
            У календар
          </a>
          {organizer && !editing && (
            <>
              <button
                type="button"
                className={styles.button}
                onClick={() => setEditing(true)}
              >
                Редагувати подію
              </button>
              <ConfirmDelete
                label="Видалити подію"
                question="Подію та всі записи буде видалено."
                pending={remove.isPending}
                onConfirm={() =>
                  remove.mutate(undefined, {
                    onSuccess: () => navigate(`/clubs/${event.club_id}`),
                  })
                }
              />
            </>
          )}
        </div>
        <ErrorText error={remove.error} />
        {editing && (
          <EventForm
            clubId={event.club_id}
            event={event}
            onSaved={() => setEditing(false)}
            onCancel={() => setEditing(false)}
          />
        )}
      </div>

      <div className={styles.columns}>
        <div className={styles.main}>
          <RegistrationPanel
            event={event}
            signedIn={Boolean(me.data)}
            approvedMember={club.data?.my_membership?.status === "approved"}
          />
          {organizer && <Participants event={event} />}
        </div>
        <div className={styles.side}>
          {end > openedAt && <NightConditions event={event} />}
          <div className="label">Опис і план</div>
          <p className={styles.text}>
            {event.description ?? "Організатор ще не додав опис."}
          </p>
          <div className="label" style={{ marginTop: "var(--sp-18)" }}>
            Координати
          </div>
          <p className={`${styles.text} mono`}>
            {formatCoordinates(event.lat, event.lon)}
          </p>
        </div>
      </div>

      {end > openedAt && event.status !== "cancelled" && (
        <GearRental
          clubId={event.club_id}
          member={club.data?.my_membership?.status === "approved"}
          event={{ start, end }}
        />
      )}
    </>
  );
}

export function EventPage() {
  const id = parseId(useParams().id);
  const event = useEvent(id);
  if (id === undefined || isNotFound(event.error))
    return <NotFound kind="event" />;
  if (event.data) return <EventView key={event.data.id} event={event.data} />;
  return event.isError ? <ErrorText error={event.error} /> : <Skeleton />;
}
