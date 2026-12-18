/** Organizer + director API client. */

export type MatchPublic = {
  id: string;
  status: string;
  tournament_id?: string;
  score: { team_a: number; team_b: number };
  round: number;
  map: string | null;
  phase: string | null;
  judge_banner: string | null;
  actual_paused: boolean;
  desired_paused?: boolean;
  /** Desired Twitch delay (tournament settings); not verified OBS actual (F7). */
  configured_broadcast_delay_seconds?: number | null;
  series?: SeriesPublic | null;
  extra_names?: string[];
};

export type SeriesPublic = {
  version: number;
  phase: string;
  duel: number;
  maps: { name: string; state: string; workshop_id?: string | null }[];
  players: {
    a: { name: string; player_id?: string | null; steam_id?: string | null } | null;
    b: { name: string; player_id?: string | null; steam_id?: string | null } | null;
  };
  rounds: { n: number; winner: string; side?: 'ct' | 't' | null }[];
  bans: { duel: number; end: number; by: string; maps: string[] }[];
  side: string | null;
  side_team: string | null;
  ot: string;
  notice: { text: string; ttl_ms: number } | null;
  pending?: { seq: number } | null;
  counting?: boolean;
};

export type ProductionPublic = {
  match_id: string;
  desired: { scene: string; stream: string };
  actual: { scene: string | null; stream: string };
  agent_status: string;
  obs_status: string;
  broadcast_status: string;
};

export type HealthStatus = 'HEALTHY' | 'DEGRADED' | 'OFFLINE' | 'UNKNOWN';

export type HealthComponent = {
  status: HealthStatus;
  raw?: string;
  detail?: string;
  revision?: number | null;
  age_seconds?: number | null;
  scene?: string | null;
  mode?: string;
  id?: string | null;
  last_heartbeat?: string | null;
};

export type MatchHealth = {
  match_id: string;
  overall: HealthStatus;
  components: {
    platform: HealthComponent;
    agent: HealthComponent;
    obs: HealthComponent;
    overlay: HealthComponent;
    game_server: HealthComponent;
    broadcast: HealthComponent;
    whip?: HealthComponent;
  };
  production: {
    desired_scene: string;
    actual_scene: string | null;
    agent_status: string;
    obs_status: string;
    broadcast_status: string;
  };
};

export type OverlaySnapshot = {
  version: number;
  data: {
    scene: string;
    team_a: { name: string; score: number };
    team_b: { name: string; score: number };
    phase?: string | null;
    player_cards?: {
      mode?: 'hidden' | 'auto' | 'always';
      team_a?: unknown[];
      team_b?: unknown[];
    };
    auto_mvp?: boolean;
    overlay_delay_seconds?: number;
    fx?: {
      kind?: string;
      mvp_name?: string | null;
    };
  };
};

export type AuditEntry = {
  id: string;
  match_id: string;
  tournament_id: string | null;
  correlation_id: string | null;
  request_id: string | null;
  actor_type: string;
  actor_id: string | null;
  action: string;
  payload: Record<string, unknown>;
  result: string;
  created_at: string | null;
};

export type TournamentPublic = {
  id: string;
  name: string;
  format: string;
  status: string;
  settings: Record<string, unknown>;
};

export type PlayerPublic = {
  id: string;
  team_id: string;
  nickname: string;
  steam_id: string | null;
  is_coach: boolean;
  has_avatar?: boolean;
  has_own_avatar?: boolean;
  has_steam_avatar?: boolean;
  avatar_source?: 'upload' | 'steam' | 'none';
  avatar_content_type?: string | null;
  avatar_version?: string | null;
  avatar_url?: string | null;
};

export type TeamPublic = {
  id: string;
  tournament_id: string;
  name: string;
  tag: string;
  players: PlayerPublic[];
};

export type BracketNodePublic = {
  id: string;
  tournament_id: string;
  round: number;
  position: number;
  team_a_id: string | null;
  team_b_id: string | null;
  source_a_node_id: string | null;
  source_b_node_id: string | null;
  match_id: string | null;
};

