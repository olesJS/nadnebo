import {
  BufferAttribute,
  BufferGeometry,
  CanvasTexture,
  Color,
  Line,
  LineBasicMaterial,
  LineLoop,
  Mesh,
  MeshBasicMaterial,
  Points,
  PointsMaterial,
  DoubleSide,
  Vector3,
  type Camera,
  type Scene,
} from "three";
import { footprintAngleRad, footprintCircle } from "../../lib/footprint";
import { ISS_NORAD_ID, stateAt, trackAround, type SatelliteState, type TrackedSatellite } from "../../lib/orbit";

const EARTH_RADIUS_KM = 6371; // mean radius: converts km to the library's altitude in globe radii
const POINT_PX = 5;
const SELECTED_PX = 15;
const PICK_RADIUS_PX = 10;
const TRACK_RECOMPUTE_MS = 30_000;
const FOOTPRINT_INTERVAL_MS = 500; // the visibility circle is redrawn at most twice a second
const FOOTPRINT_FILL_OPACITY = 0.08; // F17 fill stays under 10 %
const FOOTPRINT_RINGS = [0.5, 1]; // fractions of the radius: keeps the fill on the sphere for wide circles
const FOOTPRINT_POINTS = 72;
const TRACK_POINTS = 180; // per half of the ±1 revolution
const SURFACE_LIFT = 0.002; // globe radii: lines sit just above the texture

type Xyz = { x: number; y: number; z: number };

export type LayerColors = { point: string; accent: string };

export type SatelliteLayerOptions = {
  scene: Scene;
  globeRadius: number;
  /** The library's own lat/lon/altitude → world mapping. */
  getCoords: (lat: number, lng: number, altitude?: number) => Xyz;
  colors: LayerColors;
  satellites: TrackedSatellite[];
};

/** Round dot, or a ring when `ring` is true, as a point sprite. */
function spriteTexture(ring: boolean): CanvasTexture {
  const size = 64;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext("2d")!;
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, size / 2 - (ring ? 5 : 1), 0, 2 * Math.PI);
  if (ring) {
    ctx.strokeStyle = "white"; // alpha mask only, tinted by the material
    ctx.lineWidth = 8;
    ctx.stroke();
  } else {
    ctx.fillStyle = "white";
    ctx.fill();
  }
  return new CanvasTexture(canvas);
}

function pointsObject(count: number, color: string, sizePx: number, ring: boolean): Points {
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(new Float32Array(count * 3), 3));
  const material = new PointsMaterial({
    color: new Color(color),
    size: sizePx,
    sizeAttenuation: false,
    map: spriteTexture(ring),
    alphaTest: 0.5,
  });
  const points = new Points(geometry, material);
  points.frustumCulled = false; // positions change every tick, the bounding sphere is not kept
  return points;
}

function disposeObject(object: Points | Line | Mesh) {
  object.removeFromParent();
  object.geometry.dispose();
  const material = object.material as PointsMaterial | LineBasicMaterial | MeshBasicMaterial;
  if ("map" in material) material.map?.dispose();
  material.dispose();
}

/** Whether the globe hides `target` from `eye`. */
function behindGlobe(eye: Vector3, target: Vector3, radius: number): boolean {
  const direction = target.clone().sub(eye);
  const t = -eye.dot(direction) / direction.lengthSq(); // closest approach to the globe centre
  return t > 0 && t < 1 && eye.clone().addScaledVector(direction, t).length() < radius;
}

/**
 * All satellites as one `Points` object updated in place (no React re-renders), the selection
 * ring, and the track and visibility footprint (F17) of the selected satellite (the ISS by default).
 */
