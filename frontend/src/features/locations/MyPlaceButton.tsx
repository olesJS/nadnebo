import { useEffect, useRef, useState } from "react";
import {
  FAILURE_TEXT,
  GEOLOCATION_TIMEOUT_MS,
  failureFromCode,
  roundPoint,
  type GeoFailure,
} from "../../lib/geolocation";
import styles from "./LocationBar.module.css";

type State = { kind: "idle" } | { kind: "busy" } | { kind: "failed"; reason: GeoFailure };

/** Asks the browser for the position only when pressed, never on page load. */
export function MyPlaceButton({ onFound }: { onFound: (point: { lat: number; lon: number }) => void }) {
  const [state, setState] = useState<State>({ kind: "idle" });
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const locate = () => {
    if (!("geolocation" in navigator)) {
      setState({ kind: "failed", reason: "unsupported" });
      return;
    }
    setState({ kind: "busy" });
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (!alive.current) return;
        setState({ kind: "idle" });
        onFound(roundPoint({ lat: position.coords.latitude, lon: position.coords.longitude }));
      },
      (error) => {
        if (alive.current) setState({ kind: "failed", reason: failureFromCode(error.code) });
      },
      { timeout: GEOLOCATION_TIMEOUT_MS, maximumAge: 0, enableHighAccuracy: false },
    );
  };

  return (
    <>
      <button type="button" className={styles.button} onClick={locate} disabled={state.kind === "busy"}>
        {state.kind === "busy" ? "Визначаю…" : "Моє місце"}
      </button>
      {state.kind === "busy" && (
        <span className={styles.note} role="status">
          Дозвольте доступ у браузері, якщо він запитає.
        </span>
      )}
      {state.kind === "failed" && (
        <p className={styles.error} role="alert">
          {FAILURE_TEXT[state.reason]}
        </p>
      )}
    </>
  );
}