export type BrandingPublic = {
  tournament_id: string;
  colors: Record<string, unknown>;
  has_logo: boolean;
  has_bg: boolean;
  logo_content_type: string | null;
  bg_content_type: string | null;
  logo_version?: string | null;
  bg_version?: string | null;
};

const SCENES = ['waiting', 'intro', 'teams', 'ingame', 'break', 'winner'] as const;
export type SceneId = (typeof SCENES)[number];
export { SCENES };

const TOKEN_KEY = 'stk_organizer_token';

/** Drop a saved login whose expiry has passed. A dead organizer login must not hide the director link. */
function readFreshToken(key: string): string | null {
  try {
    const token = localStorage.getItem(key);
    if (!token) return null;
    if (!bearerStillFresh(token)) {
      localStorage.removeItem(key);
      return null;
    }
    return token;
  } catch {
    return null;
  }
}

function bearerStillFresh(token: string): boolean {
  const body = token.split('.')[1];
  if (!body) return false;
  try {
    const padded = body.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - (body.length % 4)) % 4);
    const payload = JSON.parse(atob(padded)) as { exp?: number };
    if (typeof payload.exp !== 'number') return true;
    return payload.exp * 1000 > Date.now() + 5_000;
  } catch {
    return false;
  }
}

export function getOrganizerToken(): string | null {
  return readFreshToken(TOKEN_KEY);
}

export function setOrganizerToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

const DIRECTOR_TOKEN_KEY = 'stk_director_token';

function directorTokenKey(matchId: string): string {
  return `${DIRECTOR_TOKEN_KEY}:${matchId}`;
}

export function getDirectorToken(matchId: string): string | null {
  return readFreshToken(directorTokenKey(matchId));
}

export function setDirectorToken(matchId: string, token: string | null): void {
  try {
    localStorage.removeItem(DIRECTOR_TOKEN_KEY);
    const key = directorTokenKey(matchId);
    if (token) localStorage.setItem(key, token);
    else localStorage.removeItem(key);
  } catch {
    /* ignore */
  }
}

