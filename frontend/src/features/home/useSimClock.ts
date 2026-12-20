import { useCallback, useEffect, useState } from "react";

export const SLIDER_LIMIT_MIN = 12 * 60;
const RENDER_TICK_MS = 1000;

type ClockState = {
  shiftMs: number; // simulated − real time while playing
  frozenAt: number | null; // simulated time while paused
};

/**
 * Time shown on the home page: real time shifted by the slider, or frozen by "pause".
 * `getTime` is for animation loops, `now` and `realNow` (1 s steps) are for rendering.
 */
export function useSimClock() {
  const [clock, setClock] = useState<ClockState>({ shiftMs: 0, frozenAt: null });
  const [realNow, setRealNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setRealNow(Date.now()), RENDER_TICK_MS);
    return () => window.clearInterval(timer);
  }, []);

  const getTime = useCallback(() => new Date(clock.frozenAt ?? Date.now() + clock.shiftMs), [clock]);

  const now = clock.frozenAt ?? realNow + clock.shiftMs;
  const offsetMin = Math.round((now - realNow) / 60_000);

  const setOffsetMin = useCallback((minutes: number) => {
    const shiftMs = minutes * 60_000;
    setClock((c) => ({ shiftMs, frozenAt: c.frozenAt === null ? null : Date.now() + shiftMs }));
  }, []);

  const togglePlay = useCallback(() => {
    setClock((c) =>
      c.frozenAt === null
        ? { ...c, frozenAt: Date.now() + c.shiftMs }
        : { shiftMs: c.frozenAt - Date.now(), frozenAt: null },
    );
    setRealNow(Date.now());
  }, []);

  // Back to the real time: no shift, playing.
  const goLive = useCallback(() => {
    setClock({ shiftMs: 0, frozenAt: null });
    setRealNow(Date.now());
  }, []);

  return {
    now: new Date(now),
    realNow: new Date(realNow),
    getTime,
    offsetMin,
    playing: clock.frozenAt === null,
    isLive: clock.frozenAt === null && clock.shiftMs === 0,
    setOffsetMin,
    togglePlay,
    goLive,
  };
}

export type SimClock = ReturnType<typeof useSimClock>;
