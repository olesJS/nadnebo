import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { UserRole } from "./auth";
import { apiFetch } from "./client";

export type AdminUser = {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  is_blocked: boolean;
  created_at: string;
};

export type AdminSatellite = {
  norad_id: number;
  name: string;
  std_magnitude: number | null;
  std_mag_source: string | null;
  is_featured: boolean;
};

export type Group = {
  id: number;
  code: string;
  title: string;
  celestrak_group: string;
  refresh_hours: number;
  is_active: boolean;
  satellite_count: number;
};

export type ModelSetting = { key: string; value: number; description: string | null; updated_at: string };

export type ImportRun = {
  id: number;
  source: string;
  started_at: string;
  status: "ok" | "error" | "skipped";
  records_in: number | null;
  records_upserted: number | null;
  http_status: number | null;
  error: string | null;
};

export type Paged<T> = { items: T[]; total: number; page: number; page_size: number };

// Admin lists are always refetched: imports and other admins change them.
function useAdminList<T>(path: string) {
  return useQuery({
    queryKey: ["admin", path],
    queryFn: () => apiFetch<T>(`/admin${path}`),
    placeholderData: keepPreviousData,
    staleTime: 0,
  });
}

const search = (q: string, page: number) => `?${new URLSearchParams({ q, page: String(page) })}`;

export const useUsers = (q: string, page: number) => useAdminList<Paged<AdminUser>>(`/users${search(q, page)}`);
export const useAdminSatellites = (q: string, page: number) =>
  useAdminList<Paged<AdminSatellite>>(`/satellites${search(q, page)}`);
export const useGroups = () => useAdminList<Group[]>("/groups");
export const useModelSettings = () => useAdminList<ModelSetting[]>("/model-settings");
export const useImportRuns = () => useAdminList<ImportRun[]>("/imports");

/** A change made by an administrator can affect any screen, so every query is refetched. */
function useAdminMutation<V, R>(fn: (vars: V) => Promise<R>) {
  const client = useQueryClient();
  return useMutation({ mutationFn: fn, onSettled: () => client.invalidateQueries() });
}

export const useUpdateUser = () =>
  useAdminMutation(({ id, ...body }: { id: number; role?: UserRole; is_blocked?: boolean }) =>
    apiFetch<AdminUser>(`/admin/users/${id}`, "PATCH", body),
  );

type SatellitePatch = { std_magnitude?: number | null; std_mag_source?: string | null; is_featured?: boolean };

export const useUpdateSatellite = () =>
  useAdminMutation(({ norad_id, ...body }: SatellitePatch & { norad_id: number }) =>
    apiFetch<AdminSatellite>(`/admin/satellites/${norad_id}`, "PATCH", body),
  );

export type NewGroup = { celestrak_group: string; title: string; refresh_hours: number };

export const useCreateGroup = () => useAdminMutation((body: NewGroup) => apiFetch<Group>("/admin/groups", "POST", body));

export const useUpdateGroup = () =>
  useAdminMutation(({ id, ...body }: { id: number; title?: string; refresh_hours?: number; is_active?: boolean }) =>
    apiFetch<Group>(`/admin/groups/${id}`, "PATCH", body),
  );

export const useDeleteGroup = () => useAdminMutation((id: number) => apiFetch<void>(`/admin/groups/${id}`, "DELETE"));

export const useUpdateSetting = () =>
  useAdminMutation(({ key, value }: { key: string; value: number }) =>
    apiFetch<ModelSetting>(`/admin/model-settings/${key}`, "PATCH", { value }),
  );

export const useRunImport = () =>
  useAdminMutation((source: string) => apiFetch<ImportRun[]>(`/admin/imports/${source}/run`, "POST"));
