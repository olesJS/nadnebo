import { useState } from "react";
import { Checkbox } from "../../components/Checkbox/Checkbox";
import { useCreateGroup, useDeleteGroup, useGroups, useUpdateGroup, type Group } from "../../api/admin";
import shared from "../clubs/clubs.module.css";
import { ConfirmDelete } from "../clubs/ConfirmDelete";
import { ErrorText, Skeleton } from "../clubs/states";
import styles from "./admin.module.css";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

type RowProps = {
  group: Group;
  update: ReturnType<typeof useUpdateGroup>;
  remove: ReturnType<typeof useDeleteGroup>;
};

function Row({ group, update, remove }: RowProps) {
  const [title, setTitle] = useState(group.title);
  const [hours, setHours] = useState(String(group.refresh_hours));

  const refresh = Number(hours);
  const valid = title.trim() !== "" && Number.isInteger(refresh) && refresh >= 2 && refresh <= 168;
  const changed = title.trim() !== group.title || refresh !== group.refresh_hours;

  return (
    <tr>
      <td>{group.celestrak_group}</td>
      <td>
        <input
          className={`${shared.control} ${styles.wideInput}`}
          aria-label={`Назва групи ${group.code}`}
          maxLength={100}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </td>
      <td>
        <input
          type="number"
          min={2}
          max={168}
          className={`${shared.control} ${styles.hours}`}
          aria-label={`Період оновлення, год: ${group.code}`}
          value={hours}
          onChange={(e) => setHours(e.target.value)}
        />
      </td>
      <td className={shared.num}>{group.satellite_count}</td>
      <td className={shared.action}>
        <Checkbox
          aria-label={`Активна: ${group.code}`}
          checked={group.is_active}
          disabled={update.isPending}
          onChange={(e) => update.mutate({ id: group.id, is_active: e.target.checked })}
        />
      </td>
      <td className={shared.action}>
        <div className={shared.row}>
          <button
            type="button"
            className={shared.button}
            disabled={!changed || !valid || update.isPending}
            onClick={() => update.mutate({ id: group.id, title: title.trim(), refresh_hours: refresh })}
          >
            Зберегти
          </button>
          <ConfirmDelete
            label="Видалити"
            question="Видалити групу? Супутники лишаться."
            pending={remove.isPending}
            onConfirm={() => remove.mutate(group.id)}
          />
        </div>
      </td>
    </tr>
  );
}

function NewGroupForm() {
  const create = useCreateGroup();

  return (
    <>
      <h2 className={`label ${styles.toolbar}`}>Додати групу</h2>
      <form
        className={shared.form}
        onSubmit={(e) => {
          e.preventDefault();
          const form = e.currentTarget;
          const data = new FormData(form);
          create.mutate(
            {
              celestrak_group: String(data.get("celestrak_group")).trim(),
              title: String(data.get("title")).trim(),
              refresh_hours: Number(data.get("refresh_hours")),
            },
            { onSuccess: () => form.reset() },
          );
        }}
      >
        <label className={shared.field}>
          <span>Група CelesTrak (наприклад, weather)</span>
          <input className={shared.control} name="celestrak_group" pattern="[A-Za-z0-9\-]{1,50}" required />
        </label>
        <label className={shared.field}>
          <span>Назва</span>
          <input className={shared.control} name="title" maxLength={100} required />
        </label>
        <label className={shared.field}>
          <span>Оновлювати кожні, год (від 2)</span>
          <input className={shared.control} name="refresh_hours" type="number" min={2} max={168} defaultValue={6} required />
        </label>
        <div className={shared.wide}>
          <button type="submit" className={shared.primary} disabled={create.isPending}>
            Додати групу
          </button>
        </div>
      </form>
      <ErrorText error={create.error} />
    </>
  );
}

export function GroupsTab() {
  const groups = useGroups();
  const update = useUpdateGroup();
  const remove = useDeleteGroup();

  return (
    <>
      <ErrorText error={groups.error} />
      <ErrorText error={update.error} />
      <ErrorText error={remove.error} />
      {groups.isPending && <Skeleton />}
      {groups.data?.length === 0 && <p className={shared.empty}>Груп немає. Додайте першу нижче.</p>}
      {!!groups.data?.length && (
        <ScrollRegion className={shared.scroll} label="Групи CelesTrak">
          <table className={shared.table}>
            <thead>
              <tr>
                <th>Група CelesTrak</th>
                <th>Назва</th>
                <th>Період, год</th>
                <th className={shared.num}>Супутників</th>
                <th className={shared.action}>Активна</th>
                <th className={shared.action}>Дії</th>
              </tr>
            </thead>
            <tbody>
              {groups.data.map((g) => (
                <Row key={`${g.id}:${g.title}:${g.refresh_hours}`} group={g} update={update} remove={remove} />
              ))}
            </tbody>
          </table>
        </ScrollRegion>
      )}
      <NewGroupForm />
    </>
  );
}
