/** Scene shutter clock. Close duration must match director-agent wait before OBS cut (TZ017 F5). */
export const SCENE_SHUTTER_CLOSE_MS = 280;

export type OverlaySceneName =
  | 'waiting'
  | 'intro'
  | 'teams'
  | 'ingame'
  | 'break'
  | 'winner';

export type SceneShutterPhase = 'idle' | 'closing' | 'opening';

export type SceneShutterState = {
  phase: SceneShutterPhase;
  /** Layout currently painted. Stays on the old scene until close finishes. */
  layoutScene: string;
  fromScene: string;
  toScene: string;
  closeEndsAt: number;
  openEndsAt: number;
};

const ROUTE_OPEN_MS: Record<string, number> = {
  'waiting->intro': 420,
  'intro->teams': 320,
  'teams->ingame': 320,
  'ingame->break': 220,
  'break->ingame': 220,
  'ingame->winner': 420,
};

/** Opening duration by route. Close is always SCENE_SHUTTER_CLOSE_MS. */
export function sceneShutterOpenMs(from: string, to: string): number {
  if (from === to) return 320;
  const named = ROUTE_OPEN_MS[`${from}->${to}`];
  if (named != null) return named;
  if (to === 'waiting') return 320;
  if (to === 'intro' || to === 'winner') return 420;
  if (from === 'ingame' || to === 'ingame') return 220;
  return 320;
}

export function idleShutter(scene: string): SceneShutterState {
  return {
    phase: 'idle',
    layoutScene: scene,
    fromScene: scene,
    toScene: scene,
    closeEndsAt: 0,
    openEndsAt: 0,
  };
}

function beginClose(layoutScene: string, to: string, now: number): SceneShutterState {
  const openMs = sceneShutterOpenMs(layoutScene, to);
  return {
    phase: 'closing',
    layoutScene,
    fromScene: layoutScene,
    toScene: to,
    closeEndsAt: now + SCENE_SHUTTER_CLOSE_MS,
    openEndsAt: now + SCENE_SHUTTER_CLOSE_MS + openMs,
  };
}

/**
 * F10: last desired scene wins — restart the gesture, never queue shutters.
 * Same scene as painted layout while idle (or already targeting it) is a no-op.
 */
export function applyDesiredScene(
  state: SceneShutterState,
  desired: string,
  now: number,
): SceneShutterState {
  if (!desired) return state;
  if (state.phase === 'idle' && desired === state.layoutScene) return state;
  if (state.phase !== 'idle' && desired === state.toScene) return state;
  if (desired === state.layoutScene) return idleShutter(desired);
  return beginClose(state.layoutScene, desired, now);
}

export function tickShutter(state: SceneShutterState, now: number): SceneShutterState {
  if (state.phase === 'idle') return state;
  if (state.phase === 'closing') {
    if (now < state.closeEndsAt) return state;
    if (now >= state.openEndsAt) return idleShutter(state.toScene);
    return { ...state, phase: 'opening', layoutScene: state.toScene };
  }
  if (state.phase === 'opening' && now >= state.openEndsAt) {
    return idleShutter(state.toScene);
  }
  return state;
}
