import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { useSaveClub, type Club } from "../../api/clubs";
import { Field } from "../auth/Field";
import styles from "./clubs.module.css";
import { clubSchema } from "./schema";
import { ErrorText } from "./states";

type Props = {
  /** The club being edited; absent for a new one. */
  club?: Club;
  onSaved: (club: Club) => void;
  onCancel: () => void;
};

export function ClubForm({ club, onSaved, onCancel }: Props) {
  const save = useSaveClub(club?.id);
  const { register, handleSubmit, formState } = useForm<z.input<typeof clubSchema>, unknown, z.output<typeof clubSchema>>({
    resolver: zodResolver(clubSchema),
    defaultValues: { name: club?.name ?? "", city: club?.city ?? "", description: club?.description ?? "" },
  });
  const { errors } = formState;
  const onSubmit = handleSubmit((input) => save.mutate(input, { onSuccess: onSaved }));

  return (
    <form className={styles.form} onSubmit={onSubmit} noValidate aria-label={club ? "Редагування клубу" : "Новий клуб"}>
      <Field label="Назва клубу" error={errors.name?.message} {...register("name")} />
      <Field label="Місто" error={errors.city?.message} {...register("city")} />
      <label className={`${styles.field} ${styles.wide}`}>
        <span>Опис</span>
        <textarea className={styles.control} rows={4} {...register("description")} />
        {errors.description && <span className={styles.error}>{errors.description.message}</span>}
      </label>
      <div className={`${styles.row} ${styles.wide}`}>
        <button type="submit" className={styles.primary} disabled={save.isPending}>
          {club ? "Зберегти" : "Створити клуб"}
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
