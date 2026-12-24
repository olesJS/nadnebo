import { useMemo, useState } from "react";
import { Checkbox } from "../components/Checkbox/Checkbox";
import { FilterPanel } from "../components/FilterPanel/FilterPanel";
import { useSearchParams } from "react-router";
import { useCurrentElements } from "../api/catalog";
import { usePasses, usePassTrack } from "../api/passes";
import { SearchInput } from "../components/FilterPanel/SearchInput";
import { SkyDome } from "../components/SkyDome/SkyDome";
import { LocationBar } from "../features/locations/LocationBar";
import { useActiveLocation } from "../features/locations/useActiveLocation";
import { PassTable } from "../features/passes/PassTable";
import { groupTitle, matchesQuery } from "../lib/globeFilter";
import {
  groupsByNorad,
  leoGroups,
  matchesElevation,
  matchesGroup,
  matchesKnown,
  matchesMagnitude,
  matchesWindow,
  MIN_ELEVATIONS,
  parseMinElevation,
  parseWindow,
  PASS_FILTER_KEYS,
  PASS_PAGE_SIZE,
  type PassWindow,
  visibleRows,
} from "../lib/passFilter";
import { formatUtcStamp } from "../lib/time";
import styles from "./PassesPage.module.css";

const MAG_LIMITS = [
  { value: "all", label: "усі" },
  { value: "4.5", label: "яскравіше за 4,5 mag" },
  { value: "3", label: "яскравіше за 3 mag" },
  { value: "1.5", label: "яскравіше за 1,5 mag" },
  { value: "0", label: "яскравіше за 0 mag" },
];
const NAKED_EYE = "4.5"; // fainter objects are hard to see without optics
const WINDOWS: { value: PassWindow; label: string }[] = [
  { value: "today", label: "сьогодні" },
  { value: "3d", label: "3 доби" },
  { value: "7d", label: "7 діб" },
];

// `?at=2026-12-15T20:00:00Z` shows the sky alone for a fixed UTC moment (used to check star positions).
function parseAt(value: string | null): Date | null {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? null : d;
}