/** Director link for this match, then an organizer login in the same browser. */
export function controlToken(matchId: string): string | null {
  return getDirectorToken(matchId) || getOrganizerToken();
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

export type RedeemResult = {
  access_token: string;
  match_id: string;
  role: string;
  caps: string[];
  expires_at: string;
};

export function redeemInvite(token: string) {
  return api<RedeemResult>('/api/v1/invites/redeem', {
    method: 'POST',
    body: JSON.stringify({ token }),
    token: null,
  });
}

export function resolveMatchId(pathname: string, search: string): string | null {
  const q = new URLSearchParams(search).get('matchId');
  if (q?.trim()) return q.trim();
  const m = pathname.match(/\/director\/([^/?#]+)/i);
  return m?.[1] ? decodeURIComponent(m[1]) : null;
}

export function isAdminPath(pathname: string): boolean {
  return /^\/admin(?:\/|$)/i.test(pathname);
}

export function isAdminEnvPath(pathname: string): boolean {
  return /^\/admin\/env\/?$/i.test(pathname);
}

export function isAdminDiagnosticsPath(pathname: string): boolean {
  return /^\/admin\/status\/?$/i.test(pathname);
}

export function resolveAdminTournamentId(pathname: string): string | null {
  const m = pathname.match(/\/admin\/tournaments\/([^/?#]+)/i);
  return m?.[1] ? decodeURIComponent(m[1]) : null;
}

export function isAdminBracketPath(pathname: string): boolean {
  return /\/admin\/tournaments\/[^/?#]+\/bracket\/?$/i.test(pathname);
}

export function isAdminBrandingPath(pathname: string): boolean {
  return /\/admin\/tournaments\/[^/?#]+\/branding\/?$/i.test(pathname);
}

async function api<T>(
  path: string,
  init?: RequestInit & { token?: string | null },
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init?.headers as Record<string, string> | undefined),
  };
  const token = init?.token ?? getOrganizerToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  const { token: _t, ...rest } = init || {};
  const res = await fetch(path, { ...rest, headers });
  if (!res.ok) {
    let text = await res.text();
    try {
      const j = JSON.parse(text) as { detail?: unknown };
      if (typeof j.detail === 'string') text = j.detail;
    } catch {
      /* keep body */
    }
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export function loginOrganizer(username: string, password: string) {
  return api<{
    access_token: string;
    token_type: string;
    role: string;
    expires_at: string;
  }>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
    token: null,
  });
}

export function listTournaments() {
  return api<{ items: TournamentPublic[] }>('/api/v1/tournaments');
}

export function createTournament(body: {
  name: string;
  format?: string;
  settings?: Record<string, unknown>;
}) {
  return api<TournamentPublic>('/api/v1/tournaments', {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export function publishTournament(tournamentId: string) {
  return api<TournamentPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/publish`,
    { method: 'POST' },
  );
}

export function getTournament(tournamentId: string) {
  return api<TournamentPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}`,
  );
}

export function listTeams(tournamentId: string) {
  return api<{ items: TeamPublic[] }>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams`,
  );
}

export function createTeam(
  tournamentId: string,
  body: { name: string; tag?: string },
) {
  return api<TeamPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams`,
    { method: 'POST', body: JSON.stringify(body) },
  );
}

export function patchTeam(
  tournamentId: string,
  teamId: string,
  body: { name?: string; tag?: string },
) {
  return api<TeamPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams/${encodeURIComponent(teamId)}`,
    { method: 'PATCH', body: JSON.stringify(body) },
  );
}

export function deleteTeam(tournamentId: string, teamId: string) {
  return api<{ ok: boolean }>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams/${encodeURIComponent(teamId)}`,
    { method: 'DELETE' },
  );
}

export function createPlayer(
  tournamentId: string,
  teamId: string,
  body: { nickname: string; steam_id?: string | null; is_coach?: boolean },
) {
  return api<PlayerPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams/${encodeURIComponent(teamId)}/players`,
    { method: 'POST', body: JSON.stringify(body) },
  );
}

export function patchPlayer(
  tournamentId: string,
  teamId: string,
  playerId: string,
  body: { nickname?: string; steam_id?: string | null; is_coach?: boolean },
) {
  return api<PlayerPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams/${encodeURIComponent(teamId)}/players/${encodeURIComponent(playerId)}`,
    { method: 'PATCH', body: JSON.stringify(body) },
  );
}

export async function uploadPlayerAvatar(playerId: string, file: File): Promise<PlayerPublic> {
  const token = getOrganizerToken();
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  const form = new FormData();
  form.append('avatar', file);
  const res = await fetch(`/api/v1/players/${encodeURIComponent(playerId)}/avatar`, {
    method: 'POST',
    body: form,
    headers,
  });
  if (!res.ok) {
    throw new Error(`${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<PlayerPublic>;
}

export function deletePlayerAvatar(playerId: string) {
  return api<PlayerPublic>(`/api/v1/players/${encodeURIComponent(playerId)}/avatar`, {
    method: 'DELETE',
  });
}

export function pullPlayerSteamAvatar(playerId: string) {
  return api<PlayerPublic>(`/api/v1/players/${encodeURIComponent(playerId)}/avatar/steam`, {
    method: 'POST',
  });
}

export function deletePlayer(
  tournamentId: string,
  teamId: string,
  playerId: string,
) {
  return api<{ ok: boolean }>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/teams/${encodeURIComponent(teamId)}/players/${encodeURIComponent(playerId)}`,
    { method: 'DELETE' },
  );
}

export function getBracket(tournamentId: string) {
  return api<{ items: BracketNodePublic[] }>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/bracket`,
  );
}

export function generateBracket(
  tournamentId: string,
  body: { size: number; replace?: boolean },
) {
  return api<{ items: BracketNodePublic[] }>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/bracket/generate?size=${body.size}`,
    {
      method: 'POST',
      body: JSON.stringify({ size: body.size, replace: body.replace ?? false }),
    },
  );
}

export function assignBracketNode(
  tournamentId: string,
  nodeId: string,
  body: {
    team_a_id?: string | null;
    team_b_id?: string | null;
    clear_team_a?: boolean;
    clear_team_b?: boolean;
  },
) {
  return api<BracketNodePublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/bracket/nodes/${encodeURIComponent(nodeId)}`,
    { method: 'PATCH', body: JSON.stringify(body) },
  );
}

export type StaffLinks = {
  match_id: string;
  director_url: string;
  director?: { invite_id: string; token: string; url: string; role: string };
  judge: { invite_id: string; token: string; url: string; role: string };
  commentator: { invite_id: string; token: string; url: string; role: string };
};

export function startMatch(matchId: string) {
  return api<{
    match: { id: string; status: string; phase: string | null; game_server_id?: string | null };
    mode: string;
    note: string;
    already_live: boolean;
  }>(`/api/v1/matches/${encodeURIComponent(matchId)}/start`, {
    method: 'POST',
  });
}

export function startMatchLive(matchId: string, opts?: { serverId?: string }) {
  return api<{
    match: { id: string; status: string; phase: string | null; game_server_id?: string | null };
    mode: string;
    note: string;
    already_live: boolean;
    bridge_config?: Record<string, unknown>;
    load_match?: { ack_status: string | null; error: string | null; note?: string } | null;
  }>(`/api/v1/matches/${encodeURIComponent(matchId)}/start-live`, {
    method: 'POST',
    body: JSON.stringify({ server_id: opts?.serverId ?? null }),
  });
}

export function createStaffLinks(matchId: string) {
  return api<StaffLinks>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/staff-links`,
    { method: 'POST' },
  );
}

export type JoinListItem = {
  player_id: string;
  nickname: string;
  team_id: string;
  team_name: string;
  steam_id: string | null;
  allowed: boolean;
  reason: string | null;
  extra?: boolean;
  role?: 'player' | 'coach' | 'staff' | 'guest';
};

export type DoorTeam = { id: string; name: string };

export type DoorState = {
  source: 'bracket' | 'chosen';
  team_ids: string[];
  missing: string[];
  duel?: number | null;
  narrow?: boolean;
  player_ids?: string[];
};

export type StaffRow = { steam_id: string; label: string };

export type JoinListServer = {
  kind: 'none' | 'ok' | 'sent' | 'error';
  text: string;
  count: number | null;
  error: string | null;
};

export type LivePerson = {
  name: string;
  steam_id: string;
  side: string;
  kicked: boolean;
};

export type JoinListBody = {
  match_id: string;
  items: JoinListItem[];
  steam_ids: string[];
  empty_live_warning?: boolean;
  server?: JoinListServer;
  door?: DoorState;
  teams?: DoorTeam[];
  staff?: StaffRow[];
  live?: LivePerson[];
  kicked?: string[];
  ack_status?: string | null;
  error?: string | null;
};

export function getMatchJoinList(matchId: string, token?: string | null) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/join-list`, {
    token,
  });
}

export function addMatchJoinExtra(
  matchId: string,
  steamId: string,
  label?: string,
) {
  return api<JoinListBody>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/join-list/extras`,
    {
      method: 'POST',
      body: JSON.stringify({ steam_id: steamId, label: label || undefined }),
    },
  );
}

export function addMatchStaff(matchId: string, steamId: string, label?: string) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/join-list/staff`, {
    method: 'POST',
    body: JSON.stringify({ steam_id: steamId, label: label || undefined }),
  });
}

export function removeMatchStaff(matchId: string, steamId: string) {
  return api<JoinListBody>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/join-list/staff/remove`,
    {
      method: 'POST',
      body: JSON.stringify({ steam_id: steamId }),
    },
  );
}

export function selectDuelNumber(matchId: string, duel: number, token?: string | null) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/join-list/duel`, {
    method: 'POST',
    token,
    body: JSON.stringify({ duel }),
  });
}

export function confirmDuelPair(
  matchId: string,
  playerAId: string,
  playerBId: string,
  token?: string | null,
) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/join-list/pair`, {
    method: 'POST',
    token,
    body: JSON.stringify({ player_a_id: playerAId, player_b_id: playerBId }),
  });
}

