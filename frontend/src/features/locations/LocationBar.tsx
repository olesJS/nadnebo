import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link } from "react-router";
import type { z } from "zod";
import { useDeleteLocation, type Location } from "../../api/locations";
import { Field } from "../auth/Field";
import styles from "./LocationBar.module.css";
import { MY_PLACE_NAME } from "../../lib/geolocation";
import { LocationForm } from "./LocationForm";
import { MyPlaceButton } from "./MyPlaceButton";
import { pointSchema } from "./schema";
import type { useActiveLocation } from "./useActiveLocation";

type Active = ReturnType<typeof useActiveLocation>;
type Mode = "view" | "create" | "edit" | "confirm-delete";

/** Guest: type in a point. Signed-in user: pick, add, edit and delete saved locations. */
export function LocationBar({ active, submitLabel = "Показати прольоти" }: { active: Active; submitLabel?: string }) {
  const [mode, setMode] = useState<Mode>("view");
  const remove = useDeleteLocation();
  const { location, saved, signedIn, selectSaved } = active;
  const current: Location | undefined = saved.find((x) => x.id === location.id);
  const [found, setFound] = useState<{ lat: number; lon: number } | null>(null);
  const close = () => {
    setMode("view");
    setFound(null);
  };

  // A found place becomes the active point; a signed-in user may then save it.
  const onFound = (point: { lat: number; lon: number }) => {
    if (!current) active.selectPoint(point);
    if (signedIn) {
      setFound(point);
      setMode("create");
    } else {
      setFound(null);
    }
  };

  return (
    <div className={styles.bar}>
      <div className={styles.row}>
        {current ? (
          <label className={styles.field}>
            <span>Локація</span>
            <select
              className={styles.select}
              value={current.id}
              onChange={(e) => {
                selectSaved(Number(e.target.value));
                close();
              }}
            >
              {saved.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <PointForm key={`${location.lat}:${location.lon}`} active={active} submitLabel={submitLabel} />
        )}

        {mode === "view" && (
          <div className={styles.actions}>
            <MyPlaceButton onFound={onFound} />
          </div>
        )}
        {signedIn && mode === "view" && (
          <div className={styles.actions}>
            <button type="button" className={styles.button} onClick={() => setMode("create")}>
              {current ? "Додати локацію" : "Зберегти як локацію"}
            </button>
            {current && (
              <>
                <button type="button" className={styles.button} onClick={() => setMode("edit")}>
                  Змінити
                </button>
                <button type="button" className={styles.button} onClick={() => setMode("confirm-delete")}>
                  Видалити
                </button>
              </>
            )}
          </div>
        )}
        {mode === "confirm-delete" && current && (
          <div className={styles.actions}>
            <span className={styles.note}>Видалити «{current.name}»?</span>
            <button
              type="button"
              className={styles.danger}
              disabled={remove.isPending}
              onClick={() => remove.mutate(current.id, { onSuccess: close })}
            >
              Видалити
            </button>
            <button type="button" className={styles.button} onClick={close}>
              Скасувати
            </button>
          </div>
        )}
        {!signedIn && (
          <p className={styles.note}>
            <Link to="/login?next=/passes">Увійдіть</Link>, щоб зберігати локації.
          </p>
        )}
      </div>

      {(mode === "create" || (mode === "edit" && current)) && (
        <LocationForm
          key={mode === "edit" ? current?.id : "new"}
          location={mode === "edit" ? current : undefined}
          initial={found ?? location}
          defaultName={found ? MY_PLACE_NAME : undefined}
          onSaved={(id) => {
            selectSaved(id);
            close();
          }}
          onCancel={close}
        />
      )}
      {remove.error && (
        <p className={styles.error} role="alert">
          {remove.error.message}
        </p>
      )}
      {active.savedFailed && <p className={styles.error}>Не вдалося отримати ваші локації. Оновіть сторінку.</p>}
    </div>
  );
}

function PointForm({ active, submitLabel }: { active: Active; submitLabel: string }) {
  const { register, handleSubmit, formState } = useForm<z.input<typeof pointSchema>, unknown, z.output<typeof pointSchema>>({
    resolver: zodResolver(pointSchema),
    defaultValues: { lat: String(active.location.lat), lon: String(active.location.lon) },
  });

  return (
    <form className={styles.point} onSubmit={handleSubmit(active.selectPoint)} noValidate aria-label="Точка спостереження">
      <Field label="Широта, °" inputMode="decimal" error={formState.errors.lat?.message} {...register("lat")} />
      <Field label="Довгота, °" inputMode="decimal" error={formState.errors.lon?.message} {...register("lon")} />
      <button type="submit" className={styles.primary}>
        {submitLabel}
      </button>
    </form>
  );
}
