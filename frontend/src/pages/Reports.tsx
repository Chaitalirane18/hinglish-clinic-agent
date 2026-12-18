import { useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api, unwrap, type Schemas } from '../api/client';
import { useDoctors } from '../api/queries';
import {
  Badge,
  Button,
  Card,
  DataTable,
  Empty,
  Field,
  Input,
  PageHeader,
  Select,
  Spinner,
  StatCard,
} from '../components/ui';
import { addDays, fmtDateTime, isoDate, todayIso } from '../lib';

type Appt = Schemas['AppointmentDto'];

const STATUSES = ['BOOKED', 'COMPLETED', 'CANCELLED', 'NO_SHOW'] as const;
const STATUS_FILL: Record<string, string> = {
  BOOKED: '#ff3f6c',
  COMPLETED: '#10b981',
  CANCELLED: '#94a3b8',
  NO_SHOW: '#f59e0b',
};
const STATUS_TONE = {
  BOOKED: 'brand',
  COMPLETED: 'success',
  CANCELLED: 'neutral',
  NO_SHOW: 'warning',
} as const;
const PRESETS = [
  { label: '7 days', days: 7 },
  { label: '30 days', days: 30 },
  { label: '90 days', days: 90 },
];
const pct = (n: number, d: number) => (d ? `${Math.round((n / d) * 100)}%` : '—');
const rupees = (n: number) => `₹${n.toLocaleString('en-IN')}`;

function toCsv(rows: Appt[]) {
  const head = ['Date/time', 'Doctor', 'Patient', 'Phone', 'Status', 'Source'];
  const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;
  const lines = rows.map((a) =>
    [
      a.startsAt && fmtDateTime(a.startsAt),
      a.doctorName,
      a.patientName,
      a.patientPhone,
      a.status,
      a.source,
    ]
      .map(esc)
      .join(','),
  );
  return [head.map(esc).join(','), ...lines].join('\n');
}

