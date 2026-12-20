import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { useMe } from "../../api/auth";
import { NOTIFICATIONS_LIMIT, useMarkAllRead, useMarkRead, useUnreadNotifications, type Notification } from "../../api/notifications";
import { formatLocalStamp } from "../../lib/time";
import styles from "./NotificationBell.module.css";

export function NotificationBell() {
  const me = useMe();
  const unread = useUnreadNotifications();
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const navigate = useNavigate();
  const qc = useQueryClient();

  if (!me.data) return null;

  const items = unread.data ?? [];
  const count = items.length >= NOTIFICATIONS_LIMIT ? `${NOTIFICATIONS_LIMIT}+` : String(items.length);

  function open(item: Notification, event: Event) {
    markRead.mutate(item.id);
    if (!item.link) {
      event.preventDefault(); // nowhere to go: keep the list open
      return;
    }
    // The target page may already be on screen with the old state.
    void qc.invalidateQueries({ queryKey: ["club-data"] });
    void qc.invalidateQueries({ queryKey: ["journal"] });
    navigate(item.link);
  }

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger
        className={styles.trigger}
        aria-label={items.length ? `Сповіщення, непрочитаних: ${count}` : "Сповіщення"}
        title="Сповіщення"
      >
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.25" aria-hidden="true">
          <path d="M3.5 11.5V7a4.5 4.5 0 0 1 9 0v4.5M2 11.5h12M6.5 14h3" />
        </svg>
        {items.length > 0 && <span className={styles.count}>{count}</span>}
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content className={styles.content} align="end" sideOffset={6}>
          <DropdownMenu.Label className={`label ${styles.heading}`}>Непрочитані сповіщення</DropdownMenu.Label>

          {(markRead.isError || markAll.isError) && (
            <div className={styles.error}>Не вдалося позначити прочитаним. Спробуйте ще раз.</div>
          )}

          {unread.isPending ? (
            <div className={styles.skeleton} aria-label="Завантаження">
              <span />
              <span />
            </div>
          ) : unread.isError && !unread.data ? (
            <>
              <div className={styles.error}>Не вдалося завантажити сповіщення.</div>
              <DropdownMenu.Item
                className={styles.item}
                onSelect={(event) => {
                  event.preventDefault();
                  void unread.refetch();
                }}
              >
                Спробувати ще раз
              </DropdownMenu.Item>
            </>
          ) : items.length === 0 ? (
            <div className={styles.empty}>Нових сповіщень немає.</div>
          ) : (
            items.map((item) => (
              <DropdownMenu.Item key={item.id} className={styles.item} onSelect={(event) => open(item, event)}>
                <div className={styles.top}>
                  <span className={styles.title}>{item.title}</span>
                  <time className={styles.time} dateTime={item.created_at}>
                    {formatLocalStamp(new Date(item.created_at))}
                  </time>
                </div>
                {item.body && <div className={styles.body}>{item.body}</div>}
              </DropdownMenu.Item>
            ))
          )}

          {items.length > 0 && (
            <DropdownMenu.Item
              className={`${styles.item} ${styles.readAll}`}
              disabled={markAll.isPending}
              onSelect={(event) => {
                event.preventDefault(); // keep the list open to show the empty state
                markAll.mutate();
              }}
            >
              Прочитати все
            </DropdownMenu.Item>
          )}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
