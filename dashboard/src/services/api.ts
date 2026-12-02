export type Tokens = { access_token: string; refresh_token: string; roles: string[] };
const KEY = "medsafe_dash_tokens";  // sessionStorage: cleared when the tab closes
export const getTokens = (): Tokens | null => { try { return JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch { return null; } };
export const setTokens = (t: Tokens | null) => (t ? sessionStorage.setItem(KEY, JSON.stringify(t)) : sessionStorage.removeItem(KEY));
const base = (import.meta.env?.VITE_API_BASE as string | undefined) ?? "";

export class ApiError extends Error { constructor(public status: number, msg: string) { super(msg); } }

async function raw(method: string, path: string, body?: unknown, token?: string) {
  const r = await fetch(`${base}/api/v1${path}`, { method, headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: body ? JSON.stringify(body) : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(r.status, j?.error?.message ?? r.statusText);
  return j;
}

export async function api<T = any>(method: string, path: string, body?: unknown): Promise<T> {
  const t = getTokens();
  try { return await raw(method, path, body, t?.access_token); }
  catch (e) {
    if (e instanceof ApiError && e.status === 401 && t?.refresh_token) {
      try { const n = await raw("POST", "/auth/refresh", { refresh_token: t.refresh_token }); setTokens(n); return await raw(method, path, body, n.access_token); }
      catch { setTokens(null); window.dispatchEvent(new Event("medsafe-logout")); throw e; }
    }
    throw e;
  }
}
export const login = async (email: string, password: string) => { const t = await raw("POST", "/auth/login", { email, password }); setTokens(t); return t as Tokens; };
export const logout = async () => { try { await api("POST", "/auth/logout"); } finally { setTokens(null); } };
