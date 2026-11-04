import { parseOverlaySnapshot, type OverlaySnapshot } from './snapshot';

export type OverlayWsHandlers = {
  onSnapshot: (snap: OverlaySnapshot) => void;
  onStatus: (status: 'connecting' | 'open' | 'closed' | 'error') => void;
};

/**
 * Connect to Platform overlay WS.
 * Full snapshot on every message; reconnect with backoff (client state discarded).
 */
export function connectOverlayWs(
  url: string,
  handlers: OverlayWsHandlers,
): { close: () => void } {
  let socket: WebSocket | null = null;
  let closedByUser = false;
  let attempt = 0;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let gen = 0;

  const clearTimer = () => {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
  };

  const scheduleReconnect = () => {
    if (closedByUser) return;
    const delay = Math.min(8000, 500 * 2 ** attempt);
    attempt += 1;
    clearTimer();
    timer = setTimeout(open, delay);
  };

  const open = () => {
    if (closedByUser) return;
    const myGen = ++gen;
    handlers.onStatus('connecting');
    const prev = socket;
    socket = null;
    if (prev) {
      try {
        prev.close();
      } catch {
        /* ignore */
      }
    }
    let ws: WebSocket;
    try {
      ws = new WebSocket(url);
    } catch {
      if (myGen !== gen || closedByUser) return;
      handlers.onStatus('error');
      scheduleReconnect();
      return;
    }
    socket = ws;

    ws.addEventListener('open', () => {
      if (myGen !== gen || closedByUser) return;
      attempt = 0;
      handlers.onStatus('open');
    });

    ws.addEventListener('message', (ev) => {
      if (myGen !== gen || closedByUser) return;
      try {
        const raw = typeof ev.data === 'string' ? JSON.parse(ev.data) : ev.data;
        const snap = parseOverlaySnapshot(raw);
        handlers.onSnapshot(snap);
      } catch {
        // ignore malformed frames; wait for next full snapshot
      }
    });

    ws.addEventListener('close', () => {
      if (myGen !== gen || closedByUser) return;
      handlers.onStatus('closed');
      scheduleReconnect();
    });

    ws.addEventListener('error', () => {
      if (myGen !== gen || closedByUser) return;
      handlers.onStatus('error');
    });
  };

  open();

  return {
    close: () => {
      closedByUser = true;
      gen += 1;
      clearTimer();
      try {
        socket?.close();
      } catch {
        /* ignore */
      }
      socket = null;
    },
  };
}
