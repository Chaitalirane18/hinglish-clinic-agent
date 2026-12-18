import { Client } from '@stomp/stompjs';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';
import { authStore } from '../api/auth-store';

/** Subscribes to /topic/appointments and /topic/sessions/** and refreshes the affected queries. */
export function useLiveEvents(enabled: boolean) {
  const qc = useQueryClient();
  useEffect(() => {
    if (!enabled) return;
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const client = new Client({
      brokerURL: `${proto}://${window.location.host}/ws`,
      connectHeaders: { Authorization: `Bearer ${authStore.get() ?? ''}` },
      reconnectDelay: 5000,
      onConnect: () => {
        client.subscribe(
          '/topic/appointments',
          () => void qc.invalidateQueries({ queryKey: ['appointments'] }),
        );
        client.subscribe(
          '/topic/sessions/#',
          () => void qc.invalidateQueries({ queryKey: ['sessions'] }),
        );
      },
    });
    client.activate();
    return () => void client.deactivate();
  }, [enabled, qc]);
}
