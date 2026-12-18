/** Judge panel → Platform API (invite redeem + review actions). */

export type MatchPublic = {
  id: string;
  status: string;
  review_status: string;
  review_resolution: string | null;
  version: number;
  score: { team_a: number; team_b: number };
  round: number;
  map: string | null;
  phase: string | null;
  judge_banner: string | null;
  actual_paused: boolean;
  desired_paused: boolean;
  series?: {
    version: number;
    phase: string;
    duel: number;
    rounds: { n: number; winner: string }[];
  } | null;
};

export type RedeemResult = {
  access_token: string;
  token_type: string;
  invite_id: string;
  match_id: string;
  role: string;
  caps: string[];
  expires_at: string;
};

export type JudgeSession = {
  accessToken: string;
  matchId: string;
  role: string;
  caps: string[];
  expiresAt: string;
};

const JUDGE_SESSION_KEY = 'stk_judge_session';

export function saveJudgeSession(session: JudgeSession): void {
  try {
    sessionStorage.setItem(JUDGE_SESSION_KEY, JSON.stringify(session));
  } catch {
    /* private mode */
  }
}

export function loadJudgeSession(nowMs = Date.now()): JudgeSession | null {
  try {
    const raw = sessionStorage.getItem(JUDGE_SESSION_KEY);
    if (!raw) return null;
    const data = JSON.parse(raw) as Partial<JudgeSession>;
    if (!data.accessToken || !data.matchId || !data.expiresAt) return null;
    if (Date.parse(data.expiresAt) <= nowMs) {
      sessionStorage.removeItem(JUDGE_SESSION_KEY);
      return null;
    }
    return {
      accessToken: data.accessToken,
      matchId: data.matchId,
      role: data.role || 'judge',
      caps: Array.isArray(data.caps) ? data.caps : [],
      expiresAt: data.expiresAt,
    };
  } catch {
    return null;
  }
}

/** Invite from the address fragment, or from an older ?token= link. */
export function resolveInviteToken(search: string, hash = ''): string | null {
  const fromHash = tokenFromHash(hash);
  if (fromHash) return fromHash;
  const q = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search);
  const raw = (q.get('token') || q.get('invite') || '').trim();
  return raw || null;
}

function tokenFromHash(hash: string): string | null {
  const raw = hash.startsWith('#') ? hash.slice(1) : hash;
  if (!raw) return null;
  const q = new URLSearchParams(raw);
  const token = (q.get('token') || q.get('invite') || '').trim();
  return token || null;
}

/** Drop the invite from the fragment. Keep anything else that was there. */
export function stripInviteHash(hash: string): string {
  const raw = hash.startsWith('#') ? hash.slice(1) : hash;
  if (!raw) return '';
  const q = new URLSearchParams(raw);
  if (!q.has('token') && !q.has('invite')) return hash.startsWith('#') || !hash ? hash : `#${hash}`;
  q.delete('token');
  q.delete('invite');
  const s = q.toString();
  return s ? `#${s}` : '';
}

/** Drop ?token= / ?invite=; keep other query params. */
export function stripInviteSearch(search: string): string {
  const q = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search);
  q.delete('token');
  q.delete('invite');
  const s = q.toString();
  return s ? `?${s}` : '';
}

export function hideInviteInAddressBar(): void {
  if (typeof window === 'undefined') return;
  const nextSearch = stripInviteSearch(window.location.search);
  const nextHash = stripInviteHash(window.location.hash);
  const url = `${window.location.pathname}${nextSearch}${nextHash}`;
  const cur = `${window.location.pathname}${window.location.search}${window.location.hash}`;
  if (url === cur) return;
  window.history.replaceState(window.history.state, '', url);
}

async function api<T>(
  path: string,
  init?: RequestInit & { accessToken?: string },
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (init?.accessToken) {
    headers.Authorization = `Bearer ${init.accessToken}`;
  }
  const { accessToken: _a, ...rest } = init || {};
  const res = await fetch(path, { ...rest, headers });
  if (!res.ok) {
    let detail = await res.text();
    try {
      const j = JSON.parse(detail) as { detail?: string };
      if (j.detail) detail = j.detail;
    } catch {
      /* keep text */
    }
    throw new Error(detail || `${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function redeemInvite(token: string) {
  return api<RedeemResult>('/api/v1/invites/redeem', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
}

export function postSeries(
  matchId: string,
  accessToken: string,
  body: Record<string, unknown>,
) {
  return api<{ match: MatchPublic }>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/series`,
    { method: 'POST', body: JSON.stringify(body), accessToken },
  );
}

export function getMatch(matchId: string) {
  return api<MatchPublic>(`/api/v1/matches/${encodeURIComponent(matchId)}`);
}

export type ServerHold = {
  confirmed: boolean;
  paused: boolean;
  scene: string | null;
  scene_live: boolean;
};

export function holdServer(
  matchId: string,
  accessToken: string,
  action: 'pause' | 'resume',
) {
  return api<ServerHold>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/server/${action}`,
    { method: 'POST', accessToken },
  );
}

export function requestReview(matchId: string, accessToken: string) {
  return api<MatchPublic>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/judge/review-request`,
    { method: 'POST', accessToken },
  );
}

