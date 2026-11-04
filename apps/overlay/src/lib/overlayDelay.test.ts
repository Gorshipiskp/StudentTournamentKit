import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  clampOverlayDelaySeconds,
  createOverlayDelayQueue,
  parseOverlayDelaySeconds,
  resolveOverlayDelaySeconds,
} from './overlayDelay';
import { emptyOverlaySnapshot } from './snapshot';

describe('overlay delay', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('clamps to 0…8 seconds', () => {
    expect(clampOverlayDelaySeconds(-1)).toBe(0);
    expect(clampOverlayDelaySeconds(0)).toBe(0);
    expect(clampOverlayDelaySeconds(2.5)).toBe(2.5);
    expect(clampOverlayDelaySeconds(99)).toBe(8);
    expect(clampOverlayDelaySeconds('nope')).toBe(0);
  });

  it('parses URL delay seconds and milliseconds', () => {
    expect(parseOverlayDelaySeconds('')).toBeNull();
    expect(parseOverlayDelaySeconds('?debug=1')).toBeNull();
    expect(parseOverlayDelaySeconds('?delay=2.5')).toBe(2.5);
    expect(parseOverlayDelaySeconds('?delay=0')).toBe(0);
    expect(parseOverlayDelaySeconds('?delay_ms=2500')).toBe(2.5);
    expect(parseOverlayDelaySeconds('?delay=4&delay_ms=1000')).toBe(1);
  });

  it('lets URL override snapshot, including zero', () => {
    expect(resolveOverlayDelaySeconds(null, 3)).toBe(3);
    expect(resolveOverlayDelaySeconds(0, 3)).toBe(0);
    expect(resolveOverlayDelaySeconds(2, 0)).toBe(2);
    expect(resolveOverlayDelaySeconds(null, undefined)).toBe(0);
  });

  it('holds snapshots until delay elapses', () => {
    vi.useFakeTimers();
    const painted: number[] = [];
    const queue = createOverlayDelayQueue((s) => painted.push(s.version));
    queue.setDelayMs(1000);
    const a = emptyOverlaySnapshot('m');
    a.version = 1;
    const b = emptyOverlaySnapshot('m');
    b.version = 2;
    queue.push(a);
    queue.push(b);
    expect(painted).toEqual([]);
    vi.advanceTimersByTime(999);
    expect(painted).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(painted).toEqual([1, 2]);
    queue.dispose();
  });

  it('applies immediately when delay is zero', () => {
    const painted: number[] = [];
    const queue = createOverlayDelayQueue((s) => painted.push(s.version));
    const snap = emptyOverlaySnapshot('m');
    snap.version = 4;
    queue.push(snap);
    expect(painted).toEqual([4]);
  });

  it('applies the same version twice so FX on that version still shows', () => {
    const painted: number[] = [];
    const queue = createOverlayDelayQueue((s) => painted.push(s.version));
    const a = emptyOverlaySnapshot('m');
    a.version = 5;
    const b = emptyOverlaySnapshot('m');
    b.version = 5;
    queue.push(a);
    queue.push(b);
    expect(painted).toEqual([5, 5]);
    queue.dispose();
  });

  it('skips an older delayed frame after a newer delayed frame', () => {
    vi.useFakeTimers();
    const painted: number[] = [];
    const queue = createOverlayDelayQueue((s) => painted.push(s.version));
    queue.setDelayMs(1000);
    const newer = emptyOverlaySnapshot('m');
    newer.version = 2;
    const older = emptyOverlaySnapshot('m');
    older.version = 1;
    queue.push(newer);
    queue.push(older);
    vi.advanceTimersByTime(1000);
    expect(painted).toEqual([2]);
    queue.dispose();
  });

  it('does not paint an older version after a newer one', () => {
    vi.useFakeTimers();
    const painted: number[] = [];
    const queue = createOverlayDelayQueue((s) => painted.push(s.version));
    queue.setDelayMs(1000);
    const a = emptyOverlaySnapshot('m');
    a.version = 1;
    const b = emptyOverlaySnapshot('m');
    b.version = 2;
    queue.push(a);
    queue.setDelayMs(0);
    queue.push(b);
    expect(painted).toEqual([2]);
    vi.advanceTimersByTime(1000);
    expect(painted).toEqual([2]);
    queue.dispose();
  });

  it('drops pending frames when delay goes to zero', () => {
    vi.useFakeTimers();
    const painted: number[] = [];
    const queue = createOverlayDelayQueue((s) => painted.push(s.version));
    queue.setDelayMs(500);
    const a = emptyOverlaySnapshot('m');
    a.version = 3;
    queue.push(a);
    queue.setDelayMs(0);
    vi.advanceTimersByTime(500);
    expect(painted).toEqual([]);
    queue.dispose();
  });
});
