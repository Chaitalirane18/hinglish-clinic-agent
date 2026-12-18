import createClient, { type Middleware } from 'openapi-fetch';
import type { components, paths } from './schema';
import { authStore } from './auth-store';

export type Schemas = components['schemas'];

/** RFC 7807 problem document returned by the backend. */
export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public title?: string,
  ) {
    super(message);
  }
}

const auth: Middleware = {
  onRequest({ request }) {
    const t = authStore.get();
    if (t) request.headers.set('Authorization', `Bearer ${t}`);
    return request;
  },
  onResponse({ response, request }) {
    // Expired / invalid token: send the user back to the login page (re-login = refresh).
    if (response.status === 401 && !request.url.endsWith('/api/auth/login'))
      authStore.fireUnauthorized();
    return response;
  },
};

export const api = createClient<paths>({ baseUrl: '' });
api.use(auth);

export function toApiError(status: number, body: unknown): ApiError {
  const p = (body ?? {}) as { detail?: string; title?: string };
  return new ApiError(status, p.detail ?? p.title ?? `Request failed (${status})`, p.title);
}

/** Unwrap an openapi-fetch result or throw an ApiError (picked up by the global error toast). */
export function unwrap<T>(r: { data?: T; error?: unknown; response: Response }): T {
  if (r.error !== undefined || !r.response.ok) throw toApiError(r.response.status, r.error);
  return r.data as T;
}
