import styles from "./Placeholder.module.css";

type Props = { title: string; note: string };

export function Placeholder({ title, note }: Props) {
  return (
    <section>
      <div className="label">Розділ</div>
      <h1 className={styles.title}>{title}</h1>
      <p className={styles.note}>{note}</p>
    </section>
  );
}
