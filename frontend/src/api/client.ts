/** Error returned by the backend as `{"detail": ..., "code": ...}` (SPEC §7). */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, detail: string) {
    super(detail);
    this.status = status;
    this.code = code;
  }
}

const BASE = "/api/v1";

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export async function apiFetch<T>(path: string, method: Method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      credentials: "same-origin",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network_error", "Сервер недоступний. Перевірте з'єднання і спробуйте ще раз");
  }

  if (response.status === 204) return undefined as T;

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const err = (data ?? {}) as { code?: unknown; detail?: unknown };
    const detail = typeof err.detail === "string" ? err.detail : "Сталася помилка. Спробуйте ще раз";
    const code = typeof err.code === "string" ? err.code : "http_error";
    throw new ApiError(response.status, code, detail);
  }
  return data as T;
}
