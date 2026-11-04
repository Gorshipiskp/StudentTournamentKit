import { describe, expect, it } from 'vitest';
import {
  applyDesiredScene,
  idleShutter,
  SCENE_SHUTTER_CLOSE_MS,
  sceneShutterOpenMs,
  tickShutter,
} from './sceneTransition';

describe('SCENE_SHUTTER_CLOSE_MS', () => {
  it('is 280 ms like the director-agent cut wait', () => {
    expect(SCENE_SHUTTER_CLOSE_MS).toBe(280);
  });
});

describe('sceneShutterOpenMs', () => {
  it('matches TZ017 §3 routes', () => {
    expect(sceneShutterOpenMs('waiting', 'intro')).toBe(420);
    expect(sceneShutterOpenMs('intro', 'teams')).toBe(320);
    expect(sceneShutterOpenMs('teams', 'ingame')).toBe(320);
    expect(sceneShutterOpenMs('ingame', 'break')).toBe(220);
    expect(sceneShutterOpenMs('break', 'ingame')).toBe(220);
    expect(sceneShutterOpenMs('ingame', 'winner')).toBe(420);
    expect(sceneShutterOpenMs('winner', 'waiting')).toBe(320);
  });
});

describe('applyDesiredScene + tickShutter', () => {
  it('does not start a shutter when scene stays the same (F9 ingame)', () => {
    const idle = idleShutter('ingame');
    expect(applyDesiredScene(idle, 'ingame', 0)).toBe(idle);
  });

  it('keeps old layout until close finishes, then cuts', () => {
    const started = applyDesiredScene(idleShutter('waiting'), 'ingame', 1000);
    expect(started.phase).toBe('closing');
    expect(started.layoutScene).toBe('waiting');
    expect(started.toScene).toBe('ingame');
    expect(started.closeEndsAt).toBe(1000 + SCENE_SHUTTER_CLOSE_MS);

    const stillClosing = tickShutter(started, 1000 + SCENE_SHUTTER_CLOSE_MS - 1);
    expect(stillClosing.phase).toBe('closing');
    expect(stillClosing.layoutScene).toBe('waiting');

    const cut = tickShutter(started, 1000 + SCENE_SHUTTER_CLOSE_MS);
    expect(cut.phase).toBe('opening');
    expect(cut.layoutScene).toBe('ingame');
  });

  it('returns to idle after open', () => {
    const started = applyDesiredScene(idleShutter('waiting'), 'ingame', 0);
    const openMs = sceneShutterOpenMs('waiting', 'ingame');
    const opening = tickShutter(started, SCENE_SHUTTER_CLOSE_MS);
    const done = tickShutter(opening, SCENE_SHUTTER_CLOSE_MS + openMs);
    expect(done.phase).toBe('idle');
    expect(done.layoutScene).toBe('ingame');
  });

  it('restarts toward the last scene instead of queueing (F10)', () => {
    const toIntro = applyDesiredScene(idleShutter('waiting'), 'intro', 0);
    const toTeams = applyDesiredScene(toIntro, 'teams', 40);
    expect(toTeams.phase).toBe('closing');
    expect(toTeams.layoutScene).toBe('waiting');
    expect(toTeams.toScene).toBe('teams');
    expect(toTeams.closeEndsAt).toBe(40 + SCENE_SHUTTER_CLOSE_MS);
    expect(toTeams.fromScene).toBe('waiting');
  });

  it('cancels if the last click is the layout already on screen', () => {
    const toIntro = applyDesiredScene(idleShutter('waiting'), 'intro', 0);
    const back = applyDesiredScene(toIntro, 'waiting', 50);
    expect(back.phase).toBe('idle');
    expect(back.layoutScene).toBe('waiting');
  });

  it('during open, a new target closes over the new layout', () => {
    const started = applyDesiredScene(idleShutter('waiting'), 'intro', 0);
    const opening = tickShutter(started, SCENE_SHUTTER_CLOSE_MS);
    expect(opening.layoutScene).toBe('intro');
    const retarget = applyDesiredScene(opening, 'teams', SCENE_SHUTTER_CLOSE_MS + 10);
    expect(retarget.phase).toBe('closing');
    expect(retarget.layoutScene).toBe('intro');
    expect(retarget.toScene).toBe('teams');
  });
});
