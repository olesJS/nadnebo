// Geometry of the sky dome (SPEC §3 М3): azimuthal equidistant projection seen from below.
// Pure functions: computed once per (place, moment, track), never per animation frame.
import type { TrackPoint } from "../../api/passes";
import type { CatalogStar, ConstellationFigure } from "../../api/skyData";
import { skyFrame, starAltAz } from "../../lib/sky";

export const SIZE = 440;
const CENTER = SIZE / 2;
export const HORIZON_R = 200;
const DEG = Math.PI / 180;

/**
 * Zenith in the centre, r ∝ zenith distance; north up and east LEFT (looking up at the sky).
 * x = c − r·sin Az, y = c − r·cos Az, r = R·(90° − El)/90°.
 */
export function project(azDeg: number, elDeg: number): { x: number; y: number } {
  const r = (HORIZON_R * (90 - elDeg)) / 90;
  return { x: CENTER - r * Math.sin(azDeg * DEG), y: CENTER - r * Math.cos(azDeg * DEG) };
}

export const ringRadius = (elDeg: number) => (HORIZON_R * (90 - elDeg)) / 90;

const f1 = (v: number) => v.toFixed(1);

/** A filled circle as a path fragment, so that thousands of stars stay three <path> elements. */
function dot(x: number, y: number, r: number): string {
  return `M${f1(x - r)} ${f1(y)}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
}

// Labelled figures (DESIGN mockup "Прольоти"); the rest are drawn without names.
const LABELS: Record<string, string> = { UMa: "Велика Ведмедиця", Ori: "Оріон", Cas: "Кассіопея" };

export type SkyLayers = {
  bright: string;
  mid: string;
  faint: string;
  lines: string;
  labels: { id: string; text: string; x: number; y: number }[];
};

export function buildSky(
  stars: CatalogStar[],
  figures: ConstellationFigure[],
  at: Date,
  lat: number,
  lon: number,
): SkyLayers {
  const frame = skyFrame(at, lat, lon);
  const layers: SkyLayers = { bright: "", mid: "", faint: "", lines: "", labels: [] };

  for (const star of stars) {
    const { azDeg, elDeg } = starAltAz(star.ra, star.dec, frame);
    if (elDeg < 0) continue;
    const { x, y } = project(azDeg, elDeg);
    const r = Math.max(0.8, Math.min(4, 3.4 - 0.75 * star.mag)); // brighter = larger
    const d = dot(x, y, Number(r.toFixed(1)));
    if (star.mag < 1) layers.bright += d;
    else if (star.mag < 2.3) layers.mid += d;
    else layers.faint += d;
  }

  for (const figure of figures) {
    const visible: { x: number; y: number }[] = [];
    for (const line of figure.lines) {
      const points = line.map(([ra, dec]) => {
        const { azDeg, elDeg } = starAltAz(ra, dec, frame);
        return { ...project(azDeg, elDeg), up: elDeg > 0 };
      });
      for (let i = 1; i < points.length; i++) {
        const [a, b] = [points[i - 1], points[i]];
        if (a.up && b.up) layers.lines += `M${f1(a.x)} ${f1(a.y)}L${f1(b.x)} ${f1(b.y)}`;
      }
      visible.push(...points.filter((p) => p.up));
    }
    const text = LABELS[figure.id];
    const total = figure.lines.reduce((n, line) => n + line.length, 0);
    // Named only when most of the figure is above the horizon: label at the mean of its vertices.
    if (text && visible.length * 2 > total) {
      const x = visible.reduce((s, p) => s + p.x, 0) / visible.length;
      const y = visible.reduce((s, p) => s + p.y, 0) / visible.length;
      layers.labels.push({ id: figure.id, text, x: x + 8, y: y + 14 });
    }
  }
  return layers;
}

export type TrackSample = { t: number; x: number; y: number; az: number; el: number; mag: number | null; lit: boolean };

export type TrackGeometry = { samples: TrackSample[]; lit: string; dark: string };

/** Track from `/passes/{id}/track`: solid where the pass is visible (F8), dashed elsewhere. */
export function buildTrack(points: TrackPoint[], visibleFrom?: Date, visibleTo?: Date): TrackGeometry {
  const from = visibleFrom?.getTime() ?? -Infinity;
  const to = visibleTo?.getTime() ?? Infinity;
  const samples = points.map((p) => {
    const t = Date.parse(p.t);
    return { t, ...project(p.az, p.el), az: p.az, el: p.el, mag: p.mag, lit: t >= from && t <= to };
  });
  // One polyline per run of equal visibility, so that the dash pattern is not restarted per sample.
  let lit = "";
  let dark = "";
  let run = "";
  for (let i = 0; i < samples.length; i++) {
    const s = samples[i];
    const point = `${f1(s.x)} ${f1(s.y)}`;
    run += run ? `L${point}` : `M${point}`;
    const next = samples[i + 1];
    if (!next || next.lit !== s.lit) {
      if (next) run += `L${f1(next.x)} ${f1(next.y)}`; // join the two runs at the boundary
      if (s.lit) lit += run;
      else dark += run;
      run = "";
    }
  }
  return { samples, lit, dark };
}

/** Linear interpolation along the track at time `t` (ms); azimuth across north handled. */
export function sampleAt(samples: TrackSample[], t: number): TrackSample {
  if (t <= samples[0].t) return samples[0];
  const last = samples[samples.length - 1];
  if (t >= last.t) return last;
  let i = 1;
  while (samples[i].t < t) i++;
  const [a, b] = [samples[i - 1], samples[i]];
  const k = (t - a.t) / (b.t - a.t);
  const lerp = (u: number, v: number) => u + (v - u) * k;
  let dAz = b.az - a.az;
  if (dAz > 180) dAz -= 360;
  if (dAz < -180) dAz += 360;
  return {
    t,
    x: lerp(a.x, b.x),
    y: lerp(a.y, b.y),
    az: (a.az + dAz * k + 360) % 360,
    el: lerp(a.el, b.el),
    mag: a.mag !== null && b.mag !== null ? lerp(a.mag, b.mag) : (k < 0.5 ? a.mag : b.mag),
    lit: k < 0.5 ? a.lit : b.lit,
  };
}