export function createSatelliteLayer({ scene, globeRadius, getCoords, colors, satellites }: SatelliteLayerOptions) {
  const points = pointsObject(satellites.length, colors.point, POINT_PX, false);
  const ring = pointsObject(1, colors.accent, SELECTED_PX, true);
  ring.visible = false;
  const track = new Line(new BufferGeometry(), new LineBasicMaterial({ color: new Color(colors.accent) }));
  track.frustumCulled = false;
  const outline = new LineLoop(new BufferGeometry(), new LineBasicMaterial({ color: new Color(colors.accent) }));
  const fill = new Mesh(
    new BufferGeometry(),
    new MeshBasicMaterial({
      color: new Color(colors.accent),
      transparent: true,
      opacity: FOOTPRINT_FILL_OPACITY,
      depthWrite: false,
      side: DoubleSide,
    }),
  );
  outline.frustumCulled = fill.frustumCulled = false;
  scene.add(points, ring, track, outline, fill);

  const iss = satellites.find((s) => s.noradId === ISS_NORAD_ID);
  let trackAt = Number.NEGATIVE_INFINITY;
  let trackedId: number | null = null;
  let footprintAt = Number.NEGATIVE_INFINITY;
  const positions: (Vector3 | null)[] = satellites.map(() => null);

  const toWorld = (state: SatelliteState) => {
    const { x, y, z } = getCoords(state.lat, state.lon, state.altKm / EARTH_RADIUS_KM);
    return new Vector3(x, y, z);
  };

  const surface = (lat: number, lon: number) => {
    const { x, y, z } = getCoords(lat, lon, SURFACE_LIFT);
    return new Vector3(x, y, z);
  };

  /** Circle and fill (triangle fan over concentric rings) of the visibility zone around the sub-satellite point. */
  const drawFootprint = (state: SatelliteState) => {
    const angle = footprintAngleRad(state.altKm); // F17
    const rings = FOOTPRINT_RINGS.map((f) => footprintCircle(state.lat, state.lon, angle * f, FOOTPRINT_POINTS));
    const vertices = [surface(state.lat, state.lon), ...rings.flat().map((p) => surface(p.lat, p.lon))];
    const n = FOOTPRINT_POINTS;
    const index: number[] = [];
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      index.push(0, 1 + i, 1 + j); // centre → first ring
      for (let r = 1; r < rings.length; r++) {
        const a = 1 + (r - 1) * n;
        const b = 1 + r * n;
        index.push(a + i, b + i, b + j, a + i, b + j, a + j);
      }
    }
    outline.geometry.dispose();
    outline.geometry = new BufferGeometry().setFromPoints(vertices.slice(1 + (rings.length - 1) * n));
    fill.geometry.dispose();
    fill.geometry = new BufferGeometry().setFromPoints(vertices).setIndex(index);
  };

  return {
    update(at: Date, selectedId: number | null) {
      const attribute = points.geometry.getAttribute("position") as BufferAttribute;
      ring.visible = false;
      satellites.forEach((satellite, i) => {
        const state = stateAt(satellite, at);
        const world = state && toWorld(state);
        positions[i] = world;
        // A failed propagation is parked in the globe centre, where it cannot be seen.
        attribute.setXYZ(i, world?.x ?? 0, world?.y ?? 0, world?.z ?? 0);
        if (world && satellite.noradId === selectedId) {
          const ringPosition = ring.geometry.getAttribute("position") as BufferAttribute;
          ringPosition.setXYZ(0, world.x, world.y, world.z);
          ringPosition.needsUpdate = true;
          ring.visible = true;
        }
      });
      attribute.needsUpdate = true;

      const target = satellites.find((s) => s.noradId === selectedId) ?? iss;
      if (!target) return;
      const targetChanged = target.noradId !== trackedId;
      if (targetChanged || Math.abs(at.getTime() - trackAt) >= TRACK_RECOMPUTE_MS) {
        trackedId = target.noradId;
        trackAt = at.getTime();
        // ±1 revolution; the step scales with the period so a GEO track costs as much as a LEO one.
        const halfSpanMin = target.periodMin;
        const stepS = (halfSpanMin * 60) / TRACK_POINTS;
        track.geometry.dispose();
        track.geometry = new BufferGeometry().setFromPoints(
          trackAround(target, at, halfSpanMin, stepS).map(toWorld),
        );
      }
      const now = Date.now();
      if (targetChanged || now - footprintAt >= FOOTPRINT_INTERVAL_MS) {
        footprintAt = now;
        const state = stateAt(target, at);
        outline.visible = fill.visible = state !== null;
        if (state) drawFootprint(state);
      }
    },

    /** Canvas pixel of every satellite of `ids` (`null` when hidden behind the globe or not propagated). */
    project(ids: number[], camera: Camera, width: number, height: number): Map<number, { x: number; y: number } | null> {
      const wanted = new Set(ids);
      const result = new Map<number, { x: number; y: number } | null>();
      positions.forEach((world, i) => {
        const id = satellites[i].noradId;
        if (!wanted.has(id)) return;
        if (!world || behindGlobe(camera.position, world, globeRadius)) return void result.set(id, null);
        const ndc = world.clone().project(camera);
        result.set(id, { x: ((ndc.x + 1) / 2) * width, y: ((1 - ndc.y) / 2) * height });
      });
      return result;
    },

    /** NORAD id of the visible satellite nearest to a canvas pixel, or `null`. */
    pick(x: number, y: number, camera: Camera, width: number, height: number): number | null {
      let best: number | null = null;
      let bestDistance = PICK_RADIUS_PX;
      positions.forEach((world, i) => {
        if (!world || behindGlobe(camera.position, world, globeRadius)) return;
        const ndc = world.clone().project(camera);
        const distance = Math.hypot(((ndc.x + 1) / 2) * width - x, ((1 - ndc.y) / 2) * height - y);
        if (distance < bestDistance) {
          bestDistance = distance;
          best = satellites[i].noradId;
        }
      });
      return best;
    },

    dispose() {
      disposeObject(points);
      disposeObject(ring);
      disposeObject(track);
      disposeObject(outline);
      disposeObject(fill);
    },
  };
}

export type SatelliteLayer = ReturnType<typeof createSatelliteLayer>;
