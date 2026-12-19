import { useState } from "react";
import { useModelSettings, useUpdateSetting, type ModelSetting } from "../../api/admin";
import { formatLocalFullDate, formatLocalTime } from "../../lib/time";
import shared from "../clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../clubs/states";
import styles from "./admin.module.css";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

function Row({ setting, update }: { setting: ModelSetting; update: ReturnType<typeof useUpdateSetting> }) {
  const [text, setText] = useState(String(setting.value));
  const value = Number(text.replace(",", "."));
  const valid = text.trim() !== "" && Number.isFinite(value) && value >= 0;
  const updated = new Date(setting.updated_at);

  return (
    <tr>
      <td>{setting.key}</td>
      <td className={styles.muted}>{setting.description}</td>
      <td>
        <input
          className={`${shared.control} ${styles.magnitude}`}
          inputMode="decimal"
          aria-label={`Значення ${setting.key}`}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </td>
      <td>
        {formatLocalFullDate(updated)} {formatLocalTime(updated)}
      </td>
      <td className={shared.action}>
        <button
          type="button"
          className={shared.button}
          disabled={!valid || value === setting.value || update.isPending}
          onClick={() => update.mutate({ key: setting.key, value })}
        >
          Зберегти
        </button>
      </td>
    </tr>
  );
}

export function SettingsTab() {
  const settings = useModelSettings();
  const update = useUpdateSetting();

  return (
    <>
      <p className={shared.hint}>Коефіцієнти індексу ночі (F13). Нові значення діють одразу.</p>
      <ErrorText error={settings.error} />
      <ErrorText error={update.error} />
      {settings.isPending && <Skeleton />}
      {!!settings.data?.length && (
        <ScrollRegion className={shared.scroll} label="Параметри моделі">
          <table className={shared.table}>
            <thead>
              <tr>
                <th>Ключ</th>
                <th>Опис</th>
                <th>Значення</th>
                <th>Змінено</th>
                <th className={shared.action}>Дія</th>
              </tr>
            </thead>
            <tbody>
              {settings.data.map((s) => (
                <Row key={`${s.key}:${s.value}`} setting={s} update={update} />
              ))}
            </tbody>
          </table>
        </ScrollRegion>
      )}
    </>
  );
}