export function PassesPage() {
  const [params, setParams] = useSearchParams();
  const fixedAt = useMemo(() => parseAt(params.get("at")), [params]);
  const active = useActiveLocation();
  const { location } = active;
  const passes = usePasses(active.ready ? location : null);

  // The filters live in the URL: `?mag=&minEl=&days=&unknown=1&group=&q=`; the defaults keep it clean.
  const limit = params.get("mag") ?? NAKED_EYE;
  const minEl = parseMinElevation(params.get("minEl"));
  const window = parseWindow(params.get("days"));
  const showUnknown = params.get("unknown") === "1";
  const group = params.get("group") ?? "";
  const q = (params.get("q") ?? "").slice(0, 100);
  // Groups are not part of a pass: they come from the catalog (the same query as the globe).
  const catalog = useCurrentElements();
  const groups = useMemo(() => leoGroups(catalog.data ?? []), [catalog.data]);
  const groupMap = useMemo(() => (catalog.data ? groupsByNorad(catalog.data) : undefined), [catalog.data]);
  const setFilter = (key: string, value: string, fallback: string) =>
    setParams(
      (p) => {
        const next = new URLSearchParams(p);
        if (value === fallback) next.delete(key);
        else next.set(key, value);
        return next;
      },
      { replace: true },
    );
  const setLimit = (value: string) => setFilter("mag", value, NAKED_EYE);
  const maxMag = limit === "all" ? null : Number(limit);
  const all = passes.data?.items;
  // Ordered by the time shown in the table: the appearance, not the horizon rise the API sorts by.
  const shown = useMemo(() => {
    const now = new Date();
    return all
      ?.filter(
        (p) =>
          matchesKnown(p.min_magnitude, showUnknown) &&
          matchesGroup(p.norad_id, group, groupMap) &&
          matchesQuery(p.name, p.norad_id, q) &&
          matchesMagnitude(p.min_magnitude, maxMag) &&
          matchesElevation(p.max_el, minEl) &&
          matchesWindow(new Date(p.vis_start_at), window, now),
      )
      .sort((a, b) => Date.parse(a.vis_start_at) - Date.parse(b.vis_start_at));
  }, [all, showUnknown, group, groupMap, q, maxMag, minEl, window]);
  const activeCount = PASS_FILTER_KEYS.filter((key) => params.has(key)).length;
  const resetFilters = () =>
    setParams(
      (p) => {
        const next = new URLSearchParams(p);
        PASS_FILTER_KEYS.forEach((key) => next.delete(key));
        return next;
      },
      { replace: true },
    );

  // Long tables freeze the page: render one page of rows, "Показати ще" adds the next one.
  // Any change of the filters or the location starts again from the first page.
  const filterKey = `${location.lat}:${location.lon}|${limit}|${minEl}|${window}|${showUnknown}|${group}|${q}`;
  const [paging, setPaging] = useState({ key: filterKey, pages: 1 });
  const pages = paging.key === filterKey ? paging.pages : 1;
  const rows = shown?.slice(0, visibleRows(shown.length, pages));

  // The first pass until a row is picked; also when the picked one is filtered out or gone.
  const [pickedId, setPickedId] = useState<number>();
  const selected = shown?.find((p) => p.id === pickedId) ?? shown?.[0];
  const track = usePassTrack(selected?.id);

  const culm = selected?.culm_at;
  const from = selected?.vis_start_at;
  const to = selected?.vis_end_at;
  const at = useMemo(() => (culm ? new Date(culm) : null), [culm]);
  const visible = useMemo(() => (from && to ? { from: new Date(from), to: new Date(to) } : null), [from, to]);

  return (
    <div className={styles.page}>
      <LocationBar active={active} />
      <div className={styles.columns}>
        <section className={styles.list} aria-labelledby="passes-title">
          <div className={styles.head}>
            <h1 id="passes-title" className={styles.title}>
              Видимі прольоти
            </h1>
            <FilterPanel active={activeCount} className={styles.filters}>
            <label className={styles.filter}>
              Група:
              <select value={group} onChange={(e) => setFilter("group", e.target.value, "")}>
                <option value="">усі</option>
                {groups.map((code) => (
                  <option key={code} value={code}>
                    {groupTitle(code)}
                  </option>
                ))}
              </select>
            </label>
            <label className={styles.filter}>
              Пошук:
              <SearchInput
                value={q}
                placeholder="назва або NORAD"
                onChange={(value) => setFilter("q", value, "")}
              />
            </label>
            <label className={styles.filter}>
              Показувати:
              <select value={limit} onChange={(e) => setLimit(e.target.value)}>
                {MAG_LIMITS.map((x) => (
                  <option key={x.value} value={x.value}>
                    {x.label}
                  </option>
                ))}
              </select>
            </label>
            <label className={styles.filter}>
              Кульмінація від:
              <select value={minEl} onChange={(e) => setFilter("minEl", e.target.value, "0")}>
                {MIN_ELEVATIONS.map((v) => (
                  <option key={v} value={v}>
                    {v === 0 ? "будь-яка" : `${v}°`}
                  </option>
                ))}
              </select>
            </label>
            <label className={styles.filter}>
              Вікно:
              <select value={window} onChange={(e) => setFilter("days", e.target.value, "7d")}>
                {WINDOWS.map((x) => (
                  <option key={x.value} value={x.value}>
                    {x.label}
                  </option>
                ))}
              </select>
            </label>
            <Checkbox
              label="Показати з невідомою яскравістю"
              labelClassName={styles.check}
              checked={showUnknown}
              onChange={(e) => setFilter("unknown", e.target.checked ? "1" : "", "")}
            />
            </FilterPanel>
            {all && (
              <span className={styles.count} role="status">
                {shown?.length ?? 0} з {all.length}
              </span>
            )}
            {activeCount > 0 && (
              <button type="button" className={styles.reset} onClick={resetFilters}>
                Скинути фільтри
              </button>
            )}
          </div>
          <p className={styles.hint}>
            Лише видимі: супутник вище 10° і освітлений, Сонце нижче −6°. Час — київський. Об'єкти з невідомою
            яскравістю сховано — увімкніть перемикач, щоб їх побачити.
          </p>

          {passes.isPending && (
            <div className={styles.skeleton} role="status" aria-label="Пошук прольотів">
              <span />
              <span />
              <span />
            </div>
          )}
          {passes.isError && !passes.data && (
            <p className={styles.error}>Не вдалося отримати прольоти. Перевірте, що бекенд запущено, і оновіть сторінку.</p>
          )}
          {all && all.length === 0 && (
            <p className={styles.empty}>
              Видимих прольотів над локацією «{location.name}» у найближчі 7 днів немає. Спробуйте іншу точку.
            </p>
          )}
          {all && all.length > 0 && shown?.length === 0 && (
            <p className={styles.empty}>
              За цими фільтрами прольотів немає.{" "}
              <button type="button" className={styles.reset} onClick={resetFilters}>
                Скинути фільтри
              </button>
            </p>
          )}
          {rows && rows.length > 0 && <PassTable passes={rows} selectedId={selected?.id} onSelect={setPickedId} />}
          {shown && rows && rows.length < shown.length && (
            <div className={styles.more}>
              <span>
                Показано {rows.length} з {shown.length}
              </span>
              <button type="button" onClick={() => setPaging({ key: filterKey, pages: pages + 1 })}>
                Показати ще {Math.min(PASS_PAGE_SIZE, shown.length - rows.length)}
              </button>
            </div>
          )}

          <dl className={styles.model}>
            <div>
              <dt>Модель</dt>
              <dd>
                SGP4{passes.data?.computed_at && ` · розраховано ${formatUtcStamp(new Date(passes.data.computed_at))}`}
              </dd>
            </div>
            <div>
              <dt>Пошук</dt>
              <dd>крок 60 с · бісекція до 1 с</dd>
            </div>
            <div>
              <dt>Яскравість</dt>
              <dd>за стандартною величиною, відстанню і фазовим кутом</dd>
            </div>
          </dl>
        </section>

        <div className={styles.sky}>
          {fixedAt ? (
            <SkyDome lat={location.lat} lon={location.lon} locationName={location.name} at={fixedAt} />
          ) : selected && at && visible ? (
            <SkyDome
              key={selected.id}
              lat={location.lat}
              lon={location.lon}
              locationName={location.name}
              at={at}
              track={track.data}
              visibleFrom={visible.from}
              visibleTo={visible.to}
            />
          ) : (
            <p className={styles.skyEmpty}>Тут з'явиться купол неба з траєкторією обраного прольоту.</p>
          )}
          {track.isError && <p className={styles.error}>Не вдалося отримати траєкторію прольоту.</p>}
        </div>
      </div>
    </div>
  );
}
