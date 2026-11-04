import type { OverlaySnapshot } from './snapshot';

/** Max overlay shift (seconds). Same ceiling as the remote bus window. */
export const OVERLAY_DELAY_MAX_SECONDS = 8;

export function clampOverlayDelaySeconds(value: unknown): number {
  const n = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(n) || n <= 0) return 0;
  return Math.min(n, OVERLAY_DELAY_MAX_SECONDS);
}

/**
 * URL `?delay=` (seconds) or `?delay_ms=`.
 * Missing param → null (use snapshot). Present, including 0 → override.
 */
export function parseOverlayDelaySeconds(search: string): number | null {
  const q = new URLSearchParams(search.startsWith('?') ? search.slice(1) : search);
  if (q.has('delay_ms')) {
    return clampOverlayDelaySeconds(Number(q.get('delay_ms')) / 1000);
  }
  if (q.has('delay')) {
    return clampOverlayDelaySeconds(q.get('delay'));
  }
  return null;
}

/** URL wins when present so OBS can force 0 on a live preview tab. */
export function resolveOverlayDelaySeconds(
  urlDelay: number | null,
  snapshotDelay: unknown,
): number {
  if (urlDelay != null) return clampOverlayDelaySeconds(urlDelay);
  return clampOverlayDelaySeconds(snapshotDelay);
}

export type OverlayDelayQueue = {
  setDelayMs: (ms: number) => void;
  delayMs: () => number;
  push: (snap: OverlaySnapshot) => void;
  dispose: () => void;
};

export function createOverlayDelayQueue(
  apply: (snap: OverlaySnapshot) => void,
): OverlayDelayQueue {
  let delayMs = 0;
  let lastVersion = Number.NEGATIVE_INFINITY;
  const timers = new Set<ReturnType<typeof setTimeout>>();

  const dropPending = () => {
    for (const timer of timers) clearTimeout(timer);
    timers.clear();
  };

  const paint = (snap: OverlaySnapshot) => {
    if (snap.version < lastVersion) return;
    lastVersion = snap.version;
    apply(snap);
  };

  return {
    setDelayMs(ms: number) {
      const next = Math.max(0, ms);
      if (next <= 0 && delayMs > 0) dropPending();
      delayMs = next;
    },
    delayMs: () => delayMs,
    push(snap: OverlaySnapshot) {
      if (delayMs <= 0) {
        paint(snap);
        return;
      }
      const timer = setTimeout(() => {
        timers.delete(timer);
        paint(snap);
      }, delayMs);
      timers.add(timer);
    },
    dispose() {
      dropPending();
    },
  };
}