function downloadCsv(rows: Appt[], from: string, to: string) {
  const url = URL.createObjectURL(new Blob([toCsv(rows)], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = `appointments_${from}_to_${to}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function Reports() {
  const doctors = useDoctors();
  const [from, setFrom] = useState(addDays(todayIso(), -29));
  const [to, setTo] = useState(todayIso());
  const [doctorId, setDoctorId] = useState('');
  const [status, setStatus] = useState('');

  const q = useQuery({
    queryKey: ['report', from, to, doctorId, status],
    queryFn: async () =>
      unwrap(
        await api.GET('/api/appointments', {
          params: {
            query: {
              from,
              to,
              doctorId: doctorId || undefined,
              status: (status || undefined) as Appt['status'],
            },
          },
        }),
      ),
  });

  const rows = useMemo(() => q.data ?? [], [q.data]);
  const stats = useMemo(() => {
    const fee = new Map(doctors.data?.map((d) => [d.id, Number(d.consultationFee ?? 0)]));
    const count = (s: string) => rows.filter((r) => r.status === s).length;
    const byDay = new Map<string, Record<string, number>>();
    const byDoctor = new Map<string, number>();
    let revenue = 0;
    for (const r of rows) {
      const day = isoDate(new Date(r.startsAt!));
      const d = byDay.get(day) ?? {};
      d[r.status!] = (d[r.status!] ?? 0) + 1;
      byDay.set(day, d);
      byDoctor.set(r.doctorName!, (byDoctor.get(r.doctorName!) ?? 0) + 1);
      if (r.status === 'COMPLETED' || r.status === 'BOOKED') revenue += fee.get(r.doctorId) ?? 0;
    }
    return {
      total: rows.length,
      booked: count('BOOKED'),
      completed: count('COMPLETED'),
      cancelled: count('CANCELLED'),
      noShow: count('NO_SHOW'),
      voice: rows.filter((r) => r.source === 'VOICE').length,
      revenue,
      perDay: [...byDay.entries()]
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([date, v]) => ({ date: date.slice(5), ...v })),
      perDoctor: [...byDoctor.entries()].map(([name, count]) => ({ name, count })),
    };
  }, [rows, doctors.data]);

  const sourceData = [
    { name: 'Voice (Maya)', value: stats.voice, fill: '#ff3f6c' },
    { name: 'Manual', value: stats.total - stats.voice, fill: '#0ea5e9' },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="Reports"
        subtitle="Appointment activity, outcomes and estimated revenue"
        actions={
          <Button
            variant="secondary"
            disabled={!rows.length}
            onClick={() => downloadCsv(rows, from, to)}
          >
            ⬇ Export CSV
          </Button>
        }
      />

      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="From">
            <Input
              type="date"
              value={from}
              max={to}
              onChange={(e) => e.target.value && setFrom(e.target.value)}
            />
          </Field>
          <Field label="To">
            <Input
              type="date"
              value={to}
              min={from}
              onChange={(e) => e.target.value && setTo(e.target.value)}
            />
          </Field>
          <Field label="Doctor">
            <Select value={doctorId} onChange={(e) => setDoctorId(e.target.value)}>
              <option value="">All doctors</option>
              {doctors.data?.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Status">
            <Select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All statuses</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s.replace('_', ' ')}
                </option>
              ))}
            </Select>
          </Field>
          <div className="mb-3 flex gap-1" role="group" aria-label="Quick range">
            {PRESETS.map((p) => (
              <Button
                key={p.days}
                variant="secondary"
                onClick={() => {
                  setTo(todayIso());
                  setFrom(addDays(todayIso(), -(p.days - 1)));
                }}
              >
                {p.label}
              </Button>
            ))}
          </div>
        </div>
      </Card>

      {q.isLoading ? (
        <Spinner label="Loading report" />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatCard
              label="Appointments"
              value={String(stats.total)}
              hint={`${stats.booked} upcoming / booked`}
            />
            <StatCard
              label="Completed"
              value={String(stats.completed)}
              hint={`${pct(stats.completed, stats.total)} of all`}
            />
            <StatCard
              label="Cancelled + no-show"
              value={String(stats.cancelled + stats.noShow)}
              hint={`${pct(stats.cancelled + stats.noShow, stats.total)} drop-off`}
            />
            <StatCard
              label="Est. revenue"
              value={rupees(stats.revenue)}
              hint={`Booked via Maya: ${pct(stats.voice, stats.total)}`}
            />
          </div>

          {!rows.length ? (
            <Empty>No appointments match these filters.</Empty>
          ) : (
            <>
              <div className="grid gap-4 lg:grid-cols-3">
                <Card title="Appointments per day" className="lg:col-span-2">
                  <div
                    className="h-64"
                    role="img"
                    aria-label="Stacked bar chart of appointments per day by status"
                  >
                    <ResponsiveContainer>
                      <BarChart data={stats.perDay}>
                        <CartesianGrid strokeDasharray="3 3" vertical={false} />
                        <XAxis dataKey="date" fontSize={11} />
                        <YAxis allowDecimals={false} />
                        <Tooltip />
                        <Legend />
                        {STATUSES.map((s) => (
                          <Bar
                            key={s}
                            dataKey={s}
                            stackId="a"
                            fill={STATUS_FILL[s]}
                            name={s.replace('_', ' ')}
                          />
                        ))}
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
                <Card title="Booked by">
                  <div
                    className="h-64"
                    role="img"
                    aria-label="Pie chart of voice versus manual bookings"
                  >
                    <ResponsiveContainer>
                      <PieChart>
                        <Pie
                          data={sourceData}
                          dataKey="value"
                          nameKey="name"
                          innerRadius={50}
                          outerRadius={80}
                          paddingAngle={2}
                        >
                          {sourceData.map((s) => (
                            <Cell key={s.name} fill={s.fill} />
                          ))}
                        </Pie>
                        <Tooltip />
                        <Legend />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                </Card>
              </div>

              <Card title="Workload by doctor">
                <div className="h-48" role="img" aria-label="Bar chart of appointments per doctor">
                  <ResponsiveContainer>
                    <BarChart data={stats.perDoctor} layout="vertical" margin={{ left: 20 }}>
                      <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                      <XAxis type="number" allowDecimals={false} />
                      <YAxis type="category" dataKey="name" width={130} fontSize={12} />
                      <Tooltip />
                      <Bar
                        dataKey="count"
                        name="Appointments"
                        fill="#ff3f6c"
                        radius={[0, 6, 6, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card title={`Detailed appointments (${rows.length})`}>
                <DataTable
                  rows={rows}
                  rowKey={(a) => a.id!}
                  columns={[
                    { header: 'When', cell: (a) => a.startsAt && fmtDateTime(a.startsAt) },
                    { header: 'Doctor', cell: (a) => a.doctorName },
                    {
                      header: 'Patient',
                      cell: (a) => (
                        <>
                          <span className="font-medium">{a.patientName}</span>
                          <span className="block text-xs text-slate-500">{a.patientPhone}</span>
                        </>
                      ),
                    },
                    {
                      header: 'Status',
                      cell: (a) => (
                        <Badge tone={STATUS_TONE[a.status!]}>{a.status!.replace('_', ' ')}</Badge>
                      ),
                    },
                    {
                      header: 'Source',
                      cell: (a) => (a.source === 'VOICE' ? '🎤 Maya' : '✍ Manual'),
                    },
                  ]}
                />
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}
