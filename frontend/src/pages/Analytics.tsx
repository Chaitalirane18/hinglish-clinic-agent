import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, unwrap } from '../api/client';
import { Card, Empty, PageHeader, Spinner, StatCard as Stat } from '../components/ui';

const pct = (v?: number) => `${((v ?? 0) * 100).toFixed(0)}%`;

export default function Analytics() {
  const q = useQuery({
    queryKey: ['analytics'],
    queryFn: async () => unwrap(await api.GET('/api/analytics/summary')),
    refetchInterval: 30000,
  });
  if (q.isLoading) return <Spinner label="Loading analytics" />;
  const d = q.data;
  if (!d) return <Empty>No analytics available.</Empty>;
  const stages = Object.entries(d.stageLatency ?? {}).map(([stage, v]) => ({
    stage: stage.toUpperCase(),
    p50: Math.round(v.p50 ?? 0),
    p95: Math.round(v.p95 ?? 0),
  }));
  const perDay = d.callsPerDay ?? [];
  return (
    <div className="space-y-4">
      <PageHeader title="Analytics" subtitle="Call volume, booking success and latency" />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Calls today" value={String(d.callsToday)} />
        <Stat
          label="Booking success"
          value={pct(d.bookingSuccessRate)}
          hint="Completed actions ÷ attempted (last 30 days)"
        />
        <Stat
          label="Latency p95 (total)"
          value={`${Math.round(d.p95LatencyMs ?? 0)} ms`}
          hint={`avg ${Math.round(d.avgLatencyMs ?? 0)} ms`}
        />
        <Stat label="No-show rate" value={pct(d.noShowRate)} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Calls per day (14 days)">
          {perDay.length === 0 ? (
            <Empty>No calls yet.</Empty>
          ) : (
            <div className="h-64" role="img" aria-label="Bar chart of calls per day">
              <ResponsiveContainer>
                <BarChart data={perDay}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="date" fontSize={11} />
                  <YAxis allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="count" name="Calls" fill="#ff3f6c" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
        <Card title="Latency by stage (ms)">
          <div className="h-64" role="img" aria-label="Bar chart of p50 and p95 latency by stage">
            <ResponsiveContainer>
              <BarChart data={stages}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="stage" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="p50" fill="#0ea5e9" />
                <Bar dataKey="p95" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </div>
  );
}
