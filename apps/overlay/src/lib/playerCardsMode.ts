/** Director card strip: hidden > auto (buy/freeze) > always (TZ015 F4 F5). */

export type PlayerCardsMode = 'hidden' | 'auto' | 'always';

const AUTO_VISIBLE = new Set(['buy', 'freeze']);

export function parsePlayerCardsMode(raw: unknown): PlayerCardsMode {
  if (raw === 'hidden' || raw === 'auto' || raw === 'always') return raw;
  return 'auto';
}

export function playerCardsStripVisible(opts: {
  mode?: string | null;
  phase?: string | null;
  teamACount: number;
  teamBCount: number;
}): boolean {
  if (opts.teamACount + opts.teamBCount <= 0) return false;
  const mode = parsePlayerCardsMode(opts.mode);
  if (mode === 'hidden') return false;
  if (mode === 'always') return true;
  return AUTO_VISIBLE.has(opts.phase ?? '');
}
