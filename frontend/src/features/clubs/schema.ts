import { z } from "zod";
import { fromKyivInput } from "../../lib/time";
import { pointSchema } from "../locations/schema";

const optionalText = (max: number, message: string) =>
  z
    .string()
    .trim()
    .max(max, message)
    .transform((s) => s || null);

export const clubSchema = z.object({
  name: z.string().trim().min(1, "Введіть назву").max(100, "Назва задовга"),
  city: optionalText(80, "Назва міста задовга"),
  description: optionalText(2000, "Опис задовгий: до 2000 символів"),
});

export const gearSchema = z.object({
  name: z.string().trim().min(1, "Введіть назву").max(100, "Назва задовга"),
  spec: optionalText(500, "Характеристики задовгі: до 500 символів"),
  is_active: z.boolean(),
});

const kyivTime = z.string().transform((value, ctx) => {
  const date = fromKyivInput(value);
  if (!date) {
    ctx.addIssue({ code: "custom", message: "Вкажіть дату й час" });
    return z.NEVER;
  }
  return date.toISOString();
});

export const eventSchema = pointSchema
  .extend({
    title: z.string().trim().min(1, "Введіть назву").max(150, "Назва задовга"),
    description: optionalText(4000, "Опис задовгий: до 4000 символів"),
    starts_at: kyivTime,
    ends_at: kyivTime,
    place_name: z.string().trim().min(1, "Вкажіть місце").max(150, "Назва місця задовга"),
    capacity: z
      .string()
      .trim()
      .regex(/^\d+$/, "Місць: ціле число від 1 до 1000")
      .transform(Number)
      .pipe(z.number().min(1, "Місць: від 1 до 1000").max(1000, "Місць: від 1 до 1000")),
    status: z.enum(["planned", "cancelled", "finished"]),
  })
  // ISO strings in UTC compare in time order.
  .refine((e) => e.ends_at > e.starts_at, { path: ["ends_at"], message: "Кінець має бути пізніше за початок" });
