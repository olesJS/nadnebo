// "My place": rounding of browser coordinates and the explanation for each failure.

export const MY_PLACE_NAME = "Моє місце";
export const GEOLOCATION_TIMEOUT_MS = 10_000;

export type GeoFailure = "denied" | "unavailable" | "timeout" | "unsupported";

/** Coordinates are rounded to 0.1° (about 11 km): enough for passes, and the exact spot is not stored. */
export function roundToTenth(value: number): number {
  const rounded = Math.round(value * 10) / 10;
  return Object.is(rounded, -0) ? 0 : rounded;
}

export function roundPoint(point: { lat: number; lon: number }) {
  return { lat: roundToTenth(point.lat), lon: roundToTenth(point.lon) };
}

/** Maps a GeolocationPositionError code (1 denied, 2 unavailable, 3 timeout). */
export function failureFromCode(code: number): GeoFailure {
  if (code === 1) return "denied";
  if (code === 3) return "timeout";
  return "unavailable";
}

export const FAILURE_TEXT: Record<GeoFailure, string> = {
  denied: "Доступ до місця заборонено в браузері. Дозвольте його в налаштуваннях сайту або введіть координати вручну.",
  unavailable: "Не вдалося визначити місце: пристрій не дав координат. Введіть їх вручну.",
  timeout: "Місце не визначилось за 10 секунд. Спробуйте ще раз або введіть координати вручну.",
  unsupported: "Цей браузер не вміє визначати місце. Введіть координати вручну.",
};
