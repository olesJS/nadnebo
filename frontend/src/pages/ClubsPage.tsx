import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { useMe } from "../api/auth";
import { useClubs, type Membership } from "../api/clubs";
import { loginPath } from "../features/auth/redirect";
import { ClubForm } from "../features/clubs/ClubForm";
import styles from "../features/clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../features/clubs/states";
import { ScrollRegion } from "../components/ScrollRegion/ScrollRegion";

function membershipText(m: Membership | null): string {
  if (!m) return "";
  if (m.status === "pending") return "заявка на розгляді";
  if (m.status === "rejected") return "заявку відхилено";
  return m.club_role === "organizer" ? "ви організатор" : "ви учасник";
}

export function ClubsPage() {
  const me = useMe();
  const clubs = useClubs();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);

  return (
    <>
      <div className={styles.head}>
        <div className={`${styles.row} ${styles.between}`}>
          <h1 className={styles.title}>Клуби</h1>
          {me.data && !creating && (
            <button type="button" className={`${styles.primary} ${styles.big}`} onClick={() => setCreating(true)}>
              Створити клуб
            </button>
          )}
          {me.data === null && (
            <span className={styles.hint}>
              <Link to={loginPath("/clubs")}>Увійдіть</Link>, щоб вступити в клуб або створити свій.
            </span>
          )}
        </div>
        {creating && <ClubForm onSaved={(club) => navigate(`/clubs/${club.id}`)} onCancel={() => setCreating(false)} />}
      </div>

      {clubs.isPending && <Skeleton />}
      <ErrorText error={clubs.error} />
      {clubs.data?.length === 0 && <p className={styles.empty}>Клубів ще немає. Створіть перший.</p>}
      {clubs.data && clubs.data.length > 0 && (
        <ScrollRegion className={styles.scroll} label="Клуби">
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Клуб</th>
                <th>Місто</th>
                <th>Ваш статус</th>
                <th className={styles.num}>Учасників</th>
              </tr>
            </thead>
            <tbody>
              {clubs.data.map((club) => (
                <tr key={club.id}>
                  <td>
                    <Link to={`/clubs/${club.id}`}>{club.name}</Link>
                  </td>
                  <td>{club.city ?? "—"}</td>
                  <td className={styles.accent}>{membershipText(club.my_membership)}</td>
                  <td className={styles.num}>{club.member_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollRegion>
      )}
    </>
  );
}
