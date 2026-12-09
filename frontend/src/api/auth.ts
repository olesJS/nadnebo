import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiFetch } from "./client";

export type UserRole = "observer" | "admin";

export type User = {
  id: number;
  email: string;
  display_name: string;
  role: UserRole;
  created_at: string;
};

export type LoginInput = { email: string; password: string };
export type RegisterInput = LoginInput & { display_name: string };

export const ME_KEY = ["me"] as const;

/** Current user, or `null` for a guest. */
export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async (): Promise<User | null> => {
      try {
        return await apiFetch<User>("/me");
      } catch (e) {
        if (e instanceof ApiError && (e.status === 401 || e.status === 403)) return null;
        throw e;
      }
    },
    staleTime: 5 * 60_000,
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: LoginInput) => apiFetch<User>("/auth/login", "POST", input),
    onSuccess: (user) => qc.setQueryData(ME_KEY, user),
  });
}

export function useRegister() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: RegisterInput) => apiFetch<User>("/auth/register", "POST", input),
    onSuccess: (user) => qc.setQueryData(ME_KEY, user),
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<void>("/auth/logout", "POST"),
    onSuccess: () => {
      // Drop every cached user-specific query, then mark the visitor as a guest.
      qc.clear();
      qc.setQueryData(ME_KEY, null);
    },
  });
}