export function cancelReview(matchId: string, accessToken: string) {
  return api<MatchPublic>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/judge/review-cancel`,
    { method: 'POST', accessToken },
  );
}

export function resolveReview(
  matchId: string,
  accessToken: string,
  body: { action: 'continue' | 'forfeit'; version: number; losing_team?: string },
) {
  return api<{ match: MatchPublic }>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/judge/review-resolve`,
    {
      method: 'POST',
      accessToken,
      body: JSON.stringify(body),
    },
  );
}

export function reviewStatusLabel(status: string): string {
  switch (status) {
    case 'none':
      return 'Матч идёт — проверки нет';
    case 'requested':
      return 'Ждём паузу на закупке следующего раунда';
    case 'pause_pending':
      return 'Сервер ставит игру на паузу';
    case 'paused':
      return 'Техническая пауза — нужно решение';
    case 'resolved':
      return 'Проверка завершена';
    case 'cancelled':
      return 'Проверка отменена';
    default:
      return status;
  }
}

export function matchStatusLabel(status: string): string {
  switch (status) {
    case 'live':
      return 'Идёт';
    case 'pending':
    case 'created':
    case 'ready':
      return 'Ожидает старта';
    case 'completed':
      return 'Завершён';
    case 'forfeited':
      return 'Тех. поражение';
    case 'cancelled':
      return 'Отменён';
    default:
      return status;
  }
}

/** What the judge should do right now (short RU). */
export function reviewActionHint(status: string, matchStatus: string): string {
  if (matchStatus === 'cancelled') {
    return 'Матч отменён. Победителя нет, паузу снять нельзя.';
  }
  if (matchStatus === 'completed' || matchStatus === 'forfeited') {
    return 'Матч уже закончен — новые проверки не нужны.';
  }
  switch (status) {
    case 'none':
    case 'cancelled':
    case 'resolved':
      return 'Сейчас ничего делать не нужно. Если нужен разбор — нажмите «Запросить проверку».';
    case 'requested':
      return 'Пауза включится на закупке следующего раунда. Пока можно отменить.';
    case 'pause_pending':
      return 'Ничего не нажимайте — ждём, пока игра встанет на паузу.';
    case 'paused':
      return 'Выберите внизу: продолжить матч или выдать техническое поражение.';
    default:
      return '';
  }
}

export function humanApiError(raw: string): string {
  const t = raw.trim();
  if (/failed to fetch|networkerror|load failed|err_connection|econnrefused/i.test(t)) {
    return 'Нет связи с сервером. Проверьте ссылку и обновите страницу.';
  }
  if (/401|unauthorized|invalid.?token|expired/i.test(t)) {
    return 'Ссылка устарела или уже использована. Попросите у организатора новую.';
  }
  if (/403|forbidden/i.test(t)) {
    return 'Нет прав для этого действия. Нужна ссылка судьи, не комментатора.';
  }
  if (/409|conflict|version/i.test(t)) {
    return 'Состояние матча изменилось. Обновите экран и попробуйте снова.';
  }
  if (/404/i.test(t)) {
    return 'Матч не найден. Проверьте ссылку у организатора.';
  }
  if (/^5\d\d\b|internal server|service unavailable/i.test(t)) {
    return 'Сервер не ответил. Подождите минуту и обновите страницу.';
  }
  if (/[а-яё]/i.test(t)) {
    return t.length > 160 ? t.slice(0, 160) + '…' : t;
  }
  return 'Что-то пошло не так. Обновите страницу.';
}

export function pauseStateLabel(actual: boolean, desired: boolean): string {
  if (actual) return 'игра стоит';
  if (desired) return 'запрошена, на сервере ещё нет';
  return 'нет';
}
