import { describe, expect, it } from 'vitest';
import {
  bannerLabel,
  isMockWatch,
  isWatchPath,
  MAX_WATCH_SUBSCRIBERS,
  humanWatchError,
  mediaStatusLabel,
  resolveMediaMode,
  resolveWatchInviteToken,
  stripWatchInviteLocation,
  sceneLabel,
} from './watchAuth';
import { isPublisherMissingStatus, WHEP_RECVONLY_KINDS, collectRemoteStream } from './whepClient';

describe('resolveWatchInviteToken', () => {
  it('reads #token=', () => {
    expect(resolveWatchInviteToken('/watch', '', '#token=abc')).toBe('abc');
  });

  it('reads ?token=', () => {
    expect(resolveWatchInviteToken('/watch', '?token=abc')).toBe('abc');
  });

  it('reads /watch/{token}', () => {
    expect(resolveWatchInviteToken('/watch/inv_raw_xyz', '')).toBe('inv_raw_xyz');
  });

  it('prefers query over path', () => {
    expect(resolveWatchInviteToken('/watch/pathTok', '?token=queryTok')).toBe('queryTok');
  });

  it('null without token', () => {
    expect(resolveWatchInviteToken('/watch', '')).toBeNull();
    expect(resolveWatchInviteToken('/overlay/m1', '')).toBeNull();
  });
});

describe('stripWatchInviteLocation', () => {
  it('drops query token and keeps media', () => {
    expect(stripWatchInviteLocation('/watch', '?token=abc&media=fake')).toEqual({
      pathname: '/watch',
      search: '?media=fake',
    });
  });

  it('drops /watch/{token} path segment', () => {
    expect(stripWatchInviteLocation('/watch/inv_raw', '')).toEqual({
      pathname: '/watch',
      search: '',
    });
  });
});

describe('watch helpers', () => {
  it('detects watch path and mock', () => {
    expect(isWatchPath('/watch')).toBe(true);
    expect(isWatchPath('/watch/x')).toBe(true);
    expect(isWatchPath('/overlay/m')).toBe(false);
    expect(isMockWatch('?mock=1')).toBe(true);
    expect(isMockWatch('')).toBe(false);
  });

  it('resolves media mode', () => {
    expect(resolveMediaMode('?mock=1')).toBe('mock');
    expect(resolveMediaMode('?media=fake')).toBe('fake');
    expect(resolveMediaMode('?media=whep')).toBe('whep');
    expect(resolveMediaMode('?media=mock')).toBe('mock');
    expect(resolveMediaMode('')).toBe('whep');
  });

  it('documents max 2 subscribers', () => {
    expect(MAX_WATCH_SUBSCRIBERS).toBe(2);
  });

  it('maps tech pause banner', () => {
    expect(bannerLabel('tech_pause')).toContain('пауза');
    expect(bannerLabel(null)).toBeNull();
  });

  it('humanizes watch errors and scene', () => {
    expect(humanWatchError('429 too many')).toMatch(/двое/);
    expect(humanWatchError('Failed to fetch')).toMatch(/связи/);
    expect(mediaStatusLabel('waiting_publisher')).toMatch(/картинку/i);
    expect(mediaStatusLabel('error')).toMatch(/картинки/i);
    expect(sceneLabel('ingame')).toBe('Игра');
  });
});

describe('whep publisher missing heuristic', () => {
  it('treats 404 as waiting publisher', () => {
    expect(isPublisherMissingStatus(404, '')).toBe(true);
    expect(isPublisherMissingStatus(400, '{"error":"no stream available"}')).toBe(true);
    expect(isPublisherMissingStatus(403, 'forbidden')).toBe(false);
  });
});

describe('whep audio (TZ016 F4)', () => {
  it('negotiates recvonly audio on live WHEP, not only video', () => {
    expect(WHEP_RECVONLY_KINDS).toEqual(['video', 'audio']);
  });

  it('keeps bundled stream so a later audio track does not drop video', () => {
    const bundled = { id: 's' } as unknown as MediaStream;
    const track = { id: 'a' } as unknown as MediaStreamTrack;
    expect(collectRemoteStream(null, track, [bundled])).toBe(bundled);
  });

  it('accumulates separate tracks when the browser omits streams[]', () => {
    const tracks: unknown[] = [];
    const current = {
      getTracks: () => tracks,
      addTrack: (t: unknown) => {
        tracks.push(t);
      },
    } as unknown as MediaStream;
    const audio = { id: 'audio' } as unknown as MediaStreamTrack;
    const video = { id: 'video' } as unknown as MediaStreamTrack;
    const s1 = collectRemoteStream(current, audio, []);
    const s2 = collectRemoteStream(s1, video, []);
    expect(s2).toBe(current);
    expect(tracks).toEqual([audio, video]);
  });
});
