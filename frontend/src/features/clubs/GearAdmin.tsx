import { zodResolver } from "@hookform/resolvers/zod";
import { Checkbox } from "../../components/Checkbox/Checkbox";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { useDeleteGear, useGear, useSaveGear, type Gear } from "../../api/gear";
import { Field } from "../auth/Field";
import styles from "./clubs.module.css";
import { ConfirmDelete } from "./ConfirmDelete";
import { gearSchema } from "./schema";
import { ErrorText, Skeleton } from "./states";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

function GearForm({ clubId, gear, onClose }: { clubId: number; gear?: Gear; onClose: () => void }) {
  const save = useSaveGear(clubId, gear?.id);
  const { register, handleSubmit, formState } = useForm<z.input<typeof gearSchema>, unknown, z.output<typeof gearSchema>>({
    resolver: zodResolver(gearSchema),
    defaultValues: { name: gear?.name ?? "", spec: gear?.spec ?? "", is_active: gear?.is_active ?? true },
  });
  const { errors } = formState;
  const onSubmit = handleSubmit((input) => save.mutate(input, { onSuccess: onClose }));

  return (
    <form className={styles.form} onSubmit={onSubmit} noValidate aria-label={gear ? "Редагування обладнання" : "Нове обладнання"}>
      <Field label="Назва" error={errors.name?.message} {...register("name")} />
      <Field label="Характеристики" error={errors.spec?.message} {...register("spec")} />
      <Checkbox
        label="Видається учасникам"
        labelClassName={`${styles.row} ${styles.wide} ${styles.hint}`}
        {...register("is_active")}
      />
      <div className={`${styles.row} ${styles.wide}`}>
        <button type="submit" className={styles.primary} disabled={save.isPending}>
          {gear ? "Зберегти" : "Додати"}
        </button>
        <button type="button" className={styles.button} onClick={onClose}>
          Скасувати
        </button>
      </div>
      <div className={styles.wide}>
        <ErrorText error={save.error} />
      </div>
    </form>
  );
}

/** The organizer's list of club gear: add, edit, delete. */
export function GearAdmin({ clubId }: { clubId: number }) {
  const gear = useGear(clubId);
  const remove = useDeleteGear(clubId);
  /** The item being edited, or "new". */
  const [editing, setEditing] = useState<number | "new">();
  const close = () => setEditing(undefined);
  const edited = gear.data?.find((g) => g.id === editing);

  return (
    <section className={styles.section}>
      <div className={`${styles.row} ${styles.between}`}>
        <h2 className={`label ${styles.heading}`}>Обладнання</h2>
        {editing === undefined && (
          <button type="button" className={styles.button} onClick={() => setEditing("new")}>
            Додати обладнання
          </button>
        )}
      </div>
      {editing === "new" && <GearForm clubId={clubId} onClose={close} />}
      {edited && <GearForm key={edited.id} clubId={clubId} gear={edited} onClose={close} />}
      {gear.isPending && <Skeleton />}
      <ErrorText error={gear.error ?? remove.error} />
      {gear.data?.length === 0 && <p className={styles.empty}>Обладнання ще немає. Додайте перше.</p>}
      {gear.data && gear.data.length > 0 && (
        <ScrollRegion className={styles.scroll} label="Обладнання клубу">
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Назва</th>
                <th>Характеристики</th>
                <th>Стан</th>
                <th className={styles.action}>Дії</th>
              </tr>
            </thead>
            <tbody>
              {gear.data.map((g) => (
                <tr key={g.id}>
                  <td>{g.name}</td>
                  <td>{g.spec ?? "—"}</td>
                  <td>{g.is_active ? "видається" : "не видається"}</td>
                  <td className={styles.action}>
                    <span className={styles.row}>
                      <button type="button" className={styles.button} aria-label={`Редагувати: ${g.name}`} onClick={() => setEditing(g.id)}>
                        Редагувати
                      </button>
                      <ConfirmDelete
                        label="Видалити"
                        question="Разом з усіма бронюваннями."
                        pending={remove.isPending}
                        onConfirm={() => remove.mutate(g.id)}
                      />
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollRegion>
      )}
    </section>
  );
}
