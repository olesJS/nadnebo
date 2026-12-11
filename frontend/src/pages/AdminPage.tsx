import { Link, useSearchParams } from "react-router";
import styles from "../features/admin/admin.module.css";
import { GroupsTab } from "../features/admin/GroupsTab";
import { ImportsTab } from "../features/admin/ImportsTab";
import { SatellitesTab } from "../features/admin/SatellitesTab";
import { SettingsTab } from "../features/admin/SettingsTab";
import { UsersTab } from "../features/admin/UsersTab";
import shared from "../features/clubs/clubs.module.css";

const TABS = [
  { id: "users", label: "Користувачі", Content: UsersTab },
  { id: "satellites", label: "Супутники", Content: SatellitesTab },
  { id: "groups", label: "Групи", Content: GroupsTab },
  { id: "model", label: "Модель", Content: SettingsTab },
  { id: "imports", label: "Імпорт", Content: ImportsTab },
];

export function AdminPage() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.find((t) => t.id === params.get("tab")) ?? TABS[0];

  return (
    <>
      <div className={shared.head}>
        <div className={`${shared.row} ${shared.between}`}>
          <h1 className={shared.title}>Адмін-панель</h1>
          <Link to="/admin/moderation" className={shared.button}>
            Черга модерації
          </Link>
        </div>
        <div className={`${shared.row} ${styles.tabs}`}>
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={shared.button}
              aria-pressed={t === tab}
              onClick={() => setParams({ tab: t.id })}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>
      <tab.Content />
    </>
  );
}
