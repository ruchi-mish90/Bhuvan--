import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { AnomalySeries } from '../../types';

export default function AnomalyChart({ series, height = 280 }: { series: AnomalySeries[]; height?: number }) {
  if (!series || series.length === 0 || !series[0]?.data || series[0].data.length === 0) {
    return (
      <div
        className="flex items-center justify-center rounded-lg border border-glass-border text-sm text-ink-faint"
        style={{ height }}
      >
        No data available for this selection yet.
      </div>
    );
  }

  const merged = series[0].data.map((point, i) => {
    const row: Record<string, any> = { date: point.date };
    series.forEach((s) => (row[s.id] = s.data[i]?.value));
    return row;
  });

  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={merged} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
        <defs>
          {series.map((s) => (
            <linearGradient id={`grad-${s.id}`} key={s.id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity={0.35} />
              <stop offset="100%" stopColor={s.color} stopOpacity={0} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" vertical={false} />
        <XAxis dataKey="date" stroke="#5A6478" fontSize={11} tickLine={false} axisLine={false} />
        <YAxis stroke="#5A6478" fontSize={11} tickLine={false} axisLine={false} />
        <Tooltip
          contentStyle={{ background: '#0D1420', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
          labelStyle={{ color: '#8B97AC' }}
        />
        <Legend wrapperStyle={{ fontSize: 11, color: '#8B97AC' }} />
        {series.map((s) => (
          <Area
            key={s.id}
            type="monotone"
            dataKey={s.id}
            name={s.name}
            stroke={s.color}
            strokeWidth={2}
            fill={`url(#grad-${s.id})`}
            // Sparse series (e.g. AQI, which may have a single real reading
            // surrounded by nulls) have no neighboring point to draw a line
            // to. Dot markers make isolated points visible.
            dot={{ r: 3, strokeWidth: 0, fill: s.color }}
            activeDot={{ r: 5 }}
            connectNulls={false}
          />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}
