import { useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { District } from "../types/api";

export async function fetchDistricts(params?: { state?: string; search?: string }): Promise<District[]> {
  const { data } = await apiClient.get<District[]>("/districts", { params });
  return data;
}

export async function fetchDistrict(districtId: string): Promise<District> {
  const { data } = await apiClient.get<District>(`/districts/${districtId}`);
  return data;
}

export function useDistricts(params?: { state?: string; search?: string }) {
  return useQuery({
    queryKey: ["districts", params],
    queryFn: () => fetchDistricts(params),
    staleTime: 5 * 60 * 1000,
  });
}

export function useDistrict(districtId?: string) {
  return useQuery({
    queryKey: ["district", districtId],
    queryFn: () => fetchDistrict(districtId as string),
    enabled: Boolean(districtId),
  });
}
