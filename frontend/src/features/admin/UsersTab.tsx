import { useState } from "react";
import { useUpdateUser, useUsers } from "../../api/admin";
import { useMe, type UserRole } from "../../api/auth";
import { formatLocalFullDate } from "../../lib/time";
import shared from "../clubs/clubs.module.css";
import { ErrorText, Skeleton } from "../clubs/states";
import { Pager } from "./Pager";
import { SearchBox } from "./SearchBox";
import { ScrollRegion } from "../../components/ScrollRegion/ScrollRegion";

export function UsersTab() {
  const me = useMe();
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const users = useUsers(q, page);
  const update = useUpdateUser();

  return (
    <>
      <SearchBox
        label="Ім'я або email"
        value={q}
        onSearch={(next) => {
          setQ(next);
          setPage(1);
        }}
      />
      <ErrorText error={users.error} />
      <ErrorText error={update.error} />
      {users.isPending && <Skeleton />}
      {users.data?.total === 0 && <p className={shared.empty}>Нікого не знайдено. Змініть запит.</p>}
      {!!users.data?.items.length && (
        <ScrollRegion className={shared.scroll} label="Користувачі">
          <table className={shared.table}>
            <thead>
              <tr>
                <th>Ім'я</th>
                <th>Email</th>
                <th>Реєстрація</th>
                <th>Роль</th>
                <th>Стан</th>
                <th className={shared.action}>Дія</th>
              </tr>
            </thead>
            <tbody>
              {users.data.items.map((user) => {
                const self = user.id === me.data?.id;
                return (
                  <tr key={user.id}>
                    <td>{user.display_name}</td>
                    <td>{user.email}</td>
                    <td>{formatLocalFullDate(new Date(user.created_at))}</td>
                    <td>
                      <select
                        className={shared.control}
                        aria-label={`Роль: ${user.display_name}`}
                        value={user.role}
                        disabled={self || update.isPending}
                        onChange={(e) => update.mutate({ id: user.id, role: e.target.value as UserRole })}
                      >
                        <option value="observer">спостерігач</option>
                        <option value="admin">адміністратор</option>
                      </select>
                    </td>
                    <td className={user.is_blocked ? shared.accent : undefined}>
                      {user.is_blocked ? "заблокований" : "активний"}
                    </td>
                    <td className={shared.action}>
                      {self ? (
                        <span className={shared.hint}>це ви</span>
                      ) : (
                        <button
                          type="button"
                          className={user.is_blocked ? shared.button : shared.danger}
                          disabled={update.isPending}
                          onClick={() => update.mutate({ id: user.id, is_blocked: !user.is_blocked })}
                        >
                          {user.is_blocked ? "Розблокувати" : "Заблокувати"}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </ScrollRegion>
      )}
      {users.data && <Pager page={page} total={users.data.total} pageSize={users.data.page_size} onPage={setPage} />}
    </>
  );
}
