import { useState } from 'react';
import AppLayout from '../components/layout/AppLayout';
import GlassCard from '../components/ui/GlassCard';
import Button from '../components/ui/Button';
import ErrorState from '../components/ui/ErrorState';
import { TableRowSkeleton } from '../components/ui/Skeleton';
import { useDistricts } from '../hooks/useDistricts';
import { useReports, useGenerateReport, GenerateReportPayload, reportDownloadUrl } from '../hooks/useReports';
import { cn } from '../lib/utils';
import { FileText, Download, Loader2, Plus } from 'lucide-react';

const reportTypeOptions: { value: GenerateReportPayload['report_type']; label: string }[] = [
  { value: 'climate_trend', label: 'Climate Summary' },
  { value: 'disaster_risk', label: 'Disaster Risk' },
  { value: 'district_summary', label: 'District Deep-Dive' },
  { value: 'custom', label: 'Custom' },
];

const statusStyle: Record<string, string> = {
  ready: 'text-sat-green border-sat-green/30 bg-sat-green/10',
  generating: 'text-telemetry border-telemetry/30 bg-telemetry/10',
  pending: 'text-sat-amber border-sat-amber/30 bg-sat-amber/10',
  failed: 'text-sat-red border-sat-red/30 bg-sat-red/10',
};

export default function Reports() {
  const districts = useDistricts();
  const reports = useReports();
  const generate = useGenerateReport();

  const [reportType, setReportType] = useState<GenerateReportPayload['report_type']>('climate_trend');
  const [districtId, setDistrictId] = useState<string>('');
  const [format, setFormat] = useState('pdf');

  const selectedDistrictName = (districts.data ?? []).find((d) => d.id === districtId);

  function handleGenerate() {
    const title = `${reportTypeOptions.find((o) => o.value === reportType)?.label} — ${selectedDistrictName ? `${selectedDistrictName.name}, ${selectedDistrictName.state}` : 'All India'}`;
    generate.mutate({
      title,
      report_type: reportType,
      district_id: districtId || undefined,
      file_format: format,
    });
  }

  if (reports.isError) {
    return (
      <AppLayout title="Reports">
        <ErrorState onRetry={() => reports.refetch()} message="Could not reach the reports API." />
      </AppLayout>
    );
  }

  return (
    <AppLayout title="Reports">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[340px_1fr]">
        <GlassCard>
          <p className="label-eyebrow flex items-center gap-1.5"><Plus size={12} /> Generate Report</p>
          <div className="mt-4 space-y-4">
            <div>
              <p className="mb-1.5 text-xs text-ink-muted">Report Type</p>
              <select
                value={reportType}
                onChange={(e) => setReportType(e.target.value as GenerateReportPayload['report_type'])}
                className="w-full rounded-lg border border-glass-border bg-void-600 px-3 py-2.5 text-sm text-ink-primary focus:outline-none focus:border-telemetry/40"
              >
                {reportTypeOptions.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
              </select>
            </div>
            <div>
              <p className="mb-1.5 text-xs text-ink-muted">District</p>
              <select
                value={districtId}
                onChange={(e) => setDistrictId(e.target.value)}
                className="w-full rounded-lg border border-glass-border bg-void-600 px-3 py-2.5 text-sm text-ink-primary focus:outline-none focus:border-telemetry/40"
              >
                <option value="">All India</option>
                {(districts.data ?? []).map((d) => <option key={d.id} value={d.id}>{d.name}, {d.state}</option>)}
              </select>
            </div>
            <div>
              <p className="mb-1.5 text-xs text-ink-muted">Output Format</p>
              <div className="flex gap-2">
                {['pdf', 'csv', 'geojson'].map((f) => (
                  <button
                    key={f}
                    onClick={() => setFormat(f)}
                    className={cn(
                      'rounded-md border px-2.5 py-1.5 font-mono text-[11px] uppercase transition-colors',
                      format === f ? 'border-signal/50 bg-signal/10 text-signal' : 'border-glass-border text-ink-muted'
                    )}
                  >
                    {f}
                  </button>
                ))}
              </div>
            </div>
            <Button
              className="w-full"
              disabled={generate.isPending}
              icon={generate.isPending ? <Loader2 size={15} className="animate-spin" /> : <FileText size={15} />}
              onClick={handleGenerate}
            >
              {generate.isPending ? 'Queuing report…' : 'Generate Report'}
            </Button>
            {generate.isError && <p className="text-[11px] text-sat-red">Could not queue the report. Check the backend report worker.</p>}
            <p className="text-[11px] leading-relaxed text-ink-faint">Reports are queued on the backend and compiled from the latest ingested climate, disaster, and satellite data.</p>
          </div>
        </GlassCard>

        <GlassCard hud={false}>
          <p className="label-eyebrow">Report Library</p>
          <p className="mb-4 font-display text-sm text-ink-primary">{reports.data?.length ?? 0} reports</p>
          <div className="flex flex-col divide-y divide-glass-border">
            {reports.isLoading && Array.from({ length: 4 }).map((_, i) => <TableRowSkeleton key={i} />)}
            {!reports.isLoading && (reports.data?.length ?? 0) === 0 && (
              <p className="py-6 text-center text-sm text-ink-faint">No reports yet. Generate one to get started.</p>
            )}
            {reports.data?.map((r) => (
              <div key={r.id} className="flex flex-col gap-3 rounded-lg px-2 py-4 transition-colors hover:bg-white/[0.03] sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-start gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-glass-border bg-white/5 text-ink-muted">
                    <FileText size={16} />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-ink-primary">{r.title}</p>
                    <p className="mt-0.5 text-xs text-ink-muted capitalize">{r.report_type.replace('_', ' ')} · {r.file_format.toUpperCase()}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 pl-13 sm:pl-0">
                  <span className={cn('rounded-full border px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider', statusStyle[r.status] ?? statusStyle.pending)}>{r.status}</span>
                  {r.status === 'ready' && (
                    <a
                      href={reportDownloadUrl(r.id)}
                      target="_blank"
                      rel="noreferrer"
                      className="flex h-8 w-8 items-center justify-center rounded-md border border-glass-border text-ink-muted hover:text-ink-primary hover:border-telemetry/40"
                    >
                      <Download size={14} />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </AppLayout>
  );
}
