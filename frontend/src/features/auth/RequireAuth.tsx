import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useMe, type UserRole } from "../../api/auth";
import { Placeholder } from "../../pages/Placeholder";
import { loginPath } from "./redirect";

type Props = { role?: UserRole; children: ReactNode };

/** Renders children only for a signed-in user (with `role`, if given); guests go to /login. */
export function RequireAuth({ role, children }: Props) {
  const me = useMe();
  const location = useLocation();

  if (me.isPending) return <div className="label">Перевіряємо вхід…</div>;
  if (me.isError) {
    return <Placeholder title="Не вдалося перевірити вхід" note={`${me.error.message}. Оновіть сторінку.`} />;
  }
  if (!me.data) return <Navigate to={loginPath(location.pathname + location.search)} replace />;
  if (role && me.data.role !== role) {
    return <Placeholder title="Немає доступу" note="Цей розділ доступний лише адміністраторам." />;
  }
  return children;
}
