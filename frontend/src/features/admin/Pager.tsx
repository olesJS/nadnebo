import shared from "../clubs/clubs.module.css";
import styles from "./admin.module.css";

type Props = { page: number; total: number; pageSize: number; onPage: (page: number) => void };

export function Pager({ page, total, pageSize, onPage }: Props) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (pages === 1 && page === 1) return null;
  return (
    <nav className={`${shared.row} ${styles.toolbar}`} aria-label="Сторінки">
      <button type="button" className={shared.button} disabled={page <= 1} onClick={() => onPage(page - 1)}>
        Попередня
      </button>
      <span className={shared.hint}>
        {page} з {pages}
      </span>
      <button type="button" className={shared.button} disabled={page >= pages} onClick={() => onPage(page + 1)}>
        Наступна
      </button>
    </nav>
  );
}
