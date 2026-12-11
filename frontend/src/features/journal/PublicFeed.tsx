import { usePublicFeed } from "../../api/journal";
import shared from "../clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../clubs/states";
import { Entry } from "./Entry";
import styles from "./journal.module.css";

type Props = { page: number; onPage: (page: number) => void };

export function PublicFeed({ page, onPage }: Props) {
  const feed = usePublicFeed(page);
  const pages = feed.data ? Math.max(1, Math.ceil(feed.data.total / feed.data.page_size)) : 1;

  return (
    <>
      {feed.isPending && <Skeleton />}
      <ErrorText error={feed.error} />
      {feed.data?.total === 0 && <p className={shared.empty}>У стрічці ще немає записів.</p>}
      <ul className={styles.list}>
        {feed.data?.items.map((record) => <Entry key={record.id} record={record} withAuthor />)}
      </ul>
      {(pages > 1 || page > 1) && (
        <nav className={`${shared.row} ${styles.actions}`} aria-label="Сторінки стрічки">
          <button type="button" className={shared.button} disabled={page <= 1} onClick={() => onPage(page - 1)}>
            Новіші
          </button>
          <span className={shared.hint}>
            {page} з {pages}
          </span>
          <button type="button" className={shared.button} disabled={page >= pages} onClick={() => onPage(page + 1)}>
            Старіші
          </button>
        </nav>
      )}
    </>
  );
}
