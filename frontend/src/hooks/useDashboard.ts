import { useQuery } from "@tanstack/react-query";
import { request, ApiError } from "../services/apiClient";
import type { DashboardData, Monitoring, Preferences } from "../types/data";
export function useDashboard(
  mode: Preferences["mode"],
  currency: string,
  range: { start: string; end: string },
  refresh: number,
) {
  const params = new URLSearchParams({ currency });
  if (mode !== "auto") params.set("mode", mode);
  if (range.start) params.set("start_date", range.start);
  if (range.end) params.set("end_date", range.end);
  return useQuery({
    queryKey: ["dashboard", mode, currency, range],
    queryFn: ({ signal }) =>
      request<DashboardData>("/api/v1/dashboard?" + params, signal),
    staleTime: 60000,
    refetchInterval: refresh ? refresh * 1000 : false,
    retry: (n, e) =>
      n < 1 &&
      (!(e instanceof ApiError) || (e.status >= 500 && e.status !== 503)),
  });
}
export function useMonitoring() {
  return useQuery({
    queryKey: ["monitoring"],
    queryFn: ({ signal }) => request<Monitoring>("/api/v1/monitoring", signal),
    staleTime: 30000,
    retry: 1,
  });
}

export function useLiveStatus() {
  return useQuery({
    queryKey: ["live-status"],
    queryFn: ({ signal }) =>
      request<import("../types/data").LiveStatus>(
        "/api/v1/live/status",
        signal,
      ),
    refetchInterval: 60000,
    staleTime: 10000,
    retry: 1,
  });
}

export function useSyncStatus() {
  return useQuery({
    queryKey: ["sync-status"],
    queryFn: ({ signal }) => request<{state: string; last_success_at?: string | null; last_error?: string | null; next_attempt_at?: string; interval_seconds?: number}>("/api/v1/sync/status", signal),
    refetchInterval: 30000,
    retry: 1,
  });
}
