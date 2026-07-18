import { useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { Alert, DashboardMetric, DashboardOverview } from "../types/api";

export async function fetchDashboardOverview(): Promise<DashboardOverview> {
  const { data } = await apiClient.get<DashboardOverview>("/dashboard/overview");
  return data;
}

export async function fetchDashboardMetrics(): Promise<{ metrics: DashboardMetric[] }> {
  const { data } = await apiClient.get("/dashboard/metrics");
  return data;
}

export async function fetchDashboardAlerts(): Promise<{ alerts: Alert[] }> {
  const { data } = await apiClient.get("/dashboard/alerts");
  return data;
}

export function useDashboardOverview() {
  return useQuery({
    queryKey: ["dashboard", "overview"],
    queryFn: fetchDashboardOverview,
    refetchInterval: 60_000, // poll every minute; live pushes come via WebSocket too
  });
}

export function useDashboardMetrics() {
  return useQuery({
    queryKey: ["dashboard", "metrics"],
    queryFn: fetchDashboardMetrics,
    refetchInterval: 60_000,
  });
}

export function useDashboardAlerts() {
  return useQuery({
    queryKey: ["dashboard", "alerts"],
    queryFn: fetchDashboardAlerts,
    refetchInterval: 30_000,
  });
}
