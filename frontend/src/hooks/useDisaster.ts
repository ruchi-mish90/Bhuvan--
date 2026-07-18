import { useQueries, useQuery } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { DisasterOverview, DisasterType } from "../types/api";

const DISASTER_TYPES: DisasterType[] = ["flood", "cyclone", "drought", "heatwave"];

export async function fetchDisasterOverview(type: DisasterType): Promise<DisasterOverview> {
  const { data } = await apiClient.get<DisasterOverview>(`/disaster/${type}`);
  return data;
}

export function useDisasterOverview(type: DisasterType) {
  return useQuery({
    queryKey: ["disaster", type],
    queryFn: () => fetchDisasterOverview(type),
    refetchInterval: 60_000,
  });
}

/** Fetches all four disaster-type overviews in parallel; used for cross-hazard views. */
export function useAllDisasterOverviews() {
  const results = useQueries({
    queries: DISASTER_TYPES.map((type) => ({
      queryKey: ["disaster", type],
      queryFn: () => fetchDisasterOverview(type),
      refetchInterval: 60_000,
    })),
  });

  return {
    data: DISASTER_TYPES.map((type, i) => ({ type, overview: results[i].data })),
    isLoading: results.some((r) => r.isLoading),
    isError: results.some((r) => r.isError),
    refetch: () => results.forEach((r) => r.refetch()),
  };
}
