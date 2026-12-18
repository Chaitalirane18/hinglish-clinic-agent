import { useMutation, useQueries, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type FormEvent } from 'react';
import { api, unwrap, type Schemas } from '../api/client';
import { useDoctors, usePatients, useSlots } from '../api/queries';
import { useToast } from '../components/Toast';
import {
  Button,
  Card,
  Empty,
  Field,
  Input,
  Modal,
  PageHeader,
  Select,
  Spinner,
} from '../components/ui';
import { STATUS_COLORS, addDays, fmtDateTime, fmtTime, mondayOf, todayIso, weekday } from '../lib';

type Appt = Schemas['AppointmentDto'];

const fetchDay = async (date: string, doctorId?: string): Promise<Appt[]> =>
  unwrap(await api.GET('/api/appointments', { params: { query: { date, doctorId } } }));

function ApptChip({ a, onClick }: { a: Appt; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`block w-full rounded border px-2 py-1 text-left text-xs ${STATUS_COLORS[a.status ?? 'BOOKED']}`}
    >
      <span className="font-semibold">{a.startsAt && fmtTime(a.startsAt)}</span> {a.patientName}
      <span className="ml-1 opacity-70">({a.source === 'VOICE' ? '🎤' : '✍'})</span>
    </button>
  );
}

const HALF_HOURS = Array.from({ length: 16 }, (_, i) => {
  const h = 10 + Math.floor(i / 2);
  return `${String(h).padStart(2, '0')}:${i % 2 ? '30' : '00'}`;
});

