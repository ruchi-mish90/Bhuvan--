import { useQuery, useQueryClient } from "@tanstack/react-query";

export interface SimulationOverlay {
  districtId: string;
  districtName: string;
  state: string;
  latitude: number;
  longitude: number;
  disasterType: string;
  riskLevel: string;
  riskIndex: number;
  confidencePct: number;
  generatedAt: string;
}

const OVERLAY_KEY = ["simulationOverlay"] as const;

/**
 * Shares the most recent completed simulation result between Simulation Lab
 * and the Digital Twin globe, without a separate state library. This is a
 * standard React Query pattern: the cache entry itself IS the shared state --
 * queryFn only ever supplies the initial `null`, and every subsequent
 * `setOverlay` call updates the cache directly, which re-renders every
 * component subscribed to this query key (both pages, simultaneously).
 */
export function useSimulationOverlay() {
  const queryClient = useQueryClient();

  const { data } = useQuery({
    queryKey: OVERLAY_KEY,
    queryFn: (): SimulationOverlay | null => null,
    staleTime: Infinity,
    gcTime: Infinity,
  });

  function setOverlay(overlay: SimulationOverlay) {
    queryClient.setQueryData(OVERLAY_KEY, overlay);
  }

  function clearOverlay() {
    queryClient.setQueryData(OVERLAY_KEY, null);
  }

  return { overlay: data ?? null, setOverlay, clearOverlay };
}
