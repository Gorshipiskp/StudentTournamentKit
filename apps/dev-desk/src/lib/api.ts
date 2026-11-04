/** Client for Dev Desk API (proxied via Vite). */

export type DeskProcess = {
  id: string;
  title: string;
  kind: string;
  needs_match: boolean;
  host: string;
  port: number | null;
  open_url: string | null;
  running: boolean;
  detail: string;
  managed: boolean;
  pid: number | null;
  note?: string;
  match_id?: string | null;
};

async function readError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string };
    if (typeof data.detail === 'string') return data.detail;
  } catch {
    // ignore
  }
  return `Ошибка ${res.status}`;
}

export async function fetchDeskHealth(): Promise<boolean> {
  try {
    const res = await fetch('/health');
    return res.ok;
  } catch {
    return false;
  }
}

export async function fetchProcesses(): Promise<DeskProcess[]> {
  const res = await fetch('/api/processes');
  if (!res.ok) throw new Error(await readError(res));
  const data = (await res.json()) as { items: DeskProcess[] };
  return data.items ?? [];
}

export async function startProcess(
  id: string,
  opts?: { matchId?: string },
): Promise<DeskProcess> {
  const res = await fetch(`/api/processes/${encodeURIComponent(id)}/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ match_id: opts?.matchId || null }),
  });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as DeskProcess;
}

export async function stopProcess(id: string): Promise<DeskProcess> {
  const res = await fetch(`/api/processes/${encodeURIComponent(id)}/stop`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as DeskProcess;
}

export type PlatformStatus = {
  base: string;
  up: boolean;
  http_status: number;
  detail: string | null;
};

export async function fetchPlatformStatus(): Promise<PlatformStatus> {
  const res = await fetch('/api/platform/status');
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as PlatformStatus;
}

export async function fetchPlatformMatch(matchId: string): Promise<Record<string, unknown>> {
  const res = await fetch(`/api/platform/matches/${encodeURIComponent(matchId)}`);
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as Record<string, unknown>;
}

export async function createPlatformMatch(body: {
  match_id?: string;
  map_name?: string;
} = {}): Promise<Record<string, unknown>> {
  const res = await fetch('/api/platform/matches', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as Record<string, unknown>;
}

export async function launchLiveCs2(matchId: string): Promise<{ ok: boolean; note?: string }> {
  const res = await fetch('/api/actions/live-cs2', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ match_id: matchId }),
  });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as { ok: boolean; note?: string };
}

export async function setDeskMatchContext(matchId: string | null): Promise<void> {
  await fetch('/api/context', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ match_id: matchId }),
  });
}

/** Shared with dashboard — один токен на localhost. */
const ORGANIZER_TOKEN_KEY = 'stk_organizer_token';

export function getOrganizerToken(): string | null {
  try {
    return localStorage.getItem(ORGANIZER_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setOrganizerToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(ORGANIZER_TOKEN_KEY, token);
    else localStorage.removeItem(ORGANIZER_TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

export type StaffLinks = {
  match_id: string;
  director_url: string;
  director?: { invite_id: string; token: string; url: string; role: string };
  judge: { invite_id: string; token: string; url: string; role: string };
  commentator: { invite_id: string; token: string; url: string; role: string };
};

export async function loginOrganizer(password: string, username = 'organizer'): Promise<string> {
  const res = await fetch('/api/platform/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) throw new Error(await readError(res));
  const data = (await res.json()) as { access_token?: string };
  if (!data.access_token) throw new Error('API не вернул токен');
  setOrganizerToken(data.access_token);
  return data.access_token;
}

export async function fetchStaffLinks(matchId: string, accessToken?: string | null): Promise<StaffLinks> {
  const token = accessToken ?? getOrganizerToken();
  if (!token) throw new Error('Введите пароль организатора');
  const res = await fetch(`/api/platform/matches/${encodeURIComponent(matchId)}/staff-links`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ access_token: token }),
  });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as StaffLinks;
}
