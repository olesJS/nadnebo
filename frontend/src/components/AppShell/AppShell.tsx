import { NavLink, Outlet } from "react-router";
import { Clock } from "./Clock";
import styles from "./AppShell.module.css";

const NAV = [
  { to: "/", label: "Небо зараз", end: true },
  { to: "/passes", label: "Прольоти" },
  { to: "/night", label: "Якість ночі" },
  { to: "/clubs", label: "Клуби" },
  { to: "/journal", label: "Журнал" },
  { to: "/admin", label: "Адмін" },
];

export function AppShell() {
  return (
    <>
      <header className={styles.header}>
        <div className={styles.bar}>
          <NavLink to="/" className={styles.logo}>
            НАДНЕБО
          </NavLink>
          <nav className={styles.nav} aria-label="Головна навігація">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) => (isActive ? `${styles.link} ${styles.active}` : styles.link)}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className={styles.status}>
            <span className={styles.location}>Локацію не вибрано</span>
            <Clock />
          </div>
        </div>
      </header>

      <main className={styles.main}>
        <Outlet />
      </main>

      <footer className={styles.footer}>
        <div className={styles.footerInner}>
          Orbital data: CelesTrak · Weather: Open-Meteo.com (CC BY 4.0) · Earth imagery: NASA · Star data: HYG
          Database (CC BY-SA 4.0) · Constellations: d3-celestial
        </div>
      </footer>
    </>
  );
}
