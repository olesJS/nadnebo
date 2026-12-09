import {
  BufferAttribute,
  BufferGeometry,
  CanvasTexture,
  Color,
  Line,
  LineBasicMaterial,
  Points,
  PointsMaterial,
  Vector3,
  type Camera,
  type Scene,
} from "three";
import { ISS_NORAD_ID, stateAt, trackAround, type SatelliteState, type TrackedSatellite } from "../../lib/orbit";

const EARTH_RADIUS_KM = 6371; // mean radius: converts km to the library's altitude in globe radii
const POINT_PX = 5;
const SELECTED_PX = 15;
const PICK_RADIUS_PX = 10;
const TRACK_RECOMPUTE_MS = 30_000;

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

function disposeObject(object: Points | Line) {
  object.removeFromParent();
  object.geometry.dispose();
  const material = object.material as PointsMaterial | LineBasicMaterial;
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
 * ring and the ISS ground-relative track.
 */
export function createSatelliteLayer({ scene, globeRadius, getCoords, colors, satellites }: SatelliteLayerOptions) {
  const points = pointsObject(satellites.length, colors.point, POINT_PX, false);
  const ring = pointsObject(1, colors.accent, SELECTED_PX, true);
  ring.visible = false;
  const track = new Line(new BufferGeometry(), new LineBasicMaterial({ color: new Color(colors.accent) }));
  track.frustumCulled = false;
  scene.add(points, ring, track);

  const iss = satellites.find((s) => s.noradId === ISS_NORAD_ID);
  let trackAt = Number.NEGATIVE_INFINITY;
  const positions: (Vector3 | null)[] = satellites.map(() => null);

  const toWorld = (state: SatelliteState) => {
    const { x, y, z } = getCoords(state.lat, state.lon, state.altKm / EARTH_RADIUS_KM);
    return new Vector3(x, y, z);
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

      if (iss && Math.abs(at.getTime() - trackAt) >= TRACK_RECOMPUTE_MS) {
        trackAt = at.getTime();
        track.geometry.dispose();
        track.geometry = new BufferGeometry().setFromPoints(trackAround(iss, at).map(toWorld));
      }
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
    },
  };
}

export type SatelliteLayer = ReturnType<typeof createSatelliteLayer>;
