import { Link, useSearchParams } from "react-router";
import { useMe } from "../api/auth";
import { loginPath } from "../features/auth/redirect";
import shared from "../features/clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../features/clubs/states";
import { OwnRecords } from "../features/journal/OwnRecords";
import { PublicFeed } from "../features/journal/PublicFeed";

export function JournalPage() {
  const me = useMe();
  const [params, setParams] = useSearchParams();
  // Guests have no records of their own: they always see the feed.
  const feed = !me.data || params.get("tab") === "feed";
  const page = Math.max(1, Math.trunc(Number(params.get("page"))) || 1);

  return (
    <>
      <div className={shared.head}>
        <div className={`${shared.row} ${shared.between}`}>
          <h1 className={shared.title}>Журнал спостережень</h1>
          {me.data?.role === "admin" && (
            <Link to="/admin/moderation" className={shared.button}>
              Черга модерації
            </Link>
          )}
          {me.data === null && (
            <span className={shared.hint}>
              <Link to={loginPath("/journal")}>Увійдіть</Link>, щоб вести свій журнал.
            </span>
          )}
        </div>
        {me.data && (
          <div className={shared.row}>
            <button type="button" className={shared.button} aria-pressed={!feed} onClick={() => setParams({})}>
              Мої записи
            </button>
            <button type="button" className={shared.button} aria-pressed={feed} onClick={() => setParams({ tab: "feed" })}>
              Публічна стрічка
            </button>
          </div>
        )}
      </div>

      <ErrorText error={me.error} />
      {me.isPending ? (
        <Skeleton />
      ) : feed ? (
        <PublicFeed page={page} onPage={(next) => setParams({ tab: "feed", page: String(next) })} />
      ) : (
        <OwnRecords />
      )}
    </>
  );
}
