/**
 * Access tokens live in memory only. The refresh token is an HttpOnly cookie,
 * so a page reload restores the session through POST /auth/refresh.
 */

let accessToken: string | null = null;
const expiredListeners = new Set<() => void>();

export const tokenStore = {
  get(): string | null {
    return accessToken;
  },
  set(token: string | null): void {
    accessToken = token;
  },
  clear(): void {
    accessToken = null;
  },
};

export function onSessionExpired(listener: () => void): () => void {
  expiredListeners.add(listener);
  return () => expiredListeners.delete(listener);
}

export function emitSessionExpired(): void {
  for (const listener of expiredListeners) listener();
}
