import { staticRequest, StaticError } from "./staticApi";
const base = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function request<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {
  if (import.meta.env.VITE_STATIC === "true")
    return staticRequest<T>(path, signal).catch((error) => {
      if (error instanceof StaticError)
        throw new ApiError(error.status, error.message);
      throw error;
    });
  const timeout = AbortSignal.timeout(
    Number(import.meta.env.VITE_API_TIMEOUT_MS || 15000),
  );
  const response = await fetch(base + path, {
    signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      body?.error?.message ||
        body?.detail ||
        `Request failed (${response.status})`,
    );
  }
  return response.json() as Promise<T>;
}
export const apiBase = base;
