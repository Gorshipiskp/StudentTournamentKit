/** Spectator-facing card bits: no internal weapon ids, no nade jargon on screen. */

const WEAPON_SHORT: Record<string, string> = {
  ak47: 'AK',
  m4a1: 'M4',
  m4a1_silencer: 'M4S',
  aug: 'AUG',
  sg556: 'SG',
  famas: 'FAMAS',
  galilar: 'Galil',
  awp: 'AWP',
  ssg08: 'Scout',
  scar20: 'SCAR',
  g3sg1: 'G3',
  mp9: 'MP9',
  mac10: 'MAC',
  ump45: 'UMP',
  mp7: 'MP7',
  mp5sd: 'MP5',
  p90: 'P90',
  bizon: 'PP',
  nova: 'Nova',
  xm1014: 'XM',
  mag7: 'MAG',
  sawedoff: 'Sawed',
  m249: 'M249',
  negev: 'Negev',
  deagle: 'Deagle',
  revolver: 'R8',
  usp_silencer: 'USP',
  glock: 'Glock',
  p250: 'P250',
  elite: 'Dual',
  tec9: 'Tec',
  fiveseven: 'FN',
  cz75a: 'CZ',
  hkp2000: 'P2K',
  c4: 'C4',
};

const HIDDEN_WEAPONS = new Set(['', 'taser', 'healthshot']);

export function shortWeaponLabel(weapon: string): string {
  const w = weapon.trim().toLowerCase();
  if (!w || w.startsWith('knife') || HIDDEN_WEAPONS.has(w)) return '';
  return WEAPON_SHORT[w] ?? '';
}

export function nadeTone(nade: string): string {
  if (nade === 'incgrenade') return 'molotov';
  return nade;
}