export function openTeamDoor(matchId: string, token?: string | null) {
  return api<JoinListBody>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/join-list/open-teams`,
    { method: 'POST', token },
  );
}

export function chooseDoorTeams(
  matchId: string,
  teamAId: string,
  teamBId: string,
  token?: string | null,
) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/join-list/teams`, {
    method: 'POST',
    token,
    body: JSON.stringify({ team_a_id: teamAId, team_b_id: teamBId }),
  });
}

export function applyMatchJoinList(matchId: string, token?: string | null) {
  return api<{
    match_id: string;
    steam_ids: string[];
    count: number;
    ack_status: string | null;
    error: string | null;
    server?: JoinListServer;
  }>(`/api/v1/matches/${encodeURIComponent(matchId)}/join-list/apply`, {
    method: 'POST',
    token,
  });
}

/** OBS WHIP: Server = whip_url, Bearer token = bearer (organizer auth). */
export type WhipPublishCredentials = {
  path: string;
  bearer: string;
  ttl: number;
  expires_at: string;
  whip_url: string;
};

export function fetchWhipPublish(matchId: string) {
  return api<WhipPublishCredentials>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/whip-publish`,
    { method: 'POST' },
  );
}

export function getMatchPublic(matchId: string) {
  return api<{
    id: string;
    status: string;
    phase: string | null;
    score: { team_a: number; team_b: number };
    round: number;
    actual_paused?: boolean;
    desired_paused?: boolean;
  }>(`/api/v1/matches/${encodeURIComponent(matchId)}`, { token: null });
}

export function syncMatchScoreboard(
  matchId: string,
  body: {
    from_server?: boolean;
    score_team_a?: number;
    score_team_b?: number;
    round?: number;
  } = { from_server: true },
) {
  return api<{
    match: {
      id: string;
      status: string;
      score: { team_a: number; team_b: number };
      round: number;
      phase?: string;
    };
    note: string;
    source?: string;
  }>(`/api/v1/matches/${encodeURIComponent(matchId)}/score-sync`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export function getBranding(tournamentId: string) {
  return api<BrandingPublic>(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/branding`,
  );
}

