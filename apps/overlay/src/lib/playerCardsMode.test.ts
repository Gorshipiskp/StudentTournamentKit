import { describe, expect, it } from 'vitest';
import { parsePlayerCardsMode, playerCardsStripVisible } from './playerCardsMode';

describe('parsePlayerCardsMode', () => {
  it('defaults unknown to auto', () => {
    expect(parsePlayerCardsMode('always')).toBe('always');
    expect(parsePlayerCardsMode('hidden')).toBe('hidden');
    expect(parsePlayerCardsMode('nope')).toBe('auto');
    expect(parsePlayerCardsMode(null)).toBe('auto');
  });
});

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