export default function Calendar() {
  const doctors = useDoctors();
  const [view, setView] = useState<'day' | 'week'>('day');
  const [date, setDate] = useState(todayIso());
  const [doctorId, setDoctorId] = useState<string>();
  const [selected, setSelected] = useState<Appt | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!doctorId && doctors.data?.length) setDoctorId(doctors.data[0].id);
  }, [doctors.data, doctorId]);

  const days =
    view === 'day' ? [date] : Array.from({ length: 7 }, (_, i) => addDays(mondayOf(date), i));
  const results = useQueries({
    queries: days.map((d) => ({
      queryKey: ['appointments', doctorId, d],
      enabled: !!doctorId,
      queryFn: () => fetchDay(d, doctorId),
    })),
  });
  const loading = results.some((r) => r.isLoading);
  const step = view === 'day' ? 1 : 7;

  return (
    <div className="space-y-4">
      <PageHeader title="Calendar" subtitle="Appointments booked by voice and by staff" />
      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Doctor">
            <Select value={doctorId ?? ''} onChange={(e) => setDoctorId(e.target.value)}>
              {doctors.data?.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} · {d.specialization}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Date">
            <Input
              type="date"
              value={date}
              onChange={(e) => e.target.value && setDate(e.target.value)}
            />
          </Field>
          <div className="mb-3 flex gap-1">
            <Button
              variant="secondary"
              onClick={() => setDate(addDays(date, -step))}
              aria-label="Previous"
            >
              ‹
            </Button>
            <Button variant="secondary" onClick={() => setDate(todayIso())}>
              Today
            </Button>
            <Button
              variant="secondary"
              onClick={() => setDate(addDays(date, step))}
              aria-label="Next"
            >
              ›
            </Button>
          </div>
          <div className="mb-3 flex gap-1" role="group" aria-label="View">
            {(['day', 'week'] as const).map((v) => (
              <Button
                key={v}
                variant={view === v ? 'primary' : 'secondary'}
                aria-pressed={view === v}
                onClick={() => setView(v)}
              >
                {v === 'day' ? 'Day' : 'Week'}
              </Button>
            ))}
          </div>
          <Button className="mb-3 ml-auto" onClick={() => setCreating(true)}>
            + New appointment
          </Button>
        </div>
      </Card>

      {loading || doctors.isLoading ? (
        <Spinner label="Loading appointments" />
      ) : view === 'day' ? (
        <Card title={weekday(date)}>
          {(results[0].data ?? []).length === 0 && <Empty>No appointments on this day.</Empty>}
          <div className="mt-3 divide-y">
            {HALF_HOURS.map((slot) => {
              const here = (results[0].data ?? []).filter(
                (a) => a.startsAt && fmtTime(a.startsAt) === slot,
              );
              return (
                <div key={slot} className="grid grid-cols-[60px_1fr] gap-2 py-1 text-sm">
                  <span className="text-slate-400">{slot}</span>
                  <div className="space-y-1">
                    {here.map((a) => (
                      <ApptChip key={a.id} a={a} onClick={() => setSelected(a)} />
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      ) : (
        <div className="grid gap-2 md:grid-cols-7">
          {days.map((d, i) => (
            <Card
              key={d}
              title={weekday(d)}
              className={d === todayIso() ? 'ring-2 ring-brand-400' : ''}
            >
              <div className="space-y-1">
                {(results[i].data ?? []).length === 0 && (
                  <p className="text-xs text-slate-400">—</p>
                )}
                {(results[i].data ?? []).map((a) => (
                  <ApptChip key={a.id} a={a} onClick={() => setSelected(a)} />
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      <div className="flex flex-wrap gap-2 text-xs" aria-label="Legend">
        {Object.entries(STATUS_COLORS).map(([k, c]) => (
          <span key={k} className={`rounded border px-2 py-0.5 ${c}`}>
            {k}
          </span>
        ))}
      </div>

      {selected && <DetailsDialog appt={selected} onClose={() => setSelected(null)} />}
      {creating && (
        <CreateDialog
          defaultDoctor={doctorId}
          defaultDate={date}
          onClose={() => setCreating(false)}
        />
      )}
    </div>
  );
}

function DetailsDialog({ appt, onClose }: { appt: Appt; onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [rescheduling, setRescheduling] = useState(false);
  const [date, setDate] = useState(appt.startsAt ? appt.startsAt.slice(0, 10) : todayIso());
  const [slot, setSlot] = useState('');
  const slots = useSlots(appt.doctorId, date);
  const done = () => {
    void qc.invalidateQueries({ queryKey: ['appointments'] });
    onClose();
  };
  const cancel = useMutation({
    mutationFn: async () =>
      unwrap(await api.DELETE('/api/appointments/{id}', { params: { path: { id: appt.id! } } })),
    onSuccess: () => {
      toast.push('success', 'Appointment cancelled');
      done();
    },
  });
  const move = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.PUT('/api/appointments/{id}/reschedule', {
          params: { path: { id: appt.id! } },
          body: { startsAt: slot },
        }),
      ),
    onSuccess: () => {
      toast.push('success', 'Appointment rescheduled');
      done();
    },
  });
  const booked = appt.status === 'BOOKED';

  return (
    <Modal open onClose={onClose} title="Appointment details">
      <dl className="mb-4 grid grid-cols-[110px_1fr] gap-y-1 text-sm">
        <dt className="text-slate-500">Patient</dt>
        <dd>
          {appt.patientName} · {appt.patientPhone}
        </dd>
        <dt className="text-slate-500">Doctor</dt>
        <dd>{appt.doctorName}</dd>
        <dt className="text-slate-500">When</dt>
        <dd>{appt.startsAt && fmtDateTime(appt.startsAt)}</dd>
        <dt className="text-slate-500">Status</dt>
        <dd>{appt.status}</dd>
        <dt className="text-slate-500">Booked via</dt>
        <dd>{appt.source}</dd>
      </dl>
      {rescheduling && booked && (
        <div className="mb-4 rounded-xl bg-slate-50 p-3">
          <Field label="New date">
            <Input
              type="date"
              value={date}
              onChange={(e) => {
                setDate(e.target.value);
                setSlot('');
              }}
            />
          </Field>
          <Field label="Free slots">
            {slots.isLoading ? (
              <Spinner />
            ) : (
              <Select value={slot} onChange={(e) => setSlot(e.target.value)}>
                <option value="">Select a time…</option>
                {slots.data?.map((s) => (
                  <option key={s.startsAt} value={s.startsAt}>
                    {s.start}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {slots.data?.length === 0 && (
            <p className="text-sm text-slate-500">No free slots on this date.</p>
          )}
          <Button disabled={!slot || move.isPending} onClick={() => move.mutate()}>
            Confirm reschedule
          </Button>
        </div>
      )}
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="secondary" onClick={onClose}>
          Close
        </Button>
        {booked && !rescheduling && (
          <Button variant="secondary" onClick={() => setRescheduling(true)}>
            Reschedule…
          </Button>
        )}
        {booked && (
          <Button
            variant="danger"
            disabled={cancel.isPending}
            onClick={() => window.confirm('Cancel this appointment?') && cancel.mutate()}
          >
            Cancel appointment
          </Button>
        )}
      </div>
    </Modal>
  );
}

function CreateDialog({
  defaultDoctor,
  defaultDate,
  onClose,
}: {
  defaultDoctor?: string;
  defaultDate: string;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const toast = useToast();
  const doctors = useDoctors();
  const patients = usePatients();
  const [doctorId, setDoctorId] = useState(defaultDoctor ?? '');
  const [date, setDate] = useState(defaultDate);
  const [slot, setSlot] = useState('');
  const [patientId, setPatientId] = useState('');
  const [newName, setNewName] = useState('');
  const [newPhone, setNewPhone] = useState('');
  const slots = useSlots(doctorId, date);

  const create = useMutation({
    mutationFn: async () => {
      let pid = patientId;
      if (!pid) {
        const p = unwrap(
          await api.POST('/api/patients', { body: { name: newName, phone: newPhone } }),
        );
        pid = p.id!;
        void qc.invalidateQueries({ queryKey: ['patients'] });
      }
      return unwrap(
        await api.POST('/api/appointments', { body: { doctorId, patientId: pid, startsAt: slot } }),
      );
    },
    onSuccess: () => {
      toast.push('success', 'Appointment booked');
      void qc.invalidateQueries({ queryKey: ['appointments'] });
      onClose();
    },
  });
  const valid = doctorId && slot && (patientId || (newName.trim() && newPhone.trim()));

  function submit(e: FormEvent) {
    e.preventDefault();
    if (valid) create.mutate();
  }

  return (
    <Modal open onClose={onClose} title="New appointment">
      <form onSubmit={submit}>
        <Field label="Doctor">
          <Select
            value={doctorId}
            onChange={(e) => {
              setDoctorId(e.target.value);
              setSlot('');
            }}
            required
          >
            <option value="">Select…</option>
            {doctors.data
              ?.filter((d) => d.active)
              .map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
          </Select>
        </Field>
        <Field label="Date">
          <Input
            type="date"
            value={date}
            onChange={(e) => {
              setDate(e.target.value);
              setSlot('');
            }}
            required
          />
        </Field>
        <Field label="Time (free slots)">
          <Select value={slot} onChange={(e) => setSlot(e.target.value)} required>
            <option value="">
              {slots.isLoading
                ? 'Loading…'
                : slots.data?.length === 0
                  ? 'No free slots'
                  : 'Select…'}
            </option>
            {slots.data?.map((s) => (
              <option key={s.startsAt} value={s.startsAt}>
                {s.start}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Patient">
          <Select value={patientId} onChange={(e) => setPatientId(e.target.value)}>
            <option value="">+ New patient</option>
            {patients.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} · {p.phone}
              </option>
            ))}
          </Select>
        </Field>
        {!patientId && (
          <div className="grid gap-2 sm:grid-cols-2">
            <Field label="Name">
              <Input value={newName} onChange={(e) => setNewName(e.target.value)} />
            </Field>
            <Field label="Phone">
              <Input
                inputMode="tel"
                value={newPhone}
                onChange={(e) => setNewPhone(e.target.value)}
              />
            </Field>
          </div>
        )}
        <div className="mt-2 flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Close
          </Button>
          <Button type="submit" disabled={!valid || create.isPending}>
            Book
          </Button>
        </div>
      </form>
    </Modal>
  );
}
