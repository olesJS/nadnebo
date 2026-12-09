import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { Link, useLocation, useNavigate } from "react-router";
import { useLogout, useMe } from "../../api/auth";
import { loginPath } from "./redirect";
import styles from "./UserMenu.module.css";

const ROLE_LABEL = { observer: "Спостерігач", admin: "Адміністратор" } as const;

export function UserMenu() {
  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  const location = useLocation();

  if (me.isPending) return <span className={styles.pending}>…</span>;

  if (!me.data) {
    const onAuthPage = location.pathname === "/login" || location.pathname === "/register";
    return (
      <Link to={onAuthPage ? "/login" : loginPath(location.pathname + location.search)} className={styles.trigger}>
        Увійти
      </Link>
    );
  }

  const user = me.data;
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger className={styles.trigger}>{user.display_name}</DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content className={styles.content} align="end" sideOffset={6}>
          <div className={styles.who}>
            <div className={styles.email}>{user.email}</div>
            <div className="label">{ROLE_LABEL[user.role]}</div>
          </div>
          <DropdownMenu.Separator className={styles.separator} />
          <DropdownMenu.Item
            className={styles.item}
            disabled={logout.isPending}
            onSelect={() => logout.mutate(undefined, { onSuccess: () => navigate("/") })}
          >
            Вийти
          </DropdownMenu.Item>
          {logout.isError && <div className={styles.error}>Не вдалося вийти. Спробуйте ще раз.</div>}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
