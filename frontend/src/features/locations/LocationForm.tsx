import { zodResolver } from "@hookform/resolvers/zod";
import { Checkbox } from "../../components/Checkbox/Checkbox";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { useSaveLocation, type Location } from "../../api/locations";
import { Field } from "../auth/Field";
import styles from "./LocationBar.module.css";
import { locationSchema } from "./schema";

type Props = {
  /** The location being edited; absent for a new one. */
  location?: Location;
  /** Coordinates offered for a new location. */
  initial: { lat: number; lon: number };
  /** Name offered for a new location. */
  defaultName?: string;
  onSaved: (id: number) => void;
  onCancel: () => void;
};

const BORTLE = [
  "1 — ідеально темне небо",
  "2 — дуже темне",
  "3 — сільське",
  "4 — сільське біля міста",
  "5 — передмістя",
  "6 — яскраве передмістя",
  "7 — околиця міста",
  "8 — місто",
  "9 — центр міста",
];

export function LocationForm({ location, initial, defaultName, onSaved, onCancel }: Props) {
  const save = useSaveLocation();
  const { register, handleSubmit, formState } = useForm<z.input<typeof locationSchema>, unknown, z.output<typeof locationSchema>>({
    resolver: zodResolver(locationSchema),
    defaultValues: {
      name: location?.name ?? defaultName ?? "",
      lat: String(location?.lat ?? initial.lat),
      lon: String(location?.lon ?? initial.lon),
      elevation_m: String(location?.elevation_m ?? 0),
      bortle: String(location?.bortle ?? 5),
      is_default: location?.is_default ?? false,
    },
  });
  const { errors } = formState;

  const onSubmit = handleSubmit((input) =>
    save.mutate({ id: location?.id, input }, { onSuccess: (saved) => onSaved(saved.id) }),
  );

  return (
    <form className={styles.form} onSubmit={onSubmit} noValidate aria-label={location ? "Редагування локації" : "Нова локація"}>
      <Field label="Назва" error={errors.name?.message} {...register("name")} />
      <Field label="Широта, °" inputMode="decimal" error={errors.lat?.message} {...register("lat")} />
      <Field label="Довгота, °" inputMode="decimal" error={errors.lon?.message} {...register("lon")} />
      <Field label="Висота, м" inputMode="numeric" error={errors.elevation_m?.message} {...register("elevation_m")} />
      <label className={styles.field}>
        <span>Клас неба за Бортлем</span>
        <select className={styles.select} {...register("bortle")}>
          {BORTLE.map((text, i) => (
            <option key={text} value={i + 1}>
              {text}
            </option>
          ))}
        </select>
      </label>
      {/* The default is moved by marking another location, so it cannot be unmarked. */}
      {!location?.is_default && (
        <Checkbox label="За замовчуванням" labelClassName={styles.check} {...register("is_default")} />
      )}
      <div className={styles.actions}>
        <button type="submit" className={styles.primary} disabled={save.isPending}>
          {save.isPending ? "Зберігаємо…" : "Зберегти"}
        </button>
        <button type="button" className={styles.button} onClick={onCancel}>
          Скасувати
        </button>
      </div>
      {save.error && (
        <p className={styles.error} role="alert">
          {save.error.message}
        </p>
      )}
    </form>
  );
}
