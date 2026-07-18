import { useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { SatelliteImage, SatelliteLayer } from "../types/api";

export async function fetchSatelliteImages(params?: { district_id?: string; layer_type?: string; limit?: number }): Promise<SatelliteImage[]> {
  const { data } = await apiClient.get<SatelliteImage[]>("/satellite/images", { params });
  return data;
}

export async function fetchSatelliteLayers(): Promise<SatelliteLayer[]> {
  const { data } = await apiClient.get<SatelliteLayer[]>("/satellite/layers");
  return data;
}

export async function fetchSatelliteHistory(districtId: string, days = 90): Promise<SatelliteImage[]> {
  const { data } = await apiClient.get<SatelliteImage[]>("/satellite/history", { params: { district_id: districtId, days } });
  return data;
}

export function useSatelliteImages(params?: { district_id?: string; layer_type?: string; limit?: number }) {
  return useQuery({
    queryKey: ["satellite", "images", params],
    queryFn: () => fetchSatelliteImages(params),
    refetchInterval: 60_000,
  });
}

export function useSatelliteLayers() {
  return useQuery({
    queryKey: ["satellite", "layers"],
    queryFn: fetchSatelliteLayers,
    staleTime: 5 * 60 * 1000,
  });
}
