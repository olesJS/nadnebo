import { z } from "zod";

const text = (max: number, message: string) => z.string().trim().max(max, message);
const optionalNumber = z.string().transform((s) => (s ? Number(s) : null));

export const observationSchema = z
  .object({
    norad_id: optionalNumber,
    object_text: text(200, "Назва задовга: до 200 символів").transform((s) => s || null),
    observed_at: z.string().min(1, "Вкажіть дату й час"), // Kyiv wall clock
    location_id: optionalNumber,
    rating: optionalNumber,
    notes: text(4000, "Нотатки задовгі: до 4000 символів").transform((s) => s || null),
    visibility: z.enum(["private", "public"]),
  })
  .refine((o) => o.norad_id !== null || o.object_text !== null, {
    path: ["object_text"],
    message: "Оберіть супутник або опишіть об'єкт",
  });
