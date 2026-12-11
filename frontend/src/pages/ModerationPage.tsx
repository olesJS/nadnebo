import { useState } from "react";
import { Link } from "react-router";
import { useModerate, useModerationQueue, type Observation } from "../api/journal";
import shared from "../features/clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../features/clubs/states";
import { Entry } from "../features/journal/Entry";
import styles from "../features/journal/journal.module.css";

type Decide = (decision: "approved" | "rejected", reason?: string) => void;

function QueueEntry({ record, pending, decide }: { record: Observation; pending: boolean; decide: Decide }) {
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");

  return (
    <Entry record={record} withAuthor>
      {rejecting ? (
        <form
          className={`${shared.row} ${styles.actions}`}
          onSubmit={(e) => {
            e.preventDefault();
            decide("rejected", reason.trim());
          }}
        >
          <label className={shared.field}>
            <span>Причина відхилення (її побачить автор)</span>
            <input
              className={shared.control}
              value={reason}
              maxLength={500}
              size={50}
              autoFocus
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          <button type="submit" className={shared.danger} disabled={pending || !reason.trim()}>
            Відхилити
          </button>
          <button type="button" className={shared.button} onClick={() => setRejecting(false)}>
            Скасувати
          </button>
        </form>
      ) : (
        <div className={`${shared.row} ${styles.actions}`}>
          <button type="button" className={shared.primary} disabled={pending} onClick={() => decide("approved")}>
            Схвалити
          </button>
          <button type="button" className={shared.button} disabled={pending} onClick={() => setRejecting(true)}>
            Відхилити з причиною
          </button>
        </div>
      )}
    </Entry>
  );
}

export function ModerationPage() {
  const queue = useModerationQueue();
  // One mutation for the page: its error stays after the decided record leaves the queue.
  const moderate = useModerate();

  return (
    <>
      <div className={shared.head}>
        <div className={shared.crumbs}>
          <Link to="/journal">Журнал</Link>
        </div>
        <h1 className={shared.title}>Модерація спостережень</h1>
      </div>

      {queue.isPending && <Skeleton />}
      <ErrorText error={queue.error} />
      <ErrorText error={moderate.error} />
      {queue.data?.length === 0 && <p className={shared.empty}>Черга порожня: нових публічних записів немає.</p>}
      <ul className={styles.list}>
        {queue.data?.map((record) => (
          <QueueEntry
            key={record.id}
            record={record}
            pending={moderate.isPending}
            decide={(decision, reason) => moderate.mutate({ id: record.id, decision, reason })}
          />
        ))}
      </ul>
    </>
  );
}
