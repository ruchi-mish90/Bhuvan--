import { useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { ClimateCurrent, ClimateDataPoint, ClimateTrend } from "../types/api";

export interface ClimateDataRange {
  min_date: string | null;
  max_date: string | null;
  total_days: number;
}

export async function fetchCurrentClimate(): Promise<ClimateCurrent[]> {
  const { data } = await apiClient.get<ClimateCurrent[]>("/climate/current");
  return data;
}

export async function fetchClimateAsOf(onDate: string): Promise<ClimateCurrent[]> {
  const { data } = await apiClient.get<ClimateCurrent[]>("/climate/as-of", { params: { on_date: onDate } });
  return data;
}

export async function fetchClimateDataRange(): Promise<ClimateDataRange> {
  const { data } = await apiClient.get<ClimateDataRange>("/climate/data-range");
  return data;
}

export async function fetchClimateHistory(districtId: string, params?: { start_date?: string; end_date?: string }): Promise<ClimateDataPoint[]> {
  const { data } = await apiClient.get<ClimateDataPoint[]>("/climate/history", { params: { district_id: districtId, ...params } });
  return data;
}

export async function fetchClimateTrend(districtId: string, metric: string, days = 30): Promise<ClimateTrend> {
  const { data } = await apiClient.get<ClimateTrend>("/climate/trends", { params: { district_id: districtId, metric, days } });
  return data;
}

export function useCurrentClimate() {
  return useQuery({
    queryKey: ["climate", "current"],
    queryFn: fetchCurrentClimate,
    refetchInterval: 60_000,
  });
}

export function useClimateAsOf(onDate?: string) {
  return useQuery({
    queryKey: ["climate", "as-of", onDate],
    queryFn: () => fetchClimateAsOf(onDate as string),
    enabled: Boolean(onDate),
    staleTime: 5 * 60_000,
  });
}

export function useClimateDataRange() {
  return useQuery({
    queryKey: ["climate", "data-range"],
    queryFn: fetchClimateDataRange,
    staleTime: 5 * 60_000,
  });
}

export function useClimateHistory(districtId?: string, params?: { start_date?: string; end_date?: string }) {
  return useQuery({
    queryKey: ["climate", "history", districtId, params],
    queryFn: () => fetchClimateHistory(districtId as string, params),
    enabled: Boolean(districtId),
  });
}

export function useClimateTrend(districtId?: string, metric = "temperature_avg_c", days = 30) {
  return useQuery({
    queryKey: ["climate", "trend", districtId, metric, days],
    queryFn: () => fetchClimateTrend(districtId as string, metric, days),
    enabled: Boolean(districtId),
  });
}
