import { useId, useState, type ReactNode } from "react";
import styles from "./FilterPanel.module.css";

type Props = {
  /** Filters that differ from the defaults; shown on the folded button. */
  active: number;
  /** Class of the block holding the filters (its layout on wide screens). */
  className?: string;
  children: ReactNode;
};

/** Filters that stay in a row on wide screens and fold into a "Фільтри" button on a phone. */
export function FilterPanel({ active, className, children }: Props) {
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <>
      <button
        type="button"
        className={styles.toggle}
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen(!open)}
      >
        Фільтри
        {active > 0 && <span className={styles.badge}>{active}</span>}
        <span className={styles.chevron} aria-hidden="true">
          {open ? "−" : "+"}
        </span>
      </button>
      <div id={id} className={[styles.body, className].filter(Boolean).join(" ")} data-open={open}>
        {children}
      </div>
    </>
  );
}
