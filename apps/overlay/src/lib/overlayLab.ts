/** Client helpers to build overlay FX payloads (mirrors API live_fx kinds). */

import type { OverlayAction, OverlayData, OverlayFx, OverlayPlayerCards, OverlaySnapshot } from './snapshot';

export type LabFxKind =
  | 'round_win'
  | 'bomb_planted'
  | 'bomb_defusing'
  | 'bomb_defuse_abort'
  | 'bomb_defused'
  | 'bomb_exploded';

let seqCounter = 1000;

export function nextLabSeq(): number {
  seqCounter += 1;
  return seqCounter;
}

export function buildLabFx(
  kind: LabFxKind,
  opts: {
    side?: 'team_a' | 'team_b';
    site?: number;
    round?: number;
    timer_sec?: number;
    has_kit?: boolean;
    mvp_name?: string;
    mvp_reason?: string;
    mvp_avatar_url?: string | null;
  } = {},
): OverlayFx {
  const seq = nextLabSeq();
  const at = new Date().toISOString();
  const base = { at, seq, kind, label: '', ttl_ms: 4500 };

  switch (kind) {
    case 'round_win': {
      const side = opts.side ?? 'team_a';
      const fx: OverlayFx = {
        ...base,
        kind: 'round_win',
        side,
        round: opts.round ?? 3,
        ttl_ms: 7500,
        label: side === 'team_a' ? 'Победа CT' : 'Победа T',
      };
      if (opts.mvp_name) {
        fx.mvp_name = opts.mvp_name;
        fx.mvp_reason = opts.mvp_reason ?? 'Лучший в раунде';
        fx.mvp_avatar_url = opts.mvp_avatar_url ?? null;
      }
      return fx;
    }
    case 'bomb_planted':
      return {
        ...base,
        kind: 'bomb_planted',
        label: 'Бомба заложена',
        site: opts.site ?? 1,
        timer_sec: opts.timer_sec ?? 40,
        ttl_ms: 12_000,
      };
    case 'bomb_defusing':
      return {
        ...base,
        kind: 'bomb_defusing',
        label: 'Дефьюз',
        has_kit: opts.has_kit ?? true,
        timer_sec: opts.has_kit === false ? 10 : 5,
        plant_timer_sec: opts.timer_sec ?? 32,
        ttl_ms: (opts.has_kit === false ? 10 : 5) * 1000 + 1500,
      };
    case 'bomb_defuse_abort':
      return {
        ...base,
        kind: 'bomb_defuse_abort',
        label: 'Бомба заложена',
        timer_sec: opts.timer_sec ?? 28,
        ttl_ms: 45_000,
      };
    case 'bomb_defused':
      return {
        ...base,
        kind: 'bomb_defused',
        label: 'Бомба разминирована',
        ttl_ms: 5_000,
      };
    case 'bomb_exploded':
      return {
        ...base,
        kind: 'bomb_exploded',
        label: 'Взрыв',
        ttl_ms: 5_000,
      };
  }
}

export function emptyLabSnapshot(matchId = 'lab'): OverlaySnapshot {
  const data: OverlayData = {
    scene: 'ingame',
    team_a: { name: 'Team A', score: 4 },
    team_b: { name: 'Team B', score: 3 },
    map: 'de_mirage',
    round: 8,
    phase: 'live',
    match_status: 'live',
    paused: false,
    judge: { status: 'none', banner: null },
    watermark: { text: 'STP', visible: true },
    tournament_name: 'Overlay Lab',
    fx: null,
    action: null,
  };
  return {
    protocol: 1,
    type: 'overlay.snapshot',
    match_id: matchId,
    version: 1,
    data,
  };
}

const MOCK_A = [
  { nickname: 'Frost', weapon: 'm4a1', money: 4300, nades: ['he', 'flash', 'smoke'] },
  { nickname: 'Nova', weapon: 'awp', money: 2700, nades: ['flash', 'smoke'] },
  { nickname: 'Pulse', weapon: 'm4a1', money: 3550, nades: ['he', 'molotov'] },
  { nickname: 'Ivy', weapon: 'usp_silencer', money: 800, nades: ['flash'] },
  { nickname: 'Glen', weapon: 'm4a1', money: 1900, nades: ['smoke', 'he'] },
] as const;

const MOCK_B = [
  { nickname: 'Ash', weapon: 'glock', money: 4750, nades: ['he', 'smoke'] },
  { nickname: 'Rex', weapon: 'ak47', money: 2100, nades: ['molotov', 'flash'] },
  { nickname: 'Volt', weapon: 'awp', money: 5200, nades: ['smoke'] },
  { nickname: 'Jade', weapon: 'glock', money: 650, nades: ['flash'] },
  { nickname: 'Pike', weapon: 'ak47', money: 3400, nades: ['he', 'decoy'] },
] as const;

/** Lab mock: 5 CT + 5 T. Empty roster is a missing/empty `player_cards`, not this helper. */
export const MOCK_AK47_PRICE = 2700;

