const ACCESS_KEY_STORAGE = 'career-path-access-key';
export const UNAUTHORIZED_EVENT = 'career-path:unauthorized';

export function getAccessKey(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(ACCESS_KEY_STORAGE);
}

export function setAccessKey(key: string): void {
  if (typeof window === 'undefined') return;
  localStorage.setItem(ACCESS_KEY_STORAGE, key);
}

export function clearAccessKey(): void {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(ACCESS_KEY_STORAGE);
}

export function authHeaders(): Record<string, string> {
  const key = getAccessKey();
  return key ? { 'X-API-Key': key } : {};
}

/** Appelé sur toute réponse 401 : efface la clé et prévient l'UI (ré-affiche l'écran de saisie). */
export function handleUnauthorized(): void {
  clearAccessKey();
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
}
