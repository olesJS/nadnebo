import { useEffect, useMemo, useRef, useState } from "react";
import type { TrackPoint } from "../../api/passes";
import { useConstellations, useStarCatalog } from "../../api/skyData";
import { formatAzimuth, formatMagnitude } from "../../lib/format";
import { formatLocalStamp, formatLocalTime, formatLocalTimeSeconds } from "../../lib/time";
import { buildSky, buildTrack, HORIZON_R, ringRadius, sampleAt, SIZE, type TrackSample } from "./skyMap";
import styles from "./SkyDome.module.css";

type Props = {
  lat: number;
  lon: number;
  locationName: string;
  /** Moment for the star positions: the pass culmination (SPEC §3 М3). */
  at: Date;
  track?: TrackPoint[];
  /** Visible part of the pass (F8); outside it the track is dashed and shows "не видно". */
  visibleFrom?: Date;
  visibleTo?: Date;
};

const PLAYBACK_MS = 12_000; // one run of the pass, whatever its real length
const C = SIZE / 2;

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const dotRadius = (mag: number | null) => (mag === null ? 3 : Math.max(3, Math.min(7, 7 - mag)));

export function SkyDome({ lat, lon, locationName, at, track, visibleFrom, visibleTo }: Props) {
  const stars = useStarCatalog();
  const figures = useConstellations();
  const sky = useMemo(
    () => (stars.data && figures.data ? buildSky(stars.data, figures.data, at, lat, lon) : null),
    [stars.data, figures.data, at, lat, lon],
  );
  const path = useMemo(
    () => (track && track.length > 1 ? buildTrack(track, visibleFrom, visibleTo) : null),
    [track, visibleFrom, visibleTo],
  );
  const [playing, setPlaying] = useState(() => !reducedMotion());

  const dot = useRef<SVGCircleElement>(null);
  const readout = useRef<{ time: HTMLElement | null; az: HTMLElement | null; el: HTMLElement | null; mag: HTMLElement | null }>(
    { time: null, az: null, el: null, mag: null },
  );
  const progress = useRef(0); // 0..1 along the pass, kept across pause and play

  // The moving point and the readout are written straight to the DOM: no React render per frame.
  useEffect(() => {
    if (!path) return;
    const { samples } = path;
    const t0 = samples[0].t;
    const span = samples[samples.length - 1].t - t0;
    const draw = (s: TrackSample) => {
      dot.current?.setAttribute("cx", s.x.toFixed(1));
      dot.current?.setAttribute("cy", s.y.toFixed(1));
      dot.current?.setAttribute("r", String(dotRadius(s.lit ? s.mag : null)));
      const r = readout.current;
      if (r.time) r.time.textContent = formatLocalTimeSeconds(new Date(s.t));
      if (r.az) r.az.textContent = formatAzimuth(s.az);
      if (r.el) r.el.textContent = `${s.el.toFixed(1)}°`;
      if (r.mag) r.mag.textContent = s.lit ? formatMagnitude(s.mag) : "не видно";
    };
    draw(sampleAt(samples, t0 + progress.current * span));
    if (!playing) return;

    let frame = 0;
    let last = performance.now();
    const tick = (now: number) => {
      progress.current = (progress.current + (now - last) / PLAYBACK_MS) % 1;
      last = now;
      draw(sampleAt(samples, t0 + progress.current * span));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [path, playing]);

  const start = path?.samples[0];
  const catalogFailed = stars.isError || figures.isError;

  return (
    <figure className={styles.dome}>
      <div className={styles.head}>
        <figcaption className={styles.caption}>
          Небо · {locationName} · <span className={styles.num}>{formatLocalStamp(at)}</span>
        </figcaption>
        {path && (
          <button type="button" className={styles.button} onClick={() => setPlaying((p) => !p)}>
            {playing ? "Пауза" : "Відтворити"}
          </button>
        )}
      </div>

      <svg
        className={styles.svg}
        viewBox={`0 0 ${SIZE} ${SIZE}`}
        role="img"
        aria-label={`Карта неба над локацією ${locationName} на ${formatLocalStamp(at)}${path ? " з траєкторією прольоту" : ""}`}
      >
        <circle className={styles.horizon} cx={C} cy={C} r={HORIZON_R} />
        <circle className={styles.ring} cx={C} cy={C} r={ringRadius(30)} />
        <circle className={styles.ring} cx={C} cy={C} r={ringRadius(60)} />
        <path className={styles.cross} d={`M${C} ${C - HORIZON_R}V${C + HORIZON_R}M${C - HORIZON_R} ${C}H${C + HORIZON_R}`} />
        {sky && (
          <>
            <path className={styles.lines} d={sky.lines} />
            <path className={styles.faint} d={sky.faint} />
            <path className={styles.mid} d={sky.mid} />
            <path className={styles.bright} d={sky.bright} />
            {sky.labels.map((l) => (
              <text key={l.id} className={styles.label} x={l.x} y={l.y}>
                {l.text}
              </text>
            ))}
          </>
        )}
        {path && start && (
          <>
            <path className={styles.trackDark} d={path.dark} />
            <path className={styles.track} d={path.lit} />
            <circle className={styles.start} cx={start.x} cy={start.y} r={3.5} />
            <circle ref={dot} className={styles.sat} cx={start.x} cy={start.y} r={3} />
          </>
        )}
        <text className={styles.cardinal} x={C} y={14}>Пн</text>
        <text className={styles.cardinal} x={C} y={SIZE - 4}>Пд</text>
        <text className={styles.cardinal} x={10} y={C + 4}>Сх</text>
        <text className={styles.cardinal} x={SIZE - 10} y={C + 4}>Зх</text>
      </svg>

      {path && (
        <dl className={styles.readout}>
          <div>
            <dt>Час</dt>
            <dd ref={(el) => void (readout.current.time = el)}>—</dd>
          </div>
          <div>
            <dt>Азимут</dt>
            <dd ref={(el) => void (readout.current.az = el)}>—</dd>
          </div>
          <div>
            <dt>Елевація</dt>
            <dd ref={(el) => void (readout.current.el = el)}>—</dd>
          </div>
          <div>
            <dt>mag</dt>
            <dd ref={(el) => void (readout.current.mag = el)}>—</dd>
          </div>
        </dl>
      )}

      <p className={styles.note}>
        Погляд угору: північ угорі, схід ліворуч. Зорі до 4 mag на {formatLocalTime(at)} за київським часом.
        {path && " Суцільна лінія — проліт видно, пунктир — не видно (супутник у тіні Землі або небо ще світле); кружечок — точка появи."}
      </p>
      {stars.isPending && <p className={styles.note}>Завантаження каталогу зір…</p>}
      {catalogFailed && <p className={styles.error}>Не вдалося завантажити каталог зір. Оновіть сторінку.</p>}
    </figure>
  );
}
