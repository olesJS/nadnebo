import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";
import type { z } from "zod";
import { useSaveEvent, type ClubEvent } from "../../api/clubs";
import { toKyivInput } from "../../lib/time";
import { Field } from "../auth/Field";
import { useActiveLocation } from "../locations/useActiveLocation";
import { BestNights } from "./BestNights";
import styles from "./clubs.module.css";
import { eventSchema } from "./schema";
import { ErrorText } from "./states";

type Props = {
  clubId: number;
  /** The event being edited; absent for a new one. */
  event?: ClubEvent;
  onSaved: (event: ClubEvent) => void;
  onCancel: () => void;
};

export function EventForm({ clubId, event, onSaved, onCancel }: Props) {
  const save = useSaveEvent(clubId, event?.id);
  const { location } = useActiveLocation();
  const { register, handleSubmit, formState, control, setValue } = useForm<z.input<typeof eventSchema>, unknown, z.output<typeof eventSchema>>({
    resolver: zodResolver(eventSchema),
    defaultValues: {
      title: event?.title ?? "",
      description: event?.description ?? "",
      starts_at: event ? toKyivInput(new Date(event.starts_at)) : "",
      ends_at: event ? toKyivInput(new Date(event.ends_at)) : "",
      place_name: event?.place_name ?? "",
      lat: String(event?.lat ?? location.lat),
      lon: String(event?.lon ?? location.lon),
      capacity: String(event?.capacity ?? 12),
      status: event?.status ?? "planned",
    },
  });
  const { errors } = formState;
  const [startsAt, endsAt, lat, lon] = useWatch({ control, name: ["starts_at", "ends_at", "lat", "lon"] });
  const onSubmit = handleSubmit(({ status, ...input }) =>
    save.mutate(event ? { ...input, status } : input, { onSuccess: onSaved }),
  );

  return (
    <form className={styles.form} onSubmit={onSubmit} noValidate aria-label={event ? "Редагування події" : "Нова подія"}>
      <Field label="Назва події" error={errors.title?.message} {...register("title")} />
      <Field label="Початок (за Києвом)" type="datetime-local" error={errors.starts_at?.message} {...register("starts_at")} />
      <Field label="Кінець (за Києвом)" type="datetime-local" error={errors.ends_at?.message} {...register("ends_at")} />
      <Field label="Місць" inputMode="numeric" error={errors.capacity?.message} {...register("capacity")} />
      <Field label="Місце" error={errors.place_name?.message} {...register("place_name")} />
      <Field label="Широта, °" inputMode="decimal" error={errors.lat?.message} {...register("lat")} />
      <Field label="Довгота, °" inputMode="decimal" error={errors.lon?.message} {...register("lon")} />
      {!event && (
        <BestNights
          clubId={clubId}
          form={{ startsAt, endsAt, lat, lon }}
          onPick={(night) => {
            setValue("starts_at", toKyivInput(new Date(night.starts_at)), { shouldValidate: formState.isSubmitted });
            setValue("ends_at", toKyivInput(new Date(night.ends_at)), { shouldValidate: formState.isSubmitted });
          }}
        />
      )}
      {event && (
        <label className={styles.field}>
          <span>Стан події</span>
          <select className={styles.control} {...register("status")}>
            <option value="planned">запланована</option>
            <option value="finished">завершена</option>
            <option value="cancelled">скасована</option>
          </select>
        </label>
      )}
      <label className={`${styles.field} ${styles.wide}`}>
        <span>Опис і план</span>
        <textarea className={styles.control} rows={5} {...register("description")} />
        {errors.description && <span className={styles.error}>{errors.description.message}</span>}
      </label>
      <div className={`${styles.row} ${styles.wide}`}>
        <button type="submit" className={styles.primary} disabled={save.isPending}>
          {event ? "Зберегти" : "Створити подію"}
        </button>
        <button type="button" className={styles.button} onClick={onCancel}>
          Скасувати
        </button>
      </div>
      <div className={styles.wide}>
        <ErrorText error={save.error} />
      </div>
    </form>
  );
}
