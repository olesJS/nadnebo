// Pure helpers of the observation journal.
import { fromKyivInput, toKyivInput } from "./time.ts";

export const MAX_PHOTOS = 3;
export const MAX_PHOTO_BYTES = 8 * 1024 * 1024;
export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];

/** Why a chosen set of files cannot be uploaded, or null. The server checks the content again. */
export function photoProblem(files: { name: string; size: number; type: string }[], existing: number): string | null {
  if (existing + files.length > MAX_PHOTOS) return `Не більше ${MAX_PHOTOS} фото на запис`;
  for (const file of files) {
    if (!PHOTO_TYPES.includes(file.type)) return `${file.name}: потрібне фото JPEG, PNG або WebP`;
    if (file.size > MAX_PHOTO_BYTES) return `${file.name}: фото більше за 8 МБ`;
  }
  return null;
}

/**
 * The instant of the form's Kyiv wall-clock value. An untouched value keeps the stored instant
 * (with its seconds), so saving without changes does not send the record back to moderation.
 */
export function observedAt(value: string, stored?: string): string | null {
  if (stored && value === toKyivInput(new Date(stored))) return stored;
  return fromKyivInput(value)?.toISOString() ?? null;
}

type Named = { satellite_name: string | null; object_text: string | null };

export const observationTitle = (o: Named) => o.satellite_name ?? o.object_text ?? "—";

export function statusText(o: { visibility: "private" | "public"; moderation_status: string }): string {
  if (o.visibility === "private") return "приватний";
  if (o.moderation_status === "approved") return "опубліковано";
  if (o.moderation_status === "rejected") return "відхилено";
  return "на модерації";
}
