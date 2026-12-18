import { authStore } from './auth-store';
import { api, toApiError, unwrap, type Schemas } from './client';

export type TurnResponse = Schemas['TurnResponse'];
export type StartSessionResponse = Schemas['StartSessionResponse'];

export async function startSession(): Promise<StartSessionResponse> {
  return unwrap(await api.POST('/api/voice/sessions'));
}

export async function endSession(id: string): Promise<Schemas['VoiceSessionDto']> {
  return unwrap(await api.POST('/api/voice/sessions/{id}/end', { params: { path: { id } } }));
}

/** Multipart upload; done with fetch because the generated client cannot serialise a Blob part. */
export async function sendTurn(sessionId: string, input: Blob | string): Promise<TurnResponse> {
  const form = new FormData();
  if (typeof input === 'string')
    form.append('text', input); // transcript from the browser's speech recognition
  else form.append('audio', input, input.type.includes('mp4') ? 'turn.mp4' : 'turn.webm');
  const res = await fetch(`/api/voice/sessions/${sessionId}/turn`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${authStore.get() ?? ''}` },
    body: form,
  });
  if (res.status === 401) authStore.fireUnauthorized();
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw toApiError(res.status, body);
  return body as TurnResponse;
}
