import { describe, expect, it } from 'vitest';
import {
  emptyOverlaySnapshot,
  parseOverlaySnapshot,
  resolveMatchId,
  SnapshotParseError,
} from './snapshot';

describe('parseOverlaySnapshot', () => {
  it('parses contract-shaped message', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 2,
      data: {
        scene: 'ingame',
        team_a: { name: 'Alpha', score: 7 },
        team_b: { name: 'Beta', score: 5 },
        map: 'de_mirage',
        round: 12,
        phase: 'live',
        match_status: 'live',
        paused: false,
        judge: { status: 'none', banner: null },
        watermark: { text: 'STP', visible: true },
      },
    });
    expect(snap.version).toBe(2);
    expect(snap.data.team_a.score).toBe(7);
    expect(snap.data.watermark.visible).toBe(true);
  });

  it('parses tournament_name and branding', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 3,
      data: {
        scene: 'intro',
        team_a: { name: 'Alpha', score: 0 },
        team_b: { name: 'Beta', score: 0 },
        tournament_name: 'Spring Cup',
        watermark: { text: 'STP', visible: true },
        branding: {
          logo_url: '/api/v1/tournaments/t1/branding/logo',
          bg_url: null,
          colors: { primary: '#112233' },
        },
      },
    });
    expect(snap.data.tournament_name).toBe('Spring Cup');
    expect(snap.data.branding?.colors.primary).toBe('#112233');
  });

  it('forces watermark.visible true', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'waiting',
        team_a: { name: 'A', score: 0 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: false },
      },
    });
    expect(snap.data.watermark.visible).toBe(true);
  });

  it('rejects non-snapshot type', () => {
    expect(() =>
      parseOverlaySnapshot({ protocol: 1, type: 'patch', version: 1, data: {} }),
    ).toThrow(SnapshotParseError);
  });

  it('parses optional player_cards and ignores missing field', () => {
    const without = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 1 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
      },
    });
    expect(without.data.player_cards).toBeUndefined();

    const withCards = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 5,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 1 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
        player_cards: {
          team_a: [
            {
              nickname: 'Frost',
              side: 'team_a',
              hp: 100,
              armor: 100,
              money: 4300,
              weapon: 'm4a1',
              nades: ['he', 'flash'],
              alive: true,
            },
          ],
          team_b: [{ name: 'Ash', side: 'team_b', hp: 80, money: 2100, weapon: 'ak47' }],
        },
      },
    });
    expect(withCards.data.player_cards?.team_a).toHaveLength(1);
    expect(withCards.data.player_cards?.team_a[0].nickname).toBe('Frost');
    expect(withCards.data.player_cards?.team_a[0].nades).toEqual(['he', 'flash']);
    expect(withCards.data.player_cards?.team_b[0].nickname).toBe('Ash');
    expect(withCards.data.player_cards?.team_b[0].alive).toBe(true);
    expect(withCards.data.player_cards?.mode).toBe('auto');
  });

  it('parses player_cards.mode hidden', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 0 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
        player_cards: { mode: 'hidden', team_a: [{ nickname: 'Frost' }], team_b: [] },
      },
    });
    expect(snap.data.player_cards?.mode).toBe('hidden');
  });

  it('skips nameless player_cards slots instead of inventing zeros', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 0 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
        player_cards: {
          team_a: [{ hp: 0, money: 0 }, { nickname: 'Nova', money: 800 }],
          team_b: [],
        },
      },
    });
    expect(snap.data.player_cards?.team_a).toHaveLength(1);
    expect(snap.data.player_cards?.team_a[0].nickname).toBe('Nova');
    expect(snap.data.player_cards?.team_b).toEqual([]);
  });

  it('parses optional fx block', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 4,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 1 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
        fx: {
          kind: 'bomb_planted',
          at: '2026-08-12T12:00:00.000Z',
          ttl_ms: 45000,
          seq: 9,
          label: 'Бомба заложена',
          timer_sec: 40,
        },
      },
    });
    expect(snap.data.fx?.kind).toBe('bomb_planted');
    expect(snap.data.fx?.timer_sec).toBe(40);
  });

  it('parses kill ticker without dropping bomb fx', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 6,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 1 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
        fx: {
          kind: 'bomb_planted',
          at: '2026-08-12T12:00:00.000Z',
          ttl_ms: 45000,
          seq: 9,
          label: 'Бомба заложена',
          timer_sec: 40,
        },
        action: {
          kind: 'kill',
          at: '2026-08-12T12:00:01.000Z',
          ttl_ms: 2400,
          seq: 10,
          label: 'Frost — Ash',
          headshot: true,
          weapon: 'ak47',
          attacker_name: 'Frost',
          victim_name: 'Ash',
        },
      },
    });
    expect(snap.data.fx?.kind).toBe('bomb_planted');
    expect(snap.data.action?.kind).toBe('kill');
    expect(snap.data.action?.headshot).toBe(true);
    expect(snap.data.action?.attacker_name).toBe('Frost');
  });

  it('parses mvp fields on round_win without dropping kind', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 5,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 1 },
        team_b: { name: 'B', score: 0 },
        watermark: { text: 'STP', visible: true },
        fx: {
          kind: 'round_win',
          at: '2026-08-14T12:00:00.000Z',
          ttl_ms: 7500,
          seq: 12,
          label: 'Победа CT',
          side: 'team_a',
          mvp_name: 'Frost',
          mvp_reason: 'Лучший в раунде',
        },
      },
    });
    expect(snap.data.fx?.kind).toBe('round_win');
    expect(snap.data.fx?.label).toBe('Победа CT');
    expect(snap.data.fx?.mvp_name).toBe('Frost');
    expect(snap.data.fx?.mvp_reason).toBe('Лучший в раунде');
  });

  it('emptyOverlaySnapshot has waiting scene', () => {
    const snap = emptyOverlaySnapshot('m_x');
    expect(snap.match_id).toBe('m_x');
    expect(snap.data.scene).toBe('waiting');
  });

  it('parses overlay_delay_seconds when present', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 0 },
        team_b: { name: 'B', score: 0 },
        overlay_delay_seconds: 2.5,
      },
    });
    expect(snap.data.overlay_delay_seconds).toBe(2.5);
  });

  it('keeps a duel block and ignores a broken one', () => {
    const snap = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 0 },
        team_b: { name: 'B', score: 0 },
        series: {
          version: 3,
          phase: 'duel',
          duel: 1,
          score: { a: 2, b: 1 },
          players: { a: { name: 'Ник' }, b: null },
          maps: [{ name: 'de_mirage', state: 'pool' }],
          rounds_played: 3,
          side: null,
          side_team: null,
          ot: 'none',
          notice: { text: 'раунд не засчитан', ttl_ms: 5000 },
          due: null,
          upcoming: { end: 3, count: 3, left: 0 },
        },
      },
    });
    expect(snap.data.series?.score).toEqual({ a: 2, b: 1 });
    expect(snap.data.series?.notice?.text).toBe('раунд не засчитан');
    const plain = parseOverlaySnapshot({
      protocol: 1,
      type: 'overlay.snapshot',
      match_id: 'm_1',
      version: 1,
      data: {
        scene: 'ingame',
        team_a: { name: 'A', score: 0 },
        team_b: { name: 'B', score: 0 },
        series: { phase: 1 },
      },
    });
    expect(plain.data.series).toBeUndefined();
  });
});

describe('resolveMatchId', () => {
  it('reads /overlay/{id}', () => {
    expect(resolveMatchId('/overlay/m_abc', '')).toBe('m_abc');
  });

  it('prefers query matchId', () => {
    expect(resolveMatchId('/overlay/other', '?matchId=m_q')).toBe('m_q');
  });
});
