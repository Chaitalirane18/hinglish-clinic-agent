import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState, type FormEvent } from 'react';
import { api, unwrap, type Schemas } from '../api/client';
import { useDoctors } from '../api/queries';
import { useToast } from '../components/Toast';
import {
  Badge,
  Button,
  Card,
  Checkbox,
  DataTable,
  Empty,
  Field,
  Input,
  Modal,
  PageHeader,
  Select,
  Spinner,
  Tabs,
} from '../components/ui';

type Doctor = Schemas['DoctorDto'];
type Hours = Schemas['WorkingHoursDto'];
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export default function Admin() {
  return (
    <>
      <PageHeader title="Admin" subtitle="Doctors, working hours and staff accounts" />
      <Tabs
        tabs={[
          { label: 'Doctors', content: <DoctorsTab /> },
          { label: 'Working hours', content: <HoursTab /> },
          { label: 'Users', content: <UsersTab /> },
        ]}
      />
    </>
  );
}

function DoctorsTab() {
  const doctors = useDoctors();
  const [editing, setEditing] = useState<Doctor | 'new' | null>(null);
  if (doctors.isLoading) return <Spinner />;
  return (
    <Card title="Doctors">
      <div className="mb-3 flex justify-end">
        <Button onClick={() => setEditing('new')}>+ Add doctor</Button>
      </div>
      {!doctors.data?.length ? (
        <Empty>No doctors yet.</Empty>
      ) : (
        <DataTable
          rows={doctors.data}
          rowKey={(d) => d.id!}
          columns={[
            { header: 'Name', cell: (d) => <span className="font-medium">{d.name}</span> },
            { header: 'Specialization', cell: (d) => d.specialization },
            { header: 'Fee (₹)', cell: (d) => d.consultationFee },
            {
              header: 'Status',
              cell: (d) => (
                <Badge tone={d.active ? 'success' : 'neutral'}>
                  {d.active ? 'Active' : 'Inactive'}
                </Badge>
              ),
            },
            {
              header: '',
              align: 'right',
              cell: (d) => (
                <Button variant="secondary" onClick={() => setEditing(d)}>
                  Edit
                </Button>
              ),
            },
          ]}
        />
      )}
      {editing && (
        <DoctorDialog
          doctor={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </Card>
  );
}

function DoctorDialog({ doctor, onClose }: { doctor: Doctor | null; onClose: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [name, setName] = useState(doctor?.name ?? '');
  const [spec, setSpec] = useState(doctor?.specialization ?? '');
  const [fee, setFee] = useState(String(doctor?.consultationFee ?? 500));
  const [active, setActive] = useState(doctor?.active ?? true);
  const save = useMutation({
    mutationFn: async () => {
      const body = { name, specialization: spec, consultationFee: Number(fee), active };
      return doctor
        ? unwrap(await api.PUT('/api/doctors/{id}', { params: { path: { id: doctor.id! } }, body }))
        : unwrap(await api.POST('/api/doctors', { body }));
    },
    onSuccess: () => {
      toast.push('success', 'Doctor saved');
      void qc.invalidateQueries({ queryKey: ['doctors'] });
      onClose();
    },
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    save.mutate();
  }
  return (
    <Modal open onClose={onClose} title={doctor ? 'Edit doctor' : 'Add doctor'}>
      <form onSubmit={submit}>
        <Field label="Name">
          <Input required value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Specialization">
          <Input required value={spec} onChange={(e) => setSpec(e.target.value)} />
        </Field>
        <Field label="Consultation fee (₹)">
          <Input
            type="number"
            min={0}
            required
            value={fee}
            onChange={(e) => setFee(e.target.value)}
          />
        </Field>
        <Checkbox
          label="Active (bookable)"
          checked={active}
          onChange={(e) => setActive(e.target.checked)}
        />
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={save.isPending}>
            Save
          </Button>
        </div>
      </form>
    </Modal>
  );
}

function HoursTab() {
  const doctors = useDoctors();
  const qc = useQueryClient();
  const toast = useToast();
  const [doctorId, setDoctorId] = useState('');
  const [rows, setRows] = useState<Hours[]>([]);
  useEffect(() => {
    if (!doctorId && doctors.data?.length) setDoctorId(doctors.data[0].id!);
  }, [doctors.data, doctorId]);
  const hours = useQuery({
    queryKey: ['hours', doctorId],
    enabled: !!doctorId,
    queryFn: async () =>
      unwrap(
        await api.GET('/api/doctors/{id}/working-hours', { params: { path: { id: doctorId } } }),
      ),
  });
  useEffect(() => {
    if (hours.data)
      setRows(
        hours.data.map((h) => ({
          ...h,
          startTime: h.startTime.slice(0, 5),
          endTime: h.endTime.slice(0, 5),
        })),
      );
  }, [hours.data]);
  const save = useMutation({
    mutationFn: async () =>
      unwrap(
        await api.PUT('/api/doctors/{id}/working-hours', {
          params: { path: { id: doctorId } },
          body: rows,
        }),
      ),
    onSuccess: () => {
      toast.push('success', 'Working hours saved');
      void qc.invalidateQueries({ queryKey: ['hours', doctorId] });
      void qc.invalidateQueries({ queryKey: ['slots'] });
    },
  });
  const patch = (i: number, p: Partial<Hours>) =>
    setRows((r) => r.map((x, j) => (j === i ? { ...x, ...p } : x)));
  return (
    <Card title="Working hours">
      <Field label="Doctor">
        <Select value={doctorId} onChange={(e) => setDoctorId(e.target.value)}>
          {doctors.data?.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
      </Field>
      {hours.isLoading ? (
        <Spinner />
      ) : (
        <>
          <p className="mb-2 text-xs text-slate-500">
            One row per window. Add two rows for a lunch break. A day with no rows is closed.
          </p>
          {rows.length === 0 && <Empty>No working hours: this doctor is closed all week.</Empty>}
          <div className="space-y-2">
            {rows.map((r, i) => (
              <div key={i} className="flex flex-wrap items-center gap-2">
                <Select
                  aria-label="Day"
                  className="!w-24"
                  value={r.dayOfWeek}
                  onChange={(e) => patch(i, { dayOfWeek: Number(e.target.value) })}
                >
                  {DAYS.map((d, j) => (
                    <option key={d} value={j + 1}>
                      {d}
                    </option>
                  ))}
                </Select>
                <Input
                  aria-label="Start"
                  className="!w-28"
                  type="time"
                  value={r.startTime}
                  onChange={(e) => patch(i, { startTime: e.target.value })}
                />
                <Input
                  aria-label="End"
                  className="!w-28"
                  type="time"
                  value={r.endTime}
                  onChange={(e) => patch(i, { endTime: e.target.value })}
                />
                <Input
                  aria-label="Slot minutes"
                  className="!w-20"
                  type="number"
                  min={5}
                  step={5}
                  value={r.slotMinutes}
                  onChange={(e) => patch(i, { slotMinutes: Number(e.target.value) })}
                />
                <span className="text-xs text-slate-500">min</span>
                <Button
                  variant="secondary"
                  aria-label="Remove row"
                  onClick={() => setRows((x) => x.filter((_, j) => j !== i))}
                >
                  ✕
                </Button>
              </div>
            ))}
          </div>
          <div className="mt-4 flex gap-2">
            <Button
              variant="secondary"
              onClick={() =>
                setRows((r) => [
                  ...r,
                  { dayOfWeek: 1, startTime: '10:00', endTime: '13:00', slotMinutes: 30 },
                ])
              }
            >
              + Add window
            </Button>
            <Button disabled={save.isPending} onClick={() => save.mutate()}>
              Save hours
            </Button>
          </div>
        </>
      )}
    </Card>
  );
}

function UsersTab() {
  const qc = useQueryClient();
  const toast = useToast();
  const users = useQuery({
    queryKey: ['users'],
    queryFn: async () => unwrap(await api.GET('/api/users')),
  });
  const [f, setF] = useState({
    email: '',
    fullName: '',
    password: '',
    role: 'RECEPTIONIST' as 'ADMIN' | 'RECEPTIONIST',
  });
  const create = useMutation({
    mutationFn: async () => unwrap(await api.POST('/api/users', { body: f })),
    onSuccess: () => {
      toast.push('success', 'User created');
      setF({ email: '', fullName: '', password: '', role: 'RECEPTIONIST' });
      void qc.invalidateQueries({ queryKey: ['users'] });
    },
  });
  function submit(e: FormEvent) {
    e.preventDefault();
    create.mutate();
  }
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card title="Users">
        {users.isLoading ? (
          <Spinner />
        ) : !users.data?.length ? (
          <Empty>No users.</Empty>
        ) : (
          <DataTable
            rows={users.data}
            rowKey={(u) => u.id!}
            columns={[
              { header: 'Name', cell: (u) => <span className="font-medium">{u.fullName}</span> },
              { header: 'Email', cell: (u) => u.email },
              {
                header: 'Role',
                cell: (u) => (
                  <Badge tone={u.role === 'ADMIN' ? 'brand' : 'neutral'}>{u.role}</Badge>
                ),
              },
            ]}
          />
        )}
      </Card>
      <Card title="Add user">
        <form onSubmit={submit}>
          <Field label="Full name">
            <Input
              required
              value={f.fullName}
              onChange={(e) => setF({ ...f, fullName: e.target.value })}
            />
          </Field>
          <Field label="Email">
            <Input
              type="email"
              required
              value={f.email}
              onChange={(e) => setF({ ...f, email: e.target.value })}
            />
          </Field>
          <Field label="Password (min 8 characters)">
            <Input
              type="password"
              minLength={8}
              required
              value={f.password}
              onChange={(e) => setF({ ...f, password: e.target.value })}
            />
          </Field>
          <Field label="Role">
            <Select
              value={f.role}
              onChange={(e) => setF({ ...f, role: e.target.value as 'ADMIN' | 'RECEPTIONIST' })}
            >
              <option value="RECEPTIONIST">Receptionist</option>
              <option value="ADMIN">Admin</option>
            </Select>
          </Field>
          <Button type="submit" disabled={create.isPending}>
            Create user
          </Button>
        </form>
      </Card>
    </div>
  );
}
