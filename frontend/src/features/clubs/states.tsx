import styles from "./clubs.module.css";

export function Skeleton() {
  return (
    <div className={styles.skeleton} role="status" aria-label="Завантаження">
      <span />
      <span />
      <span />
    </div>
  );
}

export function ErrorText({ error }: { error: Error | null }) {
  if (!error) return null;
  return (
    <p className={styles.error} role="alert">
      {error.message}
    </p>
  );
}
