import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useMe } from "../api/auth";
import { isOrganizer, useClub, useClubEvents, useDeleteClub, useJoinClub, type Club } from "../api/clubs";
import { loginPath } from "../features/auth/redirect";
import { BookingRequests } from "../features/clubs/BookingRequests";
import { ClubForm } from "../features/clubs/ClubForm";
import styles from "../features/clubs/clubs.module.css";
import { ClubReport } from "../features/clubs/ClubReport";
import { ConfirmDelete } from "../features/clubs/ConfirmDelete";
import { EventForm } from "../features/clubs/EventForm";
import { EventTable } from "../features/clubs/EventTable";
import { GearAdmin } from "../features/clubs/GearAdmin";
import { GearRental } from "../features/clubs/GearRental";
import { JoinRequests } from "../features/clubs/JoinRequests";
import { ErrorText, Skeleton } from "../features/clubs/states";
import { NotFound } from "../components/NotFound/NotFound";
import { isNotFound, parseId } from "../lib/notFound";

function JoinBlock({ club }: { club: Club }) {
  const me = useMe();
  const join = useJoinClub(club.id);
  const membership = club.my_membership;

  if (me.data === null) {
    return (
      <span className={styles.hint}>
        <Link to={loginPath(`/clubs/${club.id}`)}>Увійдіть</Link>, щоб подати заявку на вступ.
      </span>
    );
  }
  if (membership?.status === "approved") {
    return <span className={styles.hint}>{membership.club_role === "organizer" ? "Ви організатор клубу." : "Ви учасник клубу."}</span>;
  }
  if (membership?.status === "pending") return <span className={styles.hint}>Заявку подано, очікуйте рішення організатора.</span>;
  return (
    <>
      <button type="button" className={`${styles.primary} ${styles.big}`} disabled={join.isPending} onClick={() => join.mutate()}>
        {membership ? "Подати заявку ще раз" : "Вступити в клуб"}
      </button>
      {membership && <span className={styles.hint}>Попередню заявку відхилено.</span>}
      <ErrorText error={join.error} />
    </>
  );
}

function ClubView({ club }: { club: Club }) {
  const events = useClubEvents(club.id);
  const remove = useDeleteClub(club.id);
  const navigate = useNavigate();
  const [form, setForm] = useState<"club" | "event">();
  const organizer = isOrganizer(club.my_membership);
  const close = () => setForm(undefined);

  return (
    <>
      <div className={styles.head}>
        <div className={styles.crumbs}>
          <Link to="/clubs">Клуби</Link>
        </div>
        <h1 className={styles.title}>{club.name}</h1>
        <div className={styles.meta}>
          {club.city && (
            <span>
              <b>МІСТО</b> {club.city}
            </span>
          )}
          <span>
            <b>УЧАСНИКІВ</b> {club.member_count}
          </span>
        </div>
        {club.description && <p className={styles.text}>{club.description}</p>}
        <div className={styles.row} style={{ marginTop: "var(--sp-14)" }}>
          <JoinBlock club={club} />
          {organizer && form !== "club" && (
            <>
              <button type="button" className={styles.button} onClick={() => setForm("club")}>
                Редагувати клуб
              </button>
              <ConfirmDelete
                label="Видалити клуб"
                question="Клуб і всі його події буде видалено."
                pending={remove.isPending}
                onConfirm={() => remove.mutate(undefined, { onSuccess: () => navigate("/clubs") })}
              />
            </>
          )}
        </div>
        <ErrorText error={remove.error} />
        {form === "club" && <ClubForm club={club} onSaved={close} onCancel={close} />}
      </div>

      {organizer && <JoinRequests clubId={club.id} />}

      <section className={styles.section}>
        <div className={`${styles.row} ${styles.between}`}>
          <h2 className={`label ${styles.heading}`}>Події</h2>
          {organizer && form !== "event" && (
            <button type="button" className={styles.button} onClick={() => setForm("event")}>
              Нова подія
            </button>
          )}
        </div>
        {form === "event" && <EventForm clubId={club.id} onSaved={(e) => navigate(`/events/${e.id}`)} onCancel={close} />}
        {events.isPending && <Skeleton />}
        <ErrorText error={events.error} />
        {events.data?.length === 0 && (
          <p className={styles.empty}>{organizer ? "Подій ще немає. Додайте першу." : "Подій ще немає."}</p>
        )}
        {events.data && events.data.length > 0 && <EventTable events={events.data} />}
      </section>

      <GearRental clubId={club.id} member={club.my_membership?.status === "approved"} />
      {organizer && <BookingRequests clubId={club.id} />}
      {organizer && <GearAdmin clubId={club.id} />}
      {organizer && <ClubReport clubId={club.id} />}
    </>
  );
}

export function ClubPage() {
  const id = parseId(useParams().id);
  const club = useClub(id);
  if (id === undefined || isNotFound(club.error)) return <NotFound kind="club" />;
  if (club.data) return <ClubView key={club.data.id} club={club.data} />;
  return club.isError ? <ErrorText error={club.error} /> : <Skeleton />;
}
