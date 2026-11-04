import { describe, expect, it } from 'vitest';
import { resolveInviteToken, reviewStatusLabel, stripInviteSearch } from './api';

describe('resolveInviteToken', () => {
  it('reads #token= without sending it as a query', () => {
    expect(resolveInviteToken('', '#token=abc123')).toBe('abc123');
  });

  it('reads ?token=', () => {
    expect(resolveInviteToken('?token=abc123')).toBe('abc123');
  });

  it('reads ?invite=', () => {
    expect(resolveInviteToken('?invite=xyz')).toBe('xyz');
  });

  it('returns null without token', () => {
    expect(resolveInviteToken('')).toBeNull();
    expect(resolveInviteToken('?matchId=m1')).toBeNull();
  });
});

describe('stripInviteSearch', () => {
  it('drops token and invite, keeps other params', () => {
    expect(stripInviteSearch('?token=abc&media=fake')).toBe('?media=fake');
    expect(stripInviteSearch('?invite=xyz')).toBe('');
    expect(stripInviteSearch('?foo=1')).toBe('?foo=1');
  });
});

describe('reviewStatusLabel', () => {
  it('maps paused', () => {
    expect(reviewStatusLabel('paused')).toContain('пауза');
  });
});

describe('humanApiError', () => {
  it('maps expired invite', async () => {
    const { humanApiError } = await import('./api');
    expect(humanApiError('401 unauthorized')).toMatch(/Ссылка/);
    expect(humanApiError('Failed to fetch')).toMatch(/связи/);
    expect(humanApiError('500 Internal Server Error')).toMatch(/Сервер/);
  });
});

describe('reviewActionHint', () => {
  it('tells judge to wait during pause_pending', async () => {
    const { reviewActionHint } = await import('./api');
    expect(reviewActionHint('pause_pending', 'live')).toMatch(/Ничего не нажимайте/);
  });
});

describe('pauseStateLabel', () => {
  it('distinguishes requested vs actual pause', async () => {
    const { pauseStateLabel } = await import('./api');
    expect(pauseStateLabel(true, true)).toBe('игра стоит');
    expect(pauseStateLabel(false, true)).toMatch(/запрошена/);
    expect(pauseStateLabel(false, false)).toBe('нет');
  });
});
