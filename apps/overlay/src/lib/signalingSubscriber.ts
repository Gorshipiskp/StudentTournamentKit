/** WebRTC subscriber: Platform signaling → RTCPeerConnection (video-only). */

import type { TurnCredentials } from './watchAuth';

export type SubscriberStatus =
  | 'connecting'
  | 'waiting_offer'
  | 'negotiating'
  | 'live'
  | 'closed'
  | 'error';

export type SubscriberHandles = {
  close: () => void;
};

type Opts = {
  matchId: string;
  accessToken: string;
  turn?: TurnCredentials | null;
  onStatus: (s: SubscriberStatus) => void;
  onStream: (stream: MediaStream) => void;
  onError: (message: string) => void;
};

function buildSignalingUrl(matchId: string, accessToken: string, loc: Location = window.location): string {
  const proto = loc.protocol === 'https:' ? 'wss:' : 'ws:';
  const base = (import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_WS_BASE;
  const root = base ? base.replace(/\/$/, '') : `${proto}//${loc.host}`;
  const q = new URLSearchParams({
    role: 'subscriber',
    token: accessToken,
  });
  return `${root}/ws/signaling/${encodeURIComponent(matchId)}?${q.toString()}`;
}

export function shouldReconnectSignaling(code: number, userClosed: boolean): boolean {
  if (userClosed) return false;
  if (code === 4401 || code === 4429) return false;
  return true;
}

function signalingBackoff(attempt: number): number {
  return Math.min(8000, 500 * 2 ** Math.max(0, attempt));
}

export function connectWatchSubscriber(opts: Opts): SubscriberHandles {
  let closed = false;
  let peerId: string | null = null;
  let pc: RTCPeerConnection | null = null;
  let ws: WebSocket | null = null;
  let attempt = 0;
  let retryTimer: number | null = null;

  const iceServers: RTCIceServer[] = [{ urls: 'stun:stun.l.google.com:19302' }];
  if (opts.turn?.urls?.length) {
    iceServers.push({
      urls: opts.turn.urls,
      username: opts.turn.username,
      credential: opts.turn.credential,
    });
  }

  const send = (msg: Record<string, unknown>) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ protocol: 1, ...msg }));
    }
  };

  const ensurePc = () => {
    if (pc) return pc;
    pc = new RTCPeerConnection({ iceServers });
    pc.addTransceiver('video', { direction: 'recvonly' });
    // F4: Fake / protocol 1 — без аудио. Live WHEP — whepClient.
    pc.ontrack = (ev) => {
      if (closed) return;
      const stream = ev.streams[0] ?? new MediaStream([ev.track]);
      opts.onStream(stream);
      opts.onStatus('live');
    };
    pc.onicecandidate = (ev) => {
      if (closed || !ev.candidate || !peerId) return;
      const remote = (pc as RTCPeerConnection & { _remotePeerId?: string })._remotePeerId;
      if (!remote) return;
      send({
        type: 'signaling.ice',
        from: peerId,
        to: remote,
        candidate: ev.candidate.toJSON(),
      });
    };
    pc.onconnectionstatechange = () => {
      if (!pc || closed) return;
      if (pc.connectionState === 'failed') {
        opts.onError('Связь с эфиром оборвалась');
        opts.onStatus('error');
      }
    };
    return pc;
  };

  const openSocket = () => {
    if (closed) return;
    try {
      pc?.close();
    } catch {
      /* ignore */
    }
    pc = null;
    opts.onStatus('connecting');
    const url = buildSignalingUrl(opts.matchId, opts.accessToken);
    ws = new WebSocket(url);

  ws.onopen = () => {
    attempt = 0;
    if (!closed) opts.onStatus('waiting_offer');
  };

  ws.onerror = () => {
    if (!closed) {
      opts.onError('Связь с эфиром оборвалась');
      opts.onStatus('error');
    }
  };

  ws.onclose = (ev) => {
    if (closed) return;
    try {
      pc?.close();
    } catch {
      /* ignore */
    }
    pc = null;
    ws = null;
    if (!shouldReconnectSignaling(ev.code, false)) {
      if (ev.code === 4429) {
        opts.onError('Уже открыто максимум 2 вкладки комментатора на этот матч');
      } else if (ev.code === 4401) {
        opts.onError('Нет доступа. Попросите новую ссылку у организатора.');
      }
      opts.onStatus('closed');
      return;
    }
    const wait = signalingBackoff(attempt);
    attempt += 1;
    retryTimer = window.setTimeout(() => {
      retryTimer = null;
      if (!closed) openSocket();
    }, wait);
  };

  ws.onmessage = async (ev) => {
    if (closed) return;
    let msg: Record<string, unknown>;
    try {
      msg = JSON.parse(String(ev.data)) as Record<string, unknown>;
    } catch {
      return;
    }
    const type = String(msg.type || '');
    if (type === 'signaling.hello') {
      peerId = String(msg.peer_id || '');
      opts.onStatus('waiting_offer');
      return;
    }
    if (type === 'error') {
      opts.onError(String(msg.detail || 'Сбой эфира'));
      return;
    }
    if (type === 'signaling.offer') {
      const from = String(msg.from || '');
      const sdp = String(msg.sdp || '');
      if (!peerId || !sdp) return;
      opts.onStatus('negotiating');
      const conn = ensurePc();
      if (closed) return;
      (conn as RTCPeerConnection & { _remotePeerId?: string })._remotePeerId = from;
      try {
        await conn.setRemoteDescription({ type: 'offer', sdp });
        if (closed) return;
        const answer = await conn.createAnswer();
        if (closed) return;
        await conn.setLocalDescription(answer);
        if (closed) return;
        send({
          type: 'signaling.answer',
          from: peerId,
          to: from,
          sdp: answer.sdp,
        });
      } catch {
        if (closed) return;
      }
      return;
    }
    if (type === 'signaling.ice') {
      const cand = msg.candidate as RTCIceCandidateInit | undefined;
      if (!cand || !pc || closed) return;
      try {
        await pc.addIceCandidate(cand);
      } catch {
        /* ignore late candidates */
      }
    }
  };
  };
  openSocket();

  return {
    close: () => {
      closed = true;
      if (retryTimer != null) {
        window.clearTimeout(retryTimer);
        retryTimer = null;
      }
      opts.onStatus('closed');
      try {
        ws?.close();
      } catch {
        /* ignore */
      }
      ws = null;
      try {
        pc?.close();
      } catch {
        /* ignore */
      }
      pc = null;
    },
  };
}
