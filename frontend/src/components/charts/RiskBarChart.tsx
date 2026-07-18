import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';

export default function RiskBarChart({ data, height = 260 }: { data: { state: string; avgRisk: number }[]; height?: number }) {
  const colorFor = (v: number) => (v >= 80 ? '#FB7185' : v >= 60 ? '#FF6B35' : v >= 40 ? '#FBBF24' : '#6EE7B7');
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" horizontal={false} />
        <XAxis type="number" stroke="#5A6478" fontSize={11} tickLine={false} axisLine={false} domain={[0, 100]} />
        <YAxis type="category" dataKey="state" stroke="#8B97AC" fontSize={11} tickLine={false} axisLine={false} width={110} />
        <Tooltip
          cursor={{ fill: 'rgba(255,255,255,0.03)' }}
          contentStyle={{ background: '#0D1420', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
        />
        <Bar dataKey="avgRisk" radius={[0, 4, 4, 0]} barSize={14}>
          {data.map((d, i) => (
            <Cell key={i} fill={colorFor(d.avgRisk)} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