/** Lab: first T (Ash) buys AK-47. Cards must already be on screen so money/gun animate. */
export function applyMockAk47Buy(cards: OverlayPlayerCards): OverlayPlayerCards {
  const teamB = cards.team_b.map((c, i) =>
    i === 0
      ? {
          ...c,
          money: Math.max(0, c.money - MOCK_AK47_PRICE),
          weapon: 'ak47',
          nades: c.nades.includes('flash') ? c.nades : [...c.nades, 'flash'],
        }
      : c,
  );
  return { ...cards, mode: 'always', team_b: teamB };
}

export function buildLabAction(
  kind: 'kill' | 'ace',
  opts: {
    attacker?: string;
    victim?: string;
    weapon?: string;
    headshot?: boolean;
    attacker_steam_id?: string;
    victim_steam_id?: string;
    side?: 'team_a' | 'team_b';
  } = {},
): OverlayAction {
  const attacker = opts.attacker ?? 'Frost';
  const victim = opts.victim ?? 'Ash';
  const ace = kind === 'ace';
  return {
    kind: ace ? 'ace' : 'kill',
    at: new Date().toISOString(),
    seq: nextLabSeq(),
    ttl_ms: ace ? 4200 : 2400,
    label: ace ? 'Эйс' : `${attacker} — ${victim}`,
    headshot: Boolean(opts.headshot),
    weapon: opts.weapon ?? 'ak47',
    attacker_name: attacker,
    attacker_steam_id: opts.attacker_steam_id ?? '76561198000000001',
    attacker_side: opts.side ?? 'team_a',
    victim_name: victim,
    victim_steam_id: opts.victim_steam_id ?? '76561198000000010',
    victim_side: 'team_b',
    side: opts.side ?? 'team_a',
    kills_in_round: ace ? 5 : 1,
  };
}

/** Lab: Ash takes 66 damage. Cards must already be on screen. */
export function applyMockHit(cards: OverlayPlayerCards): OverlayPlayerCards {
  const teamB = cards.team_b.map((c, i) =>
    i === 0 ? { ...c, hp: Math.max(1, c.hp - 66), alive: true } : c,
  );
  return { ...cards, mode: 'always', team_b: teamB };
}

/** Lab: Frost kills Ash. */
export function applyMockKill(cards: OverlayPlayerCards): OverlayPlayerCards {
  const teamB = cards.team_b.map((c, i) =>
    i === 0 ? { ...c, hp: 0, alive: false, nades: [] } : c,
  );
  return { ...cards, mode: 'always', team_b: teamB };
}

export function mockPlayerCards(): OverlayPlayerCards {
  return {
    mode: 'always',
    team_a: MOCK_A.map((p, i) => ({
      steam_id: `7656119800000000${i + 1}`,
      nickname: p.nickname,
      avatar_url: null,
      side: 'team_a' as const,
      hp: 100,
      armor: i === 3 ? 0 : 100,
      helmet: i !== 3,
      money: p.money,
      weapon: p.weapon,
      nades: [...p.nades],
      alive: true,
    })),
    team_b: MOCK_B.map((p, i) => ({
      steam_id: `7656119800000001${i}`,
      nickname: p.nickname,
      avatar_url: null,
      side: 'team_b' as const,
      hp: i === 3 ? 0 : 100,
      armor: i === 3 ? 0 : 100,
      helmet: i !== 3,
      money: p.money,
      weapon: p.weapon,
      nades: [...p.nades],
      alive: i !== 3,
    })),
  };
}

let labAccessToken: string | null = null;

export function setLabAccessToken(token: string | null): void {
  labAccessToken = token && token.trim() ? token.trim() : null;
}

export function labAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (labAccessToken) headers.Authorization = `Bearer ${labAccessToken}`;
  return headers;
}

export async function postOverlayFx(
  matchId: string,
  body: Record<string, string | number | boolean | null>,
): Promise<OverlaySnapshot> {
  const res = await fetch(`/api/v1/matches/${encodeURIComponent(matchId)}/overlay/fx`, {
    method: 'POST',
    headers: labAuthHeaders(),
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return (await res.json()) as OverlaySnapshot;
}

export async function postOverlayOverride(
  matchId: string,
  body: Record<string, string | number | boolean | null>,
): Promise<OverlaySnapshot> {
  const res = await fetch(
    `/api/v1/matches/${encodeURIComponent(matchId)}/overlay/override`,
    {
      method: 'POST',
      headers: labAuthHeaders(),
      body: JSON.stringify(body),
    },
  );
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return (await res.json()) as OverlaySnapshot;
}

export async function patchOverlayScene(
  matchId: string,
  desired_scene: string,
): Promise<void> {
  const res = await fetch(
    `/api/v1/matches/${encodeURIComponent(matchId)}/production`,
    {
      method: 'PATCH',
      headers: labAuthHeaders(),
      body: JSON.stringify({ desired_scene }),
    },
  );
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
}

/** Drop invite/organizer secrets from overlay-lab query; keep ?match=. */
export function stripLabSecretSearch(search: string): string {
  const q = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search);
  q.delete('token');
  q.delete('invite');
  q.delete('access');
  const s = q.toString();
  return s ? `?${s}` : '';
}