export async function uploadBranding(
  tournamentId: string,
  opts: {
    colors?: Record<string, string>;
    logo?: File | null;
    clearLogo?: boolean;
  },
): Promise<BrandingPublic> {
  const form = new FormData();
  if (opts.colors) form.append('colors', JSON.stringify(opts.colors));
  if (opts.logo) form.append('logo', opts.logo);
  if (opts.clearLogo) form.append('clear_logo', 'true');
  const token = getOrganizerToken();
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(
    `/api/v1/tournaments/${encodeURIComponent(tournamentId)}/branding`,
    { method: 'PUT', body: form, headers },
  );
  if (!res.ok) {
    throw new Error(`${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<BrandingPublic>;
}

export function postSeries(
  matchId: string,
  body: Record<string, unknown>,
  token?: string | null,
) {
  return api<{ match: MatchPublic; duplicate: boolean; load?: { queued: boolean } | null }>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/series`,
    {
      method: 'POST',
      body: JSON.stringify(body),
      ...(token !== undefined ? { token } : {}),
    },
  );
}

export function getMatch(matchId: string) {
  return api<MatchPublic>(`/api/v1/matches/${encodeURIComponent(matchId)}`, {
    token: null,
  });
}

export function getProduction(matchId: string) {
  return api<ProductionPublic>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/production`,
    { token: null },
  );
}

export function getMatchHealth(matchId: string) {
  return api<MatchHealth>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/health`,
    { token: null },
  );
}

