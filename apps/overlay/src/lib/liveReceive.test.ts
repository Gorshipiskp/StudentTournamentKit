import { describe, expect, it } from 'vitest';
import { pageMayReload, shouldSilentReload, versionUrlFor, watchMayReload } from '@stk/live-page';
import { credentialNeedsRefresh } from './whepClient';
import { shouldReconnectSignaling } from './signalingSubscriber';

describe('silent page reload', () => {
  it('reloads once when the build id changed and the person is idle', () => {
    expect(
      shouldSilentReload({ baked: 'a', remote: 'b', alreadyTried: null, allowed: true }),
    ).toBe(true);
    expect(
      shouldSilentReload({ baked: 'a', remote: 'b', alreadyTried: 'b', allowed: true }),
    ).toBe(false);
    expect(
      shouldSilentReload({ baked: 'a', remote: 'b', alreadyTried: null, allowed: false }),
    ).toBe(false);
  });

  it('does not reload the broadcast overlay page by itself', () => {
    expect(versionUrlFor('/overlay/m1')).toBeNull();
    expect(versionUrlFor('/watch/')).toBe('/watch/version.json');
    expect(versionUrlFor('/director/m1')).toBe('/director/version.json');
  });

  it('waits while a person is typing or a round is live', () => {
    expect(pageMayReload(true, false)).toBe(false);
    expect(watchMayReload('live', false, false)).toBe(false);
    expect(watchMayReload('freeze', false, false)).toBe(true);
  });
});

describe('picture retry', () => {
  it('asks for a new pass when the old one is about to expire', () => {
    expect(credentialNeedsRefresh(new Date(Date.now() + 10_000).toISOString(), Date.now())).toBe(true);
    expect(credentialNeedsRefresh(new Date(Date.now() + 120_000).toISOString(), Date.now())).toBe(false);
  });

  it('does not reopen a rejected commentator link', () => {
    expect(shouldReconnectSignaling(4401, false)).toBe(false);
    expect(shouldReconnectSignaling(1006, false)).toBe(true);
    expect(shouldReconnectSignaling(1006, true)).toBe(false);
  });
});
