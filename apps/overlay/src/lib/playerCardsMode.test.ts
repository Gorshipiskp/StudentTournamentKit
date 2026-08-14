import { describe, expect, it } from 'vitest';
import { playerCardsStripVisible } from './playerCardsMode';

describe('playerCardsStripVisible', () => {
  const slots = { teamACount: 5, teamBCount: 5 };

  it('hides when no slots', () => {
    expect(
      playerCardsStripVisible({ mode: 'always', phase: 'live', teamACount: 0, teamBCount: 0 }),
    ).toBe(false);
  });

  it('hidden wins over live and buy', () => {
    expect(playerCardsStripVisible({ ...slots, mode: 'hidden', phase: 'buy' })).toBe(false);
    expect(playerCardsStripVisible({ ...slots, mode: 'hidden', phase: 'live' })).toBe(false);
  });

  it('always shows in live', () => {
    expect(playerCardsStripVisible({ ...slots, mode: 'always', phase: 'live' })).toBe(true);
  });

  it('auto shows in buy/freeze and hides in live', () => {
    expect(playerCardsStripVisible({ ...slots, mode: 'auto', phase: 'buy' })).toBe(true);
    expect(playerCardsStripVisible({ ...slots, mode: 'auto', phase: 'freeze' })).toBe(true);
    expect(playerCardsStripVisible({ ...slots, mode: 'auto', phase: 'live' })).toBe(false);
    expect(playerCardsStripVisible({ ...slots, mode: 'auto', phase: 'warmup' })).toBe(false);
  });
});
