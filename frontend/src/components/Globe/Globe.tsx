import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactGlobe, { type GlobeMethods } from "react-globe.gl";
import styles from "./Globe.module.css";
import { createDayNightMaterial, disposeDayNightMaterial, setSunDirection } from "./dayNightMaterial";

export type GlobeLocation = { name: string; lat: number; lon: number };

type Props = {
  /** Subsolar point (`/sky/sun`), degrees; until it arrives the whole globe is lit. */
  sun?: { lat: number; lon: number } | null;
  /** Observer's location, shown as a marker; the camera starts above it. */
  location?: GlobeLocation | null;
};

const START_ALTITUDE = 2.2; // camera distance in globe radii
const MAX_PIXEL_RATIO = 2;
const TRANSPARENT = "rgba(0, 0, 0, 0)";

function cssVar(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** Marker DOM node; the layer positions it, styles come from the CSS module. */
function markerElement(d: object): HTMLElement {
  const el = document.createElement("div");
  el.className = styles.marker;
  const label = document.createElement("span");
  label.className = styles.markerLabel;
  label.textContent = (d as GlobeLocation).name;
  el.append(label);
  return el;
}

function setMarkerVisibility(el: HTMLElement, isVisible: boolean) {
  el.style.visibility = isVisible ? "visible" : "hidden"; // hidden behind the globe
}

/** Realistic Earth (SPEC §3 М1): NASA day/night textures blended at the terminator, atmosphere, location marker. */
export function Globe({ sun, location }: Props) {
  const globeRef = useRef<GlobeMethods>(undefined);
  const boxRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  const [ready, setReady] = useState(false);

  const material = useMemo(() => createDayNightMaterial(), []);
  useEffect(() => () => disposeDayNightMaterial(material), [material]);

  const atmosphereColor = useMemo(() => cssVar("--globe-atmosphere"), []);

  // Canvas follows the container size.
  useEffect(() => {
    const box = boxRef.current;
    if (!box) return;
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect;
      setSize({ width: Math.round(width), height: Math.round(height) });
    });
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

  // Sun direction in the globe's world frame: the library's own lat/lon → xyz mapping keeps the
  // shader consistent with the texture orientation.
  useEffect(() => {
    const globe = globeRef.current;
    if (!ready || !globe) return;
    setSunDirection(material, sun ? globe.getCoords(sun.lat, sun.lon) : null);
  }, [ready, sun, material]);

  const onGlobeReady = useCallback(() => {
    const globe = globeRef.current;
    if (!globe) return;
    globe.renderer().setPixelRatio(Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO));
    setReady(true);
  }, []);

  // Start above the location; the user is free to rotate afterwards.
  const startLat = location?.lat;
  const startLon = location?.lon;
  useEffect(() => {
    const globe = globeRef.current;
    if (!ready || !globe || startLat === undefined || startLon === undefined) return;
    globe.pointOfView({ lat: startLat, lng: startLon, altitude: START_ALTITUDE });
  }, [ready, startLat, startLon]);

  const markers = useMemo(() => (location ? [location] : []), [location]);

  return (
    <div ref={boxRef} className={styles.box}>
      {size && (
        <ReactGlobe
          ref={globeRef}
          width={size.width}
          height={size.height}
          backgroundColor={TRANSPARENT}
          globeMaterial={material}
          showAtmosphere
          atmosphereColor={atmosphereColor}
          atmosphereAltitude={0.15}
          htmlElementsData={markers}
          htmlLat="lat"
          htmlLng="lon"
          htmlElement={markerElement}
          htmlElementVisibilityModifier={setMarkerVisibility}
          rendererConfig={{ antialias: true, powerPreference: "high-performance" }}
          onGlobeReady={onGlobeReady}
        />
      )}
    </div>
  );
}
