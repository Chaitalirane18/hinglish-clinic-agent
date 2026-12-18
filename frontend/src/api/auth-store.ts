/** The JWT lives only in memory (never localStorage): a page reload means logging in again. */
let token: string | null = null;
let onUnauthorized: (() => void) | null = null;

export const authStore = {
  get: () => token,
  set: (t: string | null) => {
    token = t;
  },
  onUnauthorized: (fn: (() => void) | null) => {
    onUnauthorized = fn;
  },
  fireUnauthorized: () => onUnauthorized?.(),
};
