/** Error returned by the backend as `{"detail": ..., "code": ...}` (SPEC §7), plus any extra fields. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  /** The whole response body, e.g. `conflict` of a 409 `booking_conflict`. */
  readonly data: Record<string, unknown>;

  constructor(status: number, code: string, detail: string, data: Record<string, unknown> = {}) {
    super(detail);
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

const BASE = "/api/v1";

type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export async function apiFetch<T>(path: string, method: Method = "GET", body?: unknown): Promise<T> {
  // A file upload goes as multipart: the browser sets the header with the boundary itself.
  const form = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      credentials: "same-origin",
      headers: body === undefined || form ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : form ? body : JSON.stringify(body),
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
    throw new ApiError(response.status, code, detail, err as Record<string, unknown>);
  }
  return data as T;
}

/** Downloads a binary response (e.g. an XLSX report) and returns it with the server's file name. */
export async function apiDownload(path: string): Promise<{ blob: Blob; filename: string }> {
  let response: Response;
  try {
    response = await fetch(BASE + path, { credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "network_error", "Сервер недоступний. Перевірте з'єднання і спробуйте ще раз");
  }
  if (!response.ok) {
    const err = ((await response.json().catch(() => null)) ?? {}) as { code?: unknown; detail?: unknown };
    const detail = typeof err.detail === "string" ? err.detail : "Сталася помилка. Спробуйте ще раз";
    throw new ApiError(response.status, typeof err.code === "string" ? err.code : "http_error", detail);
  }
  const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  return { blob: await response.blob(), filename: match?.[1] ?? "report.xlsx" };
}
