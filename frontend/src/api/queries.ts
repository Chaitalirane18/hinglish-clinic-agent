import { useQuery } from '@tanstack/react-query';
import { api, unwrap } from './client';

export const useDoctors = () =>
  useQuery({ queryKey: ['doctors'], queryFn: async () => unwrap(await api.GET('/api/doctors')) });

export const usePatients = () =>
  useQuery({ queryKey: ['patients'], queryFn: async () => unwrap(await api.GET('/api/patients')) });

export const useSlots = (doctorId: string | undefined, date: string) =>
  useQuery({
    queryKey: ['slots', doctorId, date],
    enabled: !!doctorId && !!date,
    queryFn: async () =>
      unwrap(
        await api.GET('/api/availability', { params: { query: { doctorId: doctorId!, date } } }),
      ),
  });
