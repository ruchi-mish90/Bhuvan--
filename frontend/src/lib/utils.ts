import { Severity } from '../types';

export function cn(...classes: (string | false | null | undefined)[]) {
  return classes.filter(Boolean).join(' ');
}

export const severityColor: Record<Severity, string> = {
  nominal: 'text-sat-green border-sat-green/30 bg-sat-green/10',
  watch: 'text-sat-amber border-sat-amber/30 bg-sat-amber/10',
  warning: 'text-signal border-signal/30 bg-signal/10',
  critical: 'text-sat-red border-sat-red/30 bg-sat-red/10',
};

export const severityDot: Record<Severity, string> = {
  nominal: 'bg-sat-green',
  watch: 'bg-sat-amber',
  warning: 'bg-signal',
  critical: 'bg-sat-red',
};

export const severityLabel: Record<Severity, string> = {
  nominal: 'Nominal',
  watch: 'Watch',
  warning: 'Warning',
  critical: 'Critical',
};

export function formatNumber(n: number): string {
  if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(1) + 'M';
  if (Math.abs(n) >= 1_000) return (n / 1_000).toFixed(1) + 'K';
  return n.toString();
}
