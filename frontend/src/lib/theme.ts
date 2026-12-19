import { useSyncExternalStore } from "react";

export type Theme = "graphite" | "night";

const STORAGE_KEY = "nadnebo-theme";

/** Anything but the stored "night" means the default theme. */
export function parseTheme(value: string | null | undefined): Theme {
  return value === "night" ? "night" : "graphite";
}

const listeners = new Set<() => void>();

export function getTheme(): Theme {
  return parseTheme(document.documentElement.dataset.theme);
}

function apply(theme: Theme) {
  if (theme === "night") document.documentElement.dataset.theme = "night";
  else delete document.documentElement.dataset.theme;
}

export function setTheme(theme: Theme) {
  apply(theme);
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Private mode or storage disabled: the choice just lasts until reload.
  }
  listeners.forEach((listener) => listener());
}

/** Applies the stored theme; call before the first render so the page does not flash. */
export function initTheme() {
  try {
    apply(parseTheme(localStorage.getItem(STORAGE_KEY)));
  } catch {
    apply("graphite");
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, getTheme);
}
