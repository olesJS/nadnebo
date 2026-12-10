import { useCallback, useMemo, useSyncExternalStore } from "react";
import { useMe } from "../../api/auth";
import { useLocations } from "../../api/locations";
import { parseChoice, resolveActiveLocation, type LocationChoice } from "../../lib/activeLocation";

const STORAGE_KEY = "nadnebo.location";
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("storage", listener); // another tab
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

const read = () => window.localStorage.getItem(STORAGE_KEY);

function write(choice: LocationChoice) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(choice));
  listeners.forEach((listener) => listener());
}

/** The location shared by the header, the home page and the passes page. */
export function useActiveLocation() {
  const me = useMe();
  const signedIn = !!me.data;
  const saved = useLocations(signedIn);
  const raw = useSyncExternalStore(subscribe, read);
  const choice = useMemo(() => parseChoice(raw), [raw]);

  const list = signedIn ? saved.data : undefined;
  const { id, name, lat, lon } = resolveActiveLocation(list ?? [], choice);
  const location = useMemo(() => ({ id, name, lat, lon }), [id, name, lat, lon]);

  const selectSaved = useCallback((locationId: number) => write({ ...parseChoice(read()), locationId }), []);
  const selectPoint = useCallback((point: { lat: number; lon: number }) => write({ locationId: null, point }), []);

  return {
    location,
    /** False until we know whether the visitor has saved locations. */
    ready: !me.isPending && !(signedIn && saved.isPending),
    signedIn,
    saved: list ?? [],
    savedFailed: signedIn && saved.isError,
    selectSaved,
    selectPoint,
  };
}
