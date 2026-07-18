import { useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { DistrictHealthDetail, DistrictHealthList } from "../types/api";

export async function fetchDistrictHealthList(params?: { state?: string }): Promise<DistrictHealthList> {
  const { data } = await apiClient.get<DistrictHealthList>("/district-health", { params });
  return data;
}

export async function fetchDistrictHealthDetail(districtId: string): Promise<DistrictHealthDetail> {
  const { data } = await apiClient.get<DistrictHealthDetail>(`/district-health/${districtId}`);
  return data;
}

export function useDistrictHealthList(params?: { state?: string }) {
  return useQuery({
    queryKey: ["district-health", params],
    queryFn: () => fetchDistrictHealthList(params),
    refetchInterval: 60_000,
  });
}

export function useDistrictHealthDetail(districtId?: string) {
  return useQuery({
    queryKey: ["district-health", "detail", districtId],
    queryFn: () => fetchDistrictHealthDetail(districtId as string),
    enabled: Boolean(districtId),
    refetchInterval: 60_000,
  });
}
