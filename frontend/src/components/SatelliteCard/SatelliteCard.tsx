import { useEffect, useState } from "react";
import { elementsAgeDays, isStale, stateAt, type TrackedSatellite } from "../../lib/orbit";
import styles from "./SatelliteCard.module.css";

type Props = { satellite: TrackedSatellite; onClose: () => void };

const REFRESH_MS = 1000;

const number = (digits: number) =>
  new Intl.NumberFormat("uk-UA", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const whole = number(0);
const oneDigit = number(1);
const twoDigits = number(2);

function formatAge(days: number): string {
  const hours = Math.max(0, Math.round(days * 24));
  return hours < 48 ? `${hours} год` : `${oneDigit.format(days)} доби`;
}

/** Card of the satellite clicked on the globe (SPEC §3 М1). */
export function SatelliteCard({ satellite, onClose }: Props) {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), REFRESH_MS);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const state = stateAt(satellite, now);
  const stale = isStale(satellite.epoch, now);

  return (
    <aside className={styles.card} aria-label={`Супутник ${satellite.name}`}>
      <header className={styles.head}>
        <h2 className={styles.name}>{satellite.name}</h2>
        <button type="button" className={styles.close} onClick={onClose}>
          Закрити
        </button>
      </header>
      <dl className={styles.list}>
        <Item label="NORAD" value={String(satellite.noradId)} />
        <Item label="Висота" value={state ? `${whole.format(state.altKm)} км` : "—"} />
        <Item label="Швидкість" value={state ? `${twoDigits.format(state.speedKmS)} км/с` : "—"} />
        <Item label="Нахил" value={`${twoDigits.format(satellite.inclinationDeg)}°`} />
        <Item label="Період" value={`${oneDigit.format(satellite.periodMin)} хв`} />
        <Item label="Вік даних" value={formatAge(elementsAgeDays(satellite.epoch, now))} />
      </dl>
      {stale && <p className={styles.stale}>Орбітальні дані застарілі (понад 14 діб): положення неточне.</p>}
    </aside>
  );
}

function Item({ label, value }: { label: string; value: string }) {
  return (
    <div className={styles.item}>
      <dt className="label">{label}</dt>
      <dd className="mono">{value}</dd>
    </div>
  );
}
