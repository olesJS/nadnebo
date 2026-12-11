import type { ReactNode } from "react";
import type { PublicObservation } from "../../api/journal";
import { observationTitle } from "../../lib/journal";
import { formatLocalFullDate, formatLocalTime, formatUtcStamp, localZoneAbbr } from "../../lib/time";
import shared from "../clubs/clubs.module.css";
import styles from "./journal.module.css";

type Props = {
  record: PublicObservation;
  /** Shown next to the title, e.g. the moderation status. */
  status?: string;
  /** Show who wrote the record (the feed and the queue). */
  withAuthor?: boolean;
  children?: ReactNode;
};

/** One journal record: object, time, place, rating, notes and photos. */
export function Entry({ record, status, withAuthor, children }: Props) {
  const at = new Date(record.observed_at);
  const title = observationTitle(record);
  return (
    <li className={styles.entry}>
      <div className={`${shared.row} ${shared.between}`}>
        <h2 className={styles.name}>{title}</h2>
        {status && <span className={styles.status}>{status}</span>}
      </div>
      <div className={shared.meta}>
        <span>
          {formatLocalFullDate(at)} {formatLocalTime(at)} {localZoneAbbr(at)} · {formatUtcStamp(at)}
        </span>
        {record.norad_id !== null && (
          <span>
            <b>NORAD</b>
            {record.norad_id}
          </span>
        )}
        {record.location_name && <span>{record.location_name}</span>}
        {record.rating !== null && (
          <span>
            <b>оцінка</b>
            {record.rating}/5
          </span>
        )}
        {withAuthor && (
          <span>
            <b>автор</b>
            {record.author}
          </span>
        )}
      </div>
      {record.satellite_name && record.object_text && <p className={shared.text}>{record.object_text}</p>}
      {record.notes && <p className={shared.text}>{record.notes}</p>}
      {record.photos.length > 0 && (
        <div className={styles.photos}>
          {record.photos.map((photo, i) => (
            <a key={photo.id} href={photo.url} target="_blank" rel="noreferrer">
              <img src={photo.url} alt={`${title}, фото ${i + 1}`} loading="lazy" />
            </a>
          ))}
        </div>
      )}
      {children}
    </li>
  );
}
