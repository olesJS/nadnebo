import { useState } from "react";
import { Checkbox } from "../../components/Checkbox/Checkbox";
import { useAdminSatellites, useUpdateSatellite, type AdminSatellite } from "../../api/admin";
import shared from "../clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../clubs/states";
import styles from "./admin.module.css";
import { Pager } from "./Pager";
import { SearchBox } from "./SearchBox";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

type Update = ReturnType<typeof useUpdateSatellite>;

function Row({ satellite, update }: { satellite: AdminSatellite; update: Update }) {
  const { norad_id, name } = satellite;
  const [magnitude, setMagnitude] = useState(satellite.std_magnitude?.toString() ?? "");
  const [source, setSource] = useState(satellite.std_mag_source ?? "");

  const value = magnitude.trim() === "" ? null : Number(magnitude.replace(",", "."));
  const valid = value === null || (Number.isFinite(value) && source.trim() !== "");
  const changed = value !== satellite.std_magnitude || (value !== null && source.trim() !== satellite.std_mag_source);

  return (
    <tr>
      <td>{name}</td>
      <td className={shared.num}>{norad_id}</td>
      <td className={styles.gap}>
        <input
          className={`${shared.control} ${styles.magnitude}`}
          inputMode="decimal"
          aria-label={`Стандартна зоряна величина: ${name}`}
          value={magnitude}
          onChange={(e) => setMagnitude(e.target.value)}
        />
      </td>
      <td>
        <input
          className={`${shared.control} ${styles.wideInput}`}
          aria-label={`Джерело величини: ${name}`}
          maxLength={300}
          value={source}
          onChange={(e) => setSource(e.target.value)}
        />
      </td>
      <td>
        <Checkbox
          aria-label={`Рекомендований: ${name}`}
          checked={satellite.is_featured}
          disabled={update.isPending}
          onChange={(e) => update.mutate({ norad_id, is_featured: e.target.checked })}
        />
      </td>
      <td className={shared.action}>
        <button
          type="button"
          className={shared.button}
          disabled={!changed || !valid || update.isPending}
          title={valid ? undefined : "Вкажіть число і джерело"}
          onClick={() => update.mutate({ norad_id, std_magnitude: value, std_mag_source: source.trim() || null })}
        >
          Зберегти
        </button>
      </td>
    </tr>
  );
}

export function SatellitesTab() {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const satellites = useAdminSatellites(q, page);
  const update = useUpdateSatellite();

  return (
    <>
      <SearchBox
        label="Назва або NORAD"
        value={q}
        onSearch={(next) => {
          setQ(next);
          setPage(1);
        }}
      />
      <p className={shared.hint}>
        Величина m_std задана для відстані 1000 км (F11) і зберігається лише разом із джерелом. Порожнє поле означає
        «яскравість невідома».
      </p>
      <ErrorText error={satellites.error} />
      <ErrorText error={update.error} />
      {satellites.isPending && <Skeleton />}
      {satellites.data?.total === 0 && <p className={shared.empty}>Нічого не знайдено. Змініть запит.</p>}
      {!!satellites.data?.items.length && (
        <ScrollRegion className={shared.scroll} label="Супутники">
          <table className={shared.table}>
            <thead>
              <tr>
                <th>Назва</th>
                <th className={shared.num}>NORAD</th>
                <th className={styles.gap}>m_std</th>
                <th>Джерело</th>
                <th>Рекомендований</th>
                <th className={shared.action}>Дія</th>
              </tr>
            </thead>
            <tbody>
              {satellites.data.items.map((s) => (
                // The key holds the stored value, so a saved or refetched row resets its inputs.
                <Row key={`${s.norad_id}:${s.std_magnitude}:${s.std_mag_source}`} satellite={s} update={update} />
              ))}
            </tbody>
          </table>
        </ScrollRegion>
      )}
      {satellites.data && (
        <Pager page={page} total={satellites.data.total} pageSize={satellites.data.page_size} onPage={setPage} />
      )}
    </>
  );
}
