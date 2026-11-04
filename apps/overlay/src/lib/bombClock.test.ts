import { describe, expect, it } from 'vitest';
import {
  DEFUSE_WITHOUT_KIT_SEC,
  DEFUSE_WITH_KIT_SEC,
  defuseProgress,
  defuseSeconds,
  formatC4Clock,
  formatDefuseClock,
  secondsLeft,
  shouldResumePlantAfterDefuse,
} from './bombClock';

describe('defuseSeconds', () => {
  it('is 5 with kit and 10 without', () => {
    expect(defuseSeconds(true)).toBe(DEFUSE_WITH_KIT_SEC);
    expect(defuseSeconds(false)).toBe(DEFUSE_WITHOUT_KIT_SEC);
    expect(defuseSeconds(undefined)).toBe(10);
  });
});

describe('secondsLeft', () => {
  it('counts down and floors at zero', () => {
    expect(secondsLeft(1_000, 5, 1_000)).toBe(5);
    expect(secondsLeft(1_000, 5, 3_500)).toBe(2.5);
    expect(secondsLeft(1_000, 5, 9_000)).toBe(0);
  });
});

describe('format clocks', () => {
  it('C4 is whole seconds, defuse is tenths', () => {
    expect(formatC4Clock(23.2)).toBe('24');
    expect(formatC4Clock(0.1)).toBe('1');
    expect(formatC4Clock(0)).toBe('0');
    expect(formatDefuseClock(4.96)).toBe('5.0');
    expect(formatDefuseClock(0.04)).toBe('0.0');
  });
});

describe('defuseProgress', () => {
  it('fills from 0 to 1', () => {
    expect(defuseProgress(10, 10)).toBe(0);
    expect(defuseProgress(5, 10)).toBe(0.5);
    expect(defuseProgress(0, 5)).toBe(1);
  });
});

describe('shouldResumePlantAfterDefuse', () => {
  it('resumes C4 if defuse ended without a finish event', () => {
    expect(shouldResumePlantAfterDefuse(0.2, 0)).toBe(false);
    expect(shouldResumePlantAfterDefuse(0, 100)).toBe(false);
    expect(shouldResumePlantAfterDefuse(0, 400)).toBe(true);
  });
});