export function getMatchAudit(matchId: string, limit = 50) {
  return api<{ items: AuditEntry[] }>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/audit?limit=${limit}`,
    { token: null },
  );
}

export function getOverlay(matchId: string) {
  return api<OverlaySnapshot>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/overlay`,
    { token: null },
  );
}

export type ServerHold = {
  confirmed: boolean;
  paused: boolean;
  scene: string | null;
  scene_live: boolean;
};

export function postServerRemove(matchId: string, steamId: string, token?: string | null) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/server/remove`, {
    method: 'POST',
    body: JSON.stringify({ steam_id: steamId }),
    ...(token !== undefined ? { token } : {}),
  });
}

export function postServerRestore(matchId: string, steamId: string, token?: string | null) {
  return api<JoinListBody>(`/api/v1/matches/${encodeURIComponent(matchId)}/server/restore`, {
    method: 'POST',
    body: JSON.stringify({ steam_id: steamId }),
    ...(token !== undefined ? { token } : {}),
  });
}

export function postServerCancel(matchId: string, token?: string | null) {
  return api<{
    confirmed: boolean;
    duplicate: boolean;
    winner: null;
    scene?: string | null;
    scene_live?: boolean;
    match: MatchPublic;
  }>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/server/cancel`,
    { method: 'POST', ...(token !== undefined ? { token } : {}) },
  );
}

export function postServer(
  matchId: string,
  action: 'pause' | 'resume' | 'break' | 'return',
  token?: string | null,
) {
  return api<ServerHold>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/server/${action}`,
    {
      method: 'POST',
      ...(token !== undefined ? { token } : {}),
    },
  );
}

export function patchScene(matchId: string, desired_scene: SceneId) {
  return api<ProductionPublic>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/production`,
    {
      method: 'PATCH',
      body: JSON.stringify({ desired_scene }),
      token: controlToken(matchId),
    },
  );
}

export function postOverride(
  matchId: string,
  body: Record<string, string | number | boolean | null>,
) {
  return api<OverlaySnapshot>(
    `/api/v1/matches/${encodeURIComponent(matchId)}/overlay/override`,
    {
      method: 'POST',
      body: JSON.stringify(body),
      token: controlToken(matchId),
    },
  );
}

export type EnvVarItem = {
  key: string;
  group: string;
  secret: boolean;
  set: boolean;
  restart: boolean;
  help: string;
  value: string | null;
};

export type EnvList = {
  path: string;
  exists: boolean;
  items: EnvVarItem[];
};

export function getAdminEnv(reveal = false) {
  const q = reveal ? '?reveal=true' : '';
  return api<EnvList>(`/api/v1/admin/env${q}`);
}

export function patchAdminEnv(values: Record<string, string>) {
  return api<{ ok: boolean; updated: string[]; restart_needed: boolean }>(
    '/api/v1/admin/env',
    { method: 'PATCH', body: JSON.stringify({ values }) },
  );
}

export function exportAdminEnv() {
  return api<{ filename: string; content: string }>('/api/v1/admin/env/export');
}

export function importAdminEnv(content: string, mode: 'merge' | 'replace') {
  return api<{ ok: boolean; updated: string[]; restart_needed: boolean; mode: string }>(
    '/api/v1/admin/env/import',
    { method: 'POST', body: JSON.stringify({ content, mode }) },
  );
}

export type DiagnosticCheck = {
  id: string;
  title: string;
  status: HealthStatus;
  where: string;
  why: string;
  fix?: string;
};

export type DiagnosticMatch = {
  match_id: string;
  status: string;
  map?: string | null;
  overall: HealthStatus;
  overlay_viewers: number;
  problems: { title: string; why: string; fix?: string }[];
};

export type PlatformDiagnostics = {
  checked_at: string;
  overall: HealthStatus;
  summary: string;
  checks: DiagnosticCheck[];
  matches: DiagnosticMatch[];
};

export function getAdminDiagnostics() {
  return api<PlatformDiagnostics>('/api/v1/admin/diagnostics');
}

