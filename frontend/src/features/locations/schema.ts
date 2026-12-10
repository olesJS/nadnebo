import { z } from "zod";

/** A number typed as text; a decimal comma and a typographic minus are accepted. */
const numberText = (min: number, max: number, message: string) =>
  z
    .string()
    .trim()
    .min(1, message)
    .transform((s) => Number(s.replace(",", ".").replace("−", "-")))
    .pipe(z.number(message).min(min, message).max(max, message));

export const pointSchema = z.object({
  lat: numberText(-90, 90, "Широта: число від −90 до 90"),
  lon: numberText(-180, 180, "Довгота: число від −180 до 180"),
});

export const locationSchema = pointSchema.extend({
  name: z.string().trim().min(1, "Введіть назву").max(80, "Назва задовга"),
  elevation_m: numberText(-500, 9000, "Висота: від −500 до 9000 м").pipe(z.number().int("Висота: ціле число метрів")),
  bortle: z.string().transform(Number),
  is_default: z.boolean(),
});
