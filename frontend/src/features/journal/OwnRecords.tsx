import { useState } from "react";
import { useDeleteObservation, useMyObservations, type Observation } from "../../api/journal";
import { NotFound } from "../../components/NotFound/NotFound";
import { statusText } from "../../lib/journal";
import { isNotFound } from "../../lib/notFound";
import shared from "../clubs/clubs.module.css";
import { ConfirmDelete } from "../clubs/ConfirmDelete";
import { ErrorText, Skeleton } from "../clubs/states";
import { Entry } from "./Entry";
import styles from "./journal.module.css";
import { ObservationForm } from "./ObservationForm";

export function OwnRecords() {
  const records = useMyObservations();
  const remove = useDeleteObservation();
  // The edited record is a snapshot, so a refetch does not replace the form under the user.
  const [editing, setEditing] = useState<Observation | "new" | null>(null);

  return (
    <>
      <div className={shared.section}>
        {editing === null ? (
          <button type="button" className={`${shared.primary} ${shared.big}`} onClick={() => setEditing("new")}>
            Додати запис
          </button>
        ) : (
          <ObservationForm
            key={editing === "new" ? "new" : editing.id}
            record={editing === "new" ? undefined : editing}
            onDone={() => setEditing(null)}
          />
        )}
      </div>

      {records.isPending && <Skeleton />}
      <ErrorText error={records.error} />
      {isNotFound(remove.error) ? <NotFound kind="observation" compact /> : <ErrorText error={remove.error} />}
      {records.data?.length === 0 && (
        <p className={shared.empty}>Записів ще немає. Додайте перше спостереження.</p>
      )}
      <ul className={styles.list}>
        {records.data?.map((record) => (
          <Entry key={record.id} record={record} status={statusText(record)}>
            {record.reject_reason && <p className={shared.error}>Причина відхилення: {record.reject_reason}</p>}
            {/* Hidden while a form is open: it holds one record at a time. */}
            {editing === null && (
              <div className={`${shared.row} ${styles.actions}`}>
                <button type="button" className={shared.button} onClick={() => setEditing(record)}>
                  Редагувати
                </button>
                <ConfirmDelete
                  label="Видалити"
                  question="Видалити запис разом з фото?"
                  pending={remove.isPending}
                  onConfirm={() => remove.mutate(record.id)}
                />
              </div>
            )}
          </Entry>
        ))}
      </ul>
    </>
  );
}
