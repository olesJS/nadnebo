import { zodResolver } from "@hookform/resolvers/zod";
import { useState, type ChangeEvent } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import {
  useDeletePhoto,
  useSatelliteSearch,
  useSaveObservation,
  useUploadPhoto,
  type Observation,
} from "../../api/journal";
import { useLocations } from "../../api/locations";
import { FileInput } from "../../components/FileInput/FileInput";
import { MAX_PHOTOS, observedAt, PHOTO_TYPES, photoProblem } from "../../lib/journal";
import { toKyivInput } from "../../lib/time";
import { NotFound } from "../../components/NotFound/NotFound";
import { isNotFound } from "../../lib/notFound";
import { Field } from "../auth/Field";
import shared from "../clubs/clubs.module.css";
import { ErrorText } from "../clubs/states";
import styles from "./journal.module.css";
import { observationSchema } from "./schema";

type Props = {
  /** The record being edited; absent for a new one. */
  record?: Observation;
  onDone: () => void;
};

export function ObservationForm({ record, onDone }: Props) {
  const save = useSaveObservation();
  const upload = useUploadPhoto();
  const removePhoto = useDeletePhoto();
  const locations = useLocations(true);
  // Set once the record is saved: if a photo then fails, a second submit must not create a copy.
  const [savedId, setSavedId] = useState(record?.id);
  const [photos, setPhotos] = useState(record?.photos ?? []);
  const [files, setFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const found = useSatelliteSearch(search.trim());

  const { register, handleSubmit, formState, setError, watch } = useForm<
    z.input<typeof observationSchema>,
    unknown,
    z.output<typeof observationSchema>
  >({
    resolver: zodResolver(observationSchema),
    defaultValues: {
      norad_id: record?.norad_id?.toString() ?? "",
      object_text: record?.object_text ?? "",
      observed_at: toKyivInput(record ? new Date(record.observed_at) : new Date()),
      location_id: record?.location_id?.toString() ?? "",
      rating: record?.rating?.toString() ?? "",
      notes: record?.notes ?? "",
      visibility: record?.visibility ?? "private",
    },
  });
  const { errors, isSubmitting } = formState;

  // The chosen satellite stays in the list while the user searches for another one.
  const chosen = watch("norad_id");
  const [picked, setPicked] = useState(
    record?.norad_id ? { norad_id: record.norad_id, name: record.satellite_name ?? String(record.norad_id) } : null,
  );
  const hits = found.data ?? [];
  const options = picked && !hits.some((s) => s.norad_id === picked.norad_id) ? [picked, ...hits] : hits;
  const satellite = register("norad_id", {
    onChange: (e: ChangeEvent<HTMLSelectElement>) =>
      setPicked(options.find((s) => String(s.norad_id) === e.target.value) ?? null),
  });

  const chooseFiles = (next: File[]) => {
    const problem = photoProblem(next, photos.length);
    setFileError(problem);
    setFiles(problem ? [] : next);
  };

  const onSubmit = handleSubmit(async (values) => {
    const at = observedAt(values.observed_at, record?.observed_at);
    if (!at || Date.parse(at) > Date.now()) {
      setError("observed_at", { message: "Час спостереження не може бути в майбутньому" });
      return;
    }
    try {
      const saved = await save.mutateAsync({ id: savedId, input: { ...values, observed_at: at } });
      setSavedId(saved.id);
      let rest = files;
      for (const file of files) {
        const updated = await upload.mutateAsync({ id: saved.id, file });
        rest = rest.slice(1);
        setFiles(rest);
        setPhotos(updated.photos);
      }
      onDone();
    } catch {
      // The failed mutation shows its message below the form.
    }
  });

  const deletePhoto = (photoId: number) => {
    if (savedId === undefined) return;
    removePhoto.mutate(
      { id: savedId, photoId },
      { onSuccess: () => setPhotos((all) => all.filter((p) => p.id !== photoId)) },
    );
  };

  return (
    <form
      className={shared.form}
      onSubmit={onSubmit}
      noValidate
      aria-label={record ? "Редагування запису" : "Новий запис"}
    >
      <label className={shared.field}>
        <span>Пошук у каталозі (назва або NORAD)</span>
        <input
          className={shared.control}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          // Enter in the search box must not save the record.
          onKeyDown={(e) => e.key === "Enter" && e.preventDefault()}
          placeholder="ISS"
        />
      </label>
      <label className={shared.field}>
        <span>Супутник</span>
        <select className={shared.control} {...satellite} value={chosen}>
          <option value="">— не з каталогу —</option>
          {options.map((s) => (
            <option key={s.norad_id} value={s.norad_id}>
              {s.name} · {s.norad_id}
            </option>
          ))}
        </select>
        {search.trim().length >= 2 && found.data?.length === 0 && <span>Нічого не знайдено</span>}
      </label>
      <Field label="Об'єкт своїми словами" error={errors.object_text?.message} {...register("object_text")} />
      <Field
        label="Дата й час (Київ)"
        type="datetime-local"
        error={errors.observed_at?.message}
        {...register("observed_at")}
      />
      {/* Rendered once the list is loaded, so the saved location is selected. */}
      {locations.data ? (
        <label className={shared.field}>
          <span>Локація</span>
          <select className={shared.control} {...register("location_id")}>
            <option value="">— не вказано —</option>
            {locations.data.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <div className={shared.field}>
          <span>Локація</span>
          <span>{locations.error ? locations.error.message : "Завантаження…"}</span>
        </div>
      )}
      <label className={shared.field}>
        <span>Оцінка</span>
        <select className={shared.control} {...register("rating")}>
          <option value="">без оцінки</option>
          {[1, 2, 3, 4, 5].map((n) => (
            <option key={n} value={n}>
              {n} з 5
            </option>
          ))}
        </select>
      </label>
      <label className={`${shared.field} ${shared.wide}`}>
        <span>Нотатки</span>
        <textarea className={shared.control} rows={4} {...register("notes")} />
        {errors.notes && <span className={shared.error}>{errors.notes.message}</span>}
      </label>
      <label className={shared.field}>
        <span>Видимість</span>
        <select className={shared.control} {...register("visibility")}>
          <option value="private">приватний (лише я)</option>
          <option value="public">публічний (після модерації)</option>
        </select>
      </label>
      <div className={`${shared.field} ${shared.wide}`}>
        <span>
          Фото: до {MAX_PHOTOS}, JPEG, PNG або WebP, до 8 МБ кожне
        </span>
        {photos.length > 0 && (
          <div className={styles.photos}>
            {photos.map((photo, i) => (
              <figure key={photo.id}>
                <img src={photo.url} alt={`Фото ${i + 1}`} />
                <button
                  type="button"
                  className={shared.button}
                  disabled={removePhoto.isPending || isSubmitting}
                  onClick={() => deletePhoto(photo.id)}
                >
                  Прибрати
                </button>
              </figure>
            ))}
          </div>
        )}
        {photos.length < MAX_PHOTOS && (
          <FileInput
            label="Обрати фото"
            accept={PHOTO_TYPES.join(",")}
            multiple
            disabled={isSubmitting}
            files={files}
            onChange={chooseFiles}
          />
        )}
        {fileError && <span className={shared.error} role="alert">{fileError}</span>}
      </div>
      {record && record.visibility === "public" && (
        <p className={`${shared.hint} ${shared.wide}`}>Змінений публічний запис знову піде на модерацію.</p>
      )}
      <div className={`${shared.row} ${shared.wide}`}>
        <button type="submit" className={shared.primary} disabled={isSubmitting}>
          {isSubmitting ? "Зберігаємо…" : "Зберегти запис"}
        </button>
        <button type="button" className={shared.button} onClick={onDone}>
          {savedId !== undefined && !record ? "Закрити" : "Скасувати"}
        </button>
      </div>
      <div className={shared.wide}>
        {isNotFound(save.error) ? <NotFound kind="observation" compact /> : <ErrorText error={save.error} />}
        <ErrorText error={upload.error} />
        {upload.error && <p className={shared.hint}>Запис збережено, але не всі фото додано.</p>}
        <ErrorText error={removePhoto.error} />
      </div>
    </form>
  );
}
