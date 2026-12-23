import { Suspense } from "react";
import { Link, NavLink, Outlet, useMatch } from "react-router";
import { useMe } from "../../api/auth";
import { UserMenu } from "../../features/auth/UserMenu";
import { PageSkeleton } from "../PageSkeleton/PageSkeleton";
import { useActiveLocation } from "../../features/locations/useActiveLocation";
import { NotificationBell } from "../../features/notifications/NotificationBell";
import { formatCoordinates } from "../../lib/format";
import { setTheme, useTheme } from "../../lib/theme";
import { Logo } from "../Logo/Logo";
import { Clock } from "./Clock";
import styles from "./AppShell.module.css";

const NAV = [
  { to: "/", label: "Небо зараз", end: true },
  { to: "/passes", label: "Прольоти" },
  { to: "/night", label: "Якість ночі" },
  { to: "/clubs", label: "Клуби" },
  { to: "/journal", label: "Журнал" },
  { to: "/admin", label: "Адмін", adminOnly: true },
];

export function AppShell() {
  const me = useMe();
  const isAdmin = me.data?.role === "admin";
  const { location, ready } = useActiveLocation();
  // Event pages live outside /clubs but belong to that section.
  const onEvent = useMatch("/events/:id") !== null;
  const theme = useTheme();
  const nav = NAV.filter((item) => !item.adminOnly || isAdmin);

  return (
    <>
      <a href="#main" className={styles.skip}>
        Перейти до змісту
      </a>
      <header className={styles.header}>
        <div className={styles.bar}>
          <Logo className={styles.logo} />
          <nav className={styles.nav} aria-label="Головна навігація">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  isActive || (onEvent && item.to === "/clubs")
                    ? `${styles.link} ${styles.active}`
                    : styles.link
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className={styles.status}>
            <div className={styles.where}>
              {ready && (
                <NavLink
                  to="/passes"
                  className={styles.location}
                  title="Змінити локацію"
                >
                  {location.name.toUpperCase()}{" "}
                  {formatCoordinates(location.lat, location.lon)}
                </NavLink>
              )}
              <Clock />
            </div>
            <div className={styles.tools}>
              <button
                type="button"
                className={styles.theme}
                aria-pressed={theme === "night"}
                title="Червоний режим для спостережень"
                onClick={() =>
                  setTheme(theme === "night" ? "graphite" : "night")
                }
              >
                Ніч
              </button>
              <NotificationBell />
              <UserMenu />
            </div>
          </div>
        </div>
      </header>

      <main id="main" tabIndex={-1} className={styles.main}>
        <Suspense fallback={<PageSkeleton />}>
          <Outlet />
        </Suspense>
      </main>

      <footer className={styles.footer}>
        <div className={styles.footerInner}>
          Orbital data: CelesTrak · Weather: Open-Meteo.com (CC BY 4.0) · Earth
          imagery: NASA Earth Observatory · Star data: HYG Database (CC BY-SA
          4.0) · Constellations: d3-celestial ·{" "}
          <Link to="/accuracy">Точність розрахунків</Link>
        </div>
      </footer>
    </>
  );
}
