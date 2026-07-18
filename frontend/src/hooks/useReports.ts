import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import apiClient from "../lib/apiClient";
import { Report } from "../types/api";

export interface GenerateReportPayload {
  title: string;
  report_type: "district_summary" | "disaster_risk" | "climate_trend" | "custom";
  district_id?: string;
  parameters?: Record<string, unknown>;
  file_format?: string;
}

export async function fetchReports(): Promise<Report[]> {
  const { data } = await apiClient.get<Report[]>("/reports");
  return data;
}

export async function generateReport(payload: GenerateReportPayload): Promise<Report> {
  const { data } = await apiClient.post<Report>("/reports/generate", payload);
  return data;
}

export function useReports() {
  return useQuery({
    queryKey: ["reports"],
    queryFn: fetchReports,
    refetchInterval: 15_000, // pick up status changes (generating -> ready)
  });
}

export function useGenerateReport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: generateReport,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
  });
}

export function reportDownloadUrl(reportId: string): string {
  const base = (apiClient.defaults.baseURL ?? "").replace(/\/$/, "");
  return `${base}/reports/download/${reportId}`;
}
