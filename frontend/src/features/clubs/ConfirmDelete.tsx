import { useState } from "react";
import styles from "./clubs.module.css";

type Props = { label: string; question: string; pending: boolean; onConfirm: () => void };

/** A delete button that asks once more before it deletes. */
export function ConfirmDelete({ label, question, pending, onConfirm }: Props) {
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <button type="button" className={styles.button} onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <span className={styles.row}>
      <span className={styles.hint}>{question}</span>
      <button type="button" className={styles.danger} disabled={pending} onClick={onConfirm}>
        Видалити
      </button>
      <button type="button" className={styles.button} onClick={() => setAsking(false)}>
        Залишити
      </button>
    </span>
  );
}
