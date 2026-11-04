import { describe, expect, it } from 'vitest';
import { nadeTone, shortWeaponLabel } from './playerCardView';

describe('shortWeaponLabel', () => {
  it('uses short spectator names', () => {
    expect(shortWeaponLabel('ak47')).toBe('AK');
    expect(shortWeaponLabel('m4a1')).toBe('M4');
    expect(shortWeaponLabel('m4a1_silencer')).toBe('M4S');
    expect(shortWeaponLabel('awp')).toBe('AWP');
    expect(shortWeaponLabel('glock')).toBe('Glock');
    expect(shortWeaponLabel('c4')).toBe('C4');
  });

  it('hides knives, gadgets, and unknown ids', () => {
    expect(shortWeaponLabel('knife_t')).toBe('');
    expect(shortWeaponLabel('knife')).toBe('');
    expect(shortWeaponLabel('taser')).toBe('');
    expect(shortWeaponLabel('weapon_ak47')).toBe('');
    expect(shortWeaponLabel('')).toBe('');
    expect(shortWeaponLabel('  ')).toBe('');
  });

  it('never paints underscore internals', () => {
    expect(shortWeaponLabel('ak47')).not.toMatch(/_/);
    expect(shortWeaponLabel('usp_silencer')).toBe('USP');
  });
});

describe('nadeTone', () => {
  it('maps incendiary to molotov color and keeps others', () => {
    expect(nadeTone('incgrenade')).toBe('molotov');
    expect(nadeTone('flash')).toBe('flash');
    expect(nadeTone('he')).toBe('he');
    expect(nadeTone('smoke')).toBe('smoke');
  });
});
