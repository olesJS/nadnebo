import { useEffect, useState } from "react";
import { formatLocalTime, formatUtcTime, localZoneAbbr } from "../../lib/time";
import styles from "./AppShell.module.css";

export function Clock() {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), 10_000);
    return () => window.clearInterval(id);
  }, []);

  return (
    <div className={styles.clock}>
      <span>
        <time dateTime={now.toISOString()}>{formatLocalTime(now)}</time>
        <span className={styles.zone}>{localZoneAbbr(now)}</span>
      </span>
      <span>
        <time dateTime={now.toISOString()}>{formatUtcTime(now)}</time>
        <span className={styles.zone}>UTC</span>
      </span>
    </div>
  );
}
