const API_BASE = "/api/v1";

export function getTokens() {
  return {
    access: localStorage.getItem("ipl_access_token"),
    refresh: localStorage.getItem("ipl_refresh_token"),
  };
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem("ipl_access_token", access);
  localStorage.setItem("ipl_refresh_token", refresh);
}

export function clearTokens() {
  localStorage.removeItem("ipl_access_token");
  localStorage.removeItem("ipl_refresh_token");
}

async function tryRefresh(): Promise<string | null> {
  const { refresh } = getTokens();
  if (!refresh) return null;
  const res = await fetch(`${API_BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!res.ok) {
    clearTokens();
    return null;
  }
  const data = await res.json();
  setTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const { access } = getTokens();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (access) headers["Authorization"] = `Bearer ${access}`;

  let res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401 && access) {
    const nextAccess = await tryRefresh();
    if (nextAccess) {
      headers["Authorization"] = `Bearer ${nextAccess}`;
      res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    }
  }
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json();
}
