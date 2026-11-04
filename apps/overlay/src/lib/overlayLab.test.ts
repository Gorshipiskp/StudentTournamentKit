import { describe, expect, it } from 'vitest';
import {
  applyMockAk47Buy,
  applyMockHit,
  applyMockKill,
  buildLabAction,
  MOCK_AK47_PRICE,
  mockPlayerCards,
  stripLabSecretSearch,
} from './overlayLab';
import { shortWeaponLabel } from './playerCardView';

describe('mockPlayerCards', () => {
  it('places five CT and five T with steam ids', () => {
    const cards = mockPlayerCards();
    expect(cards.team_a).toHaveLength(5);
    expect(cards.team_b).toHaveLength(5);
    expect(cards.mode).toBe('always');
    expect(cards.team_b[0].nickname).toBe('Ash');
    expect(cards.team_b[0].weapon).toBe('glock');
  });
});

describe('applyMockAk47Buy', () => {
  it('Ash spends 2700 and gets AK plus flash', () => {
    const before = mockPlayerCards();
    const ash = before.team_b[0];
    const after = applyMockAk47Buy(before);
    const bought = after.team_b[0];
    expect(bought.weapon).toBe('ak47');
    expect(shortWeaponLabel(bought.weapon)).toBe('AK');
    expect(bought.money).toBe(ash.money - MOCK_AK47_PRICE);
    expect(bought.nades).toContain('flash');
    expect(after.team_b[1].weapon).toBe(before.team_b[1].weapon);
  });
});

describe('applyMockHit / applyMockKill', () => {
  it('drops Ash HP then marks him dead', () => {
    const full = mockPlayerCards();
    const hit = applyMockHit(full);
    expect(hit.team_b[0].hp).toBe(full.team_b[0].hp - 66);
    expect(hit.team_b[0].alive).toBe(true);
    const dead = applyMockKill(hit);
    expect(dead.team_b[0].alive).toBe(false);
    expect(dead.team_b[0].hp).toBe(0);
  });
});

describe('labAuthHeaders', () => {
  it('adds Bearer when a lab token is set', async () => {
    const { labAuthHeaders, setLabAccessToken } = await import('./overlayLab');
    setLabAccessToken(null);
    expect(labAuthHeaders().Authorization).toBeUndefined();
    setLabAccessToken('stk1.abc');
    expect(labAuthHeaders().Authorization).toBe('Bearer stk1.abc');
    setLabAccessToken(null);
  });
});

describe('buildLabAction', () => {
  it('kill chip has attacker and victim, ace says Эйс', () => {
    const kill = buildLabAction('kill', { headshot: true });
    expect(kill.kind).toBe('kill');
    expect(kill.headshot).toBe(true);
    expect(kill.attacker_name).toBe('Frost');
    expect(kill.victim_name).toBe('Ash');
    const ace = buildLabAction('ace');
    expect(ace.kind).toBe('ace');
    expect(ace.label).toBe('Эйс');
  });
});

describe('stripLabSecretSearch', () => {
  it('drops token and access, keeps match', () => {
    expect(stripLabSecretSearch('?match=m1&token=abc&access=org')).toBe('?match=m1');
    expect(stripLabSecretSearch('?token=x')).toBe('');
  });
});
