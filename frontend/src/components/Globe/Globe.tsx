import { useCallback, useEffect, useMemo, useRef, useState, type PointerEvent } from "react";
import ReactGlobe, { type GlobeMethods } from "react-globe.gl";
import type { TrackedSatellite } from "../../lib/orbit";
import { useTheme } from "../../lib/theme";
import styles from "./Globe.module.css";
import { createDayNightMaterial, disposeDayNightMaterial, setRedMode, setSunDirection } from "./dayNightMaterial";
import { createSatelliteLayer, type SatelliteLayer } from "./satelliteLayer";

export type GlobeLocation = { name: string; lat: number; lon: number };

type Props = {
  /** Subsolar point (`/sky/sun`), degrees; until it arrives the whole globe is lit. */
  sun?: { lat: number; lon: number } | null;
  /** Observer's location, shown as a marker; the camera starts above it. */
  location?: GlobeLocation | null;
  /** Satellites drawn at their current positions; the selected one (the ISS by default) gets its track and visibility zone. */
  satellites?: TrackedSatellite[];
  selectedId?: number | null;
  /** Clock the satellites are drawn at; a new function means the time has jumped. */
  getTime?: () => Date;
  /** Click on a satellite, or `null` for a click on empty space. */
  onSelect?: (noradId: number | null) => void;
};

const START_ALTITUDE = 2.2; // camera distance in globe radii
const MAX_PIXEL_RATIO = 2;
const TRANSPARENT = "rgba(0, 0, 0, 0)";
const TICK_MS = 100; // satellite positions, ~10 times per second
const CLICK_SLOP_PX = 4; // a longer pointer travel is a drag that rotates the globe

const systemTime = () => new Date();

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

/**
 * Realistic Earth (SPEC §3 М1): NASA day/night textures blended at the terminator, atmosphere,
 * location marker, satellites, and the track and visibility zone of the selected one.
 */
export function Globe({ sun, location, satellites, selectedId = null, getTime = systemTime, onSelect }: Props) {
  const globeRef = useRef<GlobeMethods>(undefined);
  const boxRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  const [ready, setReady] = useState(false);

  const material = useMemo(() => createDayNightMaterial(), []);
  useEffect(() => () => disposeDayNightMaterial(material), [material]);

  const theme = useTheme();
  // The tokens change with the theme; the canvas colours are read again then.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const atmosphereColor = useMemo(() => cssVar("--globe-atmosphere"), [theme]);
  useEffect(() => setRedMode(material, theme === "night"), [material, theme]);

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

  const layerRef = useRef<SatelliteLayer>(null);
  const selectedRef = useRef(selectedId);
  const getTimeRef = useRef(getTime);

  useEffect(() => {
    const globe = globeRef.current;
    if (!ready || !globe || !satellites?.length) return;
    const layer = createSatelliteLayer({
      scene: globe.scene(),
      globeRadius: globe.getGlobeRadius(),
      getCoords: (lat, lng, altitude) => globe.getCoords(lat, lng, altitude),
      colors: { point: cssVar("--ink"), accent: cssVar("--accent") }, // re-created on theme change
      satellites,
    });
    layerRef.current = layer;
    const tick = () => layer.update(getTimeRef.current(), selectedRef.current);
    tick();
    const timer = window.setInterval(tick, TICK_MS);
    return () => {
      window.clearInterval(timer);
      layer.dispose();
      layerRef.current = null;
    };
  }, [ready, satellites, theme]);

  useEffect(() => {
    selectedRef.current = selectedId;
    getTimeRef.current = getTime;
    layerRef.current?.update(getTime(), selectedId);
  }, [selectedId, getTime]);

  // Permanent labels of featured satellites: DOM nodes moved on every tick and camera move.
  const labelRefs = useRef(new Map<number, HTMLSpanElement>());
  const featured = useMemo(() => (satellites ?? []).filter((s) => s.isFeatured), [satellites]);
  const placeLabels = useCallback(() => {
    const layer = layerRef.current;
    const globe = globeRef.current;
    if (!layer || !globe || !size) return;
    const spots = layer.project(
      featured.map((s) => s.noradId),
      globe.camera(),
      size.width,
      size.height,
    );
    labelRefs.current.forEach((el, id) => {
      const spot = spots.get(id);
      el.style.visibility = spot ? "visible" : "hidden";
      if (spot) el.style.transform = `translate(${Math.round(spot.x + 8)}px, ${Math.round(spot.y - 8)}px)`;
    });
  }, [featured, size]);
  useEffect(() => {
    if (!ready || featured.length === 0) return;
    const controls = globeRef.current?.controls();
    controls?.addEventListener("change", placeLabels);
    const timer = window.setInterval(placeLabels, TICK_MS);
    placeLabels();
    return () => {
      controls?.removeEventListener("change", placeLabels);
      window.clearInterval(timer);
    };
  }, [ready, featured, placeLabels]);

  const pointerDown = useRef<{ x: number; y: number } | null>(null);

  /** Pointer position over the canvas, in CSS pixels. */
  const canvasPoint = (event: PointerEvent<HTMLDivElement>) => {
    const rect = event.currentTarget.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  };

  const pickAt = (x: number, y: number) =>
    size && globeRef.current && layerRef.current
      ? layerRef.current.pick(x, y, globeRef.current.camera(), size.width, size.height)
      : null;

  const onPointerUp = (event: PointerEvent<HTMLDivElement>) => {
    const start = pointerDown.current;
    pointerDown.current = null;
    const { x, y } = canvasPoint(event);
    if (!start || Math.hypot(x - start.x, y - start.y) > CLICK_SLOP_PX) return;
    onSelect?.(pickAt(x, y));
  };

  const onPointerMove = (event: PointerEvent<HTMLDivElement>) => {
    if (event.buttons) return; // dragging
    const { x, y } = canvasPoint(event);
    event.currentTarget.style.cursor = pickAt(x, y) === null ? "" : "pointer";
  };

  const markers = useMemo(() => (location ? [location] : []), [location]);

  return (
    <div
      ref={boxRef}
      className={styles.box}
      onPointerDown={(event) => {
        pointerDown.current = canvasPoint(event);
      }}
      onPointerUp={onPointerUp}
      onPointerMove={onPointerMove}
    >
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
      {featured.map((s) => (
        <span
          key={s.noradId}
          ref={(el) => {
            if (el) labelRefs.current.set(s.noradId, el);
            else labelRefs.current.delete(s.noradId);
          }}
          className={styles.satLabel}
        >
          {s.name}
        </span>
      ))}
    </div>
  );
}
