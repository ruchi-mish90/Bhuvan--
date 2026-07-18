import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { Simulation, SimulationRunRequest } from "../types/api";

export async function runSimulation(payload: SimulationRunRequest): Promise<Simulation> {
  const { data } = await apiClient.post<Simulation>("/simulation/run", payload);
  return data;
}

export async function fetchSimulation(simulationId: string): Promise<Simulation> {
  const { data } = await apiClient.get<Simulation>(`/simulation/${simulationId}`);
  return data;
}

export function useRunSimulation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: runSimulation,
    onSuccess: (sim) => {
      queryClient.setQueryData(["simulation", sim.id], sim);
    },
  });
}

/** Polls a running simulation until it reaches a terminal status. */
export function useSimulationStatus(simulationId?: string) {
  return useQuery({
    queryKey: ["simulation", simulationId],
    queryFn: () => fetchSimulation(simulationId as string),
    enabled: Boolean(simulationId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 2000 : false;
    },
  });
}
