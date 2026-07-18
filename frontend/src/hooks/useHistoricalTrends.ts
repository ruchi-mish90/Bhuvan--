import { useQuery } from '@tanstack/react-query';
import apiClient from '../lib/apiClient';
import { HistoricalTrends } from '../types/api';

export async function fetchHistoricalTrends(districtId: string): Promise<HistoricalTrends> {
  const { data } = await apiClient.get<HistoricalTrends>(`/historical-trends/${districtId}`);
  return data;
}

export function useHistoricalTrends(districtId?: string) {
  return useQuery({
    queryKey: ['historical-trends', districtId],
    queryFn: () => fetchHistoricalTrends(districtId as string),
    enabled: Boolean(districtId),
    staleTime: 5 * 60_000, // historical data changes rarely -- no need to refetch every 60s like live scores
  });
}
