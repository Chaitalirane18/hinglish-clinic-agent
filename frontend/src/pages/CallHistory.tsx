import { useQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router-dom';
import { api, unwrap } from '../api/client';
import { Badge, Card, DataTable, Empty, PageHeader, Spinner } from '../components/ui';
import { fmtDateTime } from '../lib';

const OUTCOME_TONE: Record<string, 'success' | 'info' | 'warning' | 'neutral' | 'danger'> = {
  BOOKED: 'success',
  RESCHEDULED: 'info',
  CANCELLED: 'warning',
  INFO_ONLY: 'neutral',
  FAILED: 'danger',
};

export const fmtDuration = (s?: number | null) =>
  s == null ? '—' : `${Math.floor(s / 60)}m ${s % 60}s`;

export default function CallHistory() {
  const q = useQuery({
    queryKey: ['sessions'],
    queryFn: async () => unwrap(await api.GET('/api/voice/sessions')),
  });
  if (q.isLoading) return <Spinner label="Loading calls" />;
  if (!q.data?.length) return <Empty>No calls yet. Start one from the Call Console.</Empty>;
  return (
    <>
      <PageHeader title="Call history" subtitle="Every conversation Maya has handled" />
      <Card>
        <DataTable
          rows={q.data}
          rowKey={(s) => s.id!}
          columns={[
            { header: 'Started', cell: (s) => s.startedAt && fmtDateTime(s.startedAt) },
            {
              header: 'Outcome',
              cell: (s) => (
                <Badge tone={OUTCOME_TONE[s.outcome ?? ''] ?? 'neutral'}>
                  {s.outcome ?? 'IN PROGRESS'}
                </Badge>
              ),
            },
            { header: 'Duration', cell: (s) => fmtDuration(s.durationSeconds) },
            {
              header: '',
              align: 'right',
              cell: (s) => (
                <Link
                  className="font-semibold text-brand-700 hover:underline"
                  to={`/history/${s.id}`}
                >
                  Replay
                </Link>
              ),
            },
          ]}
        />
      </Card>
    </>
  );
}

export function CallDetail() {
  const { id } = useParams();
  const q = useQuery({
    queryKey: ['sessions', id],
    queryFn: async () =>
      unwrap(await api.GET('/api/voice/sessions/{id}', { params: { path: { id: id! } } })),
  });
  if (q.isLoading) return <Spinner label="Loading call" />;
  const events = q.data?.events ?? [];
  return (
    <div className="space-y-4">
      <Link to="/history" className="text-sm text-brand-700 underline">
        ← All calls
      </Link>
      <Card
        title={`Call ${q.data?.session?.startedAt ? fmtDateTime(q.data.session.startedAt) : ''} · ${q.data?.session?.outcome ?? 'in progress'}`}
      >
        {events.length === 0 ? (
          <Empty>No events recorded.</Empty>
        ) : (
          <ol className="space-y-3">
            {events.map((e) => {
              const p = (e.payload ?? {}) as Record<string, unknown>;
              if (e.kind === 'USER_TEXT' || e.kind === 'AGENT_TEXT') {
                const user = e.kind === 'USER_TEXT';
                return (
                  <li key={e.id} className={`flex ${user ? 'justify-end' : ''}`}>
                    <div
                      className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${user ? 'bg-brand-600 text-white' : 'bg-slate-100'}`}
                    >
                      <div>{String(p.text ?? '')}</div>
                      <div className="mt-1 text-[10px] opacity-70">
                        {[
                          e.sttMs != null && `STT ${e.sttMs}ms`,
                          e.llmMs != null && `LLM ${e.llmMs}ms`,
                          e.ttsMs != null && `TTS ${e.ttsMs}ms`,
                        ]
                          .filter(Boolean)
                          .join(' · ')}
                      </div>
                    </div>
                  </li>
                );
              }
              return (
                <li key={e.id} className="ml-4 border-l-4 border-amber-300 pl-3 text-xs">
                  <b>
                    {e.kind === 'TOOL_CALL' ? '⚙ call' : '↩ result'} {String(p.name)}
                  </b>
                  <pre className="mt-1 overflow-x-auto rounded bg-slate-50 p-2">
                    {JSON.stringify(e.kind === 'TOOL_CALL' ? p.arguments : p.result, null, 1)}
                  </pre>
                </li>
              );
            })}
          </ol>
        )}
      </Card>
    </div>
  );
}
