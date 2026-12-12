import { NavLink, Outlet, useMatch } from "react-router";
import { useMe } from "../../api/auth";
import { UserMenu } from "../../features/auth/UserMenu";
import { useActiveLocation } from "../../features/locations/useActiveLocation";
import { NotificationBell } from "../../features/notifications/NotificationBell";
import { formatCoordinates } from "../../lib/format";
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
  const nav = NAV.filter((item) => !item.adminOnly || isAdmin);

  return (
    <>
      <header className={styles.header}>
        <div className={styles.bar}>
          <NavLink to="/" className={styles.logo}>
            НАДНЕБО
          </NavLink>
          <nav className={styles.nav} aria-label="Головна навігація">
            {nav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  isActive || (onEvent && item.to === "/clubs") ? `${styles.link} ${styles.active}` : styles.link
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className={styles.status}>
            {ready && (
              <NavLink to="/passes" className={styles.location} title="Змінити локацію">
                {location.name.toUpperCase()} {formatCoordinates(location.lat, location.lon)}
              </NavLink>
            )}
            <Clock />
            <NotificationBell />
            <UserMenu />
          </div>
        </div>
      </header>

      <main className={styles.main}>
        <Outlet />
      </main>

      <footer className={styles.footer}>
        <div className={styles.footerInner}>
          Orbital data: CelesTrak · Weather: Open-Meteo.com (CC BY 4.0) · Earth imagery: NASA Earth Observatory · Star data: HYG
          Database (CC BY-SA 4.0) · Constellations: d3-celestial
        </div>
      </footer>
    </>
  );
}
