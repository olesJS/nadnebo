import shared from "../clubs/clubs.module.css";
import styles from "./admin.module.css";

type Props = { label: string; value: string; onSearch: (value: string) => void };

export function SearchBox({ label, value, onSearch }: Props) {
  return (
    <form
      className={`${shared.row} ${styles.toolbar}`}
      role="search"
      onSubmit={(e) => {
        e.preventDefault();
        onSearch(String(new FormData(e.currentTarget).get("q") ?? "").trim());
      }}
    >
      <input className={shared.control} name="q" defaultValue={value} maxLength={100} placeholder={label} aria-label={label} />
      <button type="submit" className={shared.button}>
        Знайти
      </button>
    </form>
  );
}
