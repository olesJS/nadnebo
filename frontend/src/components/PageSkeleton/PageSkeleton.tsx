import styles from "./PageSkeleton.module.css";

/** Suspense fallback while a lazily loaded page arrives. */
export function PageSkeleton() {
  return (
    <div
      className={styles.skeleton}
      role="status"
      aria-label="Завантаження сторінки"
    >
      <span />
      <span />
      <span />
      <span />
    </div>
  );
}
