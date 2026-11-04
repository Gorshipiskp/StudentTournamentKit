/** C4 / defuse clocks for overlay FX. Kit = 5s, no kit = 10s. */

export const DEFUSE_WITH_KIT_SEC = 5;
export const DEFUSE_WITHOUT_KIT_SEC = 10;

export function defuseSeconds(hasKit: boolean | undefined | null): number {
  return hasKit ? DEFUSE_WITH_KIT_SEC : DEFUSE_WITHOUT_KIT_SEC;
}

/** Seconds remaining; never negative. */
export function secondsLeft(startedAtMs: number, durationSec: number, nowMs: number): number {
  if (!Number.isFinite(startedAtMs) || !Number.isFinite(durationSec) || durationSec <= 0) {
    return 0;
  }
  return Math.max(0, durationSec - (nowMs - startedAtMs) / 1000);
}

export function formatC4Clock(sec: number): string {
  return String(Math.max(0, Math.ceil(sec)));
}

export function formatDefuseClock(sec: number): string {
  return Math.max(0, sec).toFixed(1);
}

export function defuseProgress(leftSec: number, durationSec: number): number {
  if (!Number.isFinite(durationSec) || durationSec <= 0) return 1;
  return Math.min(1, Math.max(0, 1 - leftSec / durationSec));
}

/** If the defuse clock ran out and CS never sent defused/abort, resume C4. */
export function shouldResumePlantAfterDefuse(
  defuseLeft: number,
  overshootMs: number,
  graceMs = 400,
): boolean {
  return defuseLeft <= 0 && overshootMs >= graceMs;
}
