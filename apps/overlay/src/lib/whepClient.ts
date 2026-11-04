/** WHEP subscriber for MediaMTX (protocol 2 live). */

export type WhepStatus =
  | 'connecting'
  | 'waiting_publisher'
  | 'negotiating'
  | 'live'
  | 'closed'
  | 'error';

export type WhepHandles = {
  close: () => void;
};

export type WhepPlayCredentials = {
  path: string;
  whep_url: string;
  bearer: string;
  ttl: number;
  expires_at: string;
};

type Opts = {
  credentials: WhepPlayCredentials;
  /** Retry when publisher not online yet (ms). */
  retryMs?: number;
  refreshCredentials?: () => Promise<WhepPlayCredentials | null>;
  onBeforeRetry?: () => void;
  onStatus: (s: WhepStatus) => void;
  onStream: (stream: MediaStream) => void;
  onError: (message: string) => void;
};

export function credentialNeedsRefresh(expiresAt: string, nowMs: number): boolean {
  const ends = Date.parse(expiresAt);
  if (!Number.isFinite(ends)) return true;
  return ends - nowMs < 60_000;
}

function waitIceGathering(
  pc: RTCPeerConnection,
  timeoutMs = 2000,
  onAbort?: (finish: () => void) => void,
): Promise<void> {
  if (pc.iceGatheringState === 'complete') return Promise.resolve();
  return new Promise((resolve) => {
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      window.clearTimeout(t);
      pc.removeEventListener('icegatheringstatechange', onChange);
      resolve();
    };
    const t = window.setTimeout(finish, timeoutMs);
    const onChange = () => {
      if (pc.iceGatheringState === 'complete') finish();
    };
    pc.addEventListener('icegatheringstatechange', onChange);
    onAbort?.(finish);
  });
}

/** True when MediaMTX has no publisher / path not ready yet. */
export function isPublisherMissingStatus(status: number, body: string): boolean {
  if (status === 404 || status === 204) return true;
  const lower = body.toLowerCase();
  return (
    status === 400 &&
    (lower.includes('no stream') ||
      lower.includes('not ready') ||
      lower.includes('no one is publishing') ||
      lower.includes('path not found') ||
      lower.includes('"error"'))
  );
}

export const WHEP_RECVONLY_KINDS: ReadonlyArray<'video' | 'audio'> = [
  'video',
  'audio',
];

/** Merge incoming WHEP tracks. Missing audio must not drop video. */
export function collectRemoteStream(
  current: MediaStream | null,
  track: MediaStreamTrack,
  streams: ReadonlyArray<MediaStream>,
): MediaStream {
  const bundled = streams[0];
  if (bundled) return bundled;
  const out = current ?? new MediaStream();
  if (!out.getTracks().includes(track)) out.addTrack(track);
  return out;
}

export function connectWhepPlayer(opts: Opts): WhepHandles {
  let closed = false;
  let pc: RTCPeerConnection | null = null;
  let resourceUrl: string | null = null;
  let retryTimer: number | null = null;
  let remoteStream: MediaStream | null = null;
  let iceAbort: (() => void) | null = null;
  let fetchAbort: AbortController | null = null;
  const retryMs = opts.retryMs ?? 3000;
  let credentials = opts.credentials;

  const cleanupPc = async () => {
    if (resourceUrl) {
      try {
        await fetch(resourceUrl, { method: 'DELETE' });
      } catch {
        /* ignore */
      }
      resourceUrl = null;
    }
    try {
      pc?.close();
    } catch {
      /* ignore */
    }
    pc = null;
    remoteStream = null;
  };

  const scheduleRetry = () => {
    if (closed || retryTimer != null) return;
    opts.onStatus('waiting_publisher');
    retryTimer = window.setTimeout(() => {
      retryTimer = null;
      void attempt();
    }, retryMs);
  };

  const attempt = async () => {
    if (closed) return;
    opts.onBeforeRetry?.();
    opts.onStatus('connecting');
    if (opts.refreshCredentials && credentialNeedsRefresh(credentials.expires_at, Date.now())) {
      try {
        const next = await opts.refreshCredentials();
        if (next) credentials = next;
      } catch {
        /* keep the last frame and the previous pass */
      }
    }
    await cleanupPc();

    pc = new RTCPeerConnection();
    for (const kind of WHEP_RECVONLY_KINDS) {
      pc.addTransceiver(kind, { direction: 'recvonly' });
    }
    pc.ontrack = (ev) => {
      if (closed) return;
      remoteStream = collectRemoteStream(remoteStream, ev.track, ev.streams);
      opts.onStream(remoteStream);
      opts.onStatus('live');
    };
    pc.onconnectionstatechange = () => {
      if (!pc || closed) return;
      if (pc.connectionState === 'failed') {
        opts.onError('Связь с эфиром оборвалась');
        opts.onStatus('error');
        scheduleRetry();
      }
    };

    try {
      const offer = await pc.createOffer();
      if (closed) return;
      await pc.setLocalDescription(offer);
      if (closed) return;
      await waitIceGathering(pc, 2000, (finish) => {
        iceAbort = finish;
      });
      iceAbort = null;
      if (closed || !pc.localDescription?.sdp) return;

      opts.onStatus('negotiating');
      const headers: Record<string, string> = {
        'Content-Type': 'application/sdp',
      };
      if (opts.credentials && credentials.bearer) {
        headers.Authorization = `Bearer ${credentials.bearer}`;
      }
      fetchAbort = new AbortController();
      const res = await fetch(credentials.whep_url, {
        method: 'POST',
        headers,
        body: pc.localDescription.sdp,
        signal: fetchAbort.signal,
      });
      const text = await res.text();
      if (closed) return;
      if (!res.ok) {
        if (res.status === 401 && opts.refreshCredentials) {
          try {
            const next = await opts.refreshCredentials();
            if (next) {
              credentials = next;
              scheduleRetry();
              return;
            }
          } catch {
            /* fall through and retry with the frame held */
          }
        }
        if (isPublisherMissingStatus(res.status, text)) {
          scheduleRetry();
          return;
        }
        opts.onError(`Эфир недоступен (${res.status})`);
        opts.onStatus('error');
        scheduleRetry();
        return;
      }

      const loc = res.headers.get('Location');
      if (loc) {
        resourceUrl = loc.startsWith('http')
          ? loc
          : new URL(loc, credentials.whep_url).toString();
      }
      await pc.setRemoteDescription({ type: 'answer', sdp: text });
      if (closed) return;
    } catch (e) {
      if (closed) return;
      const msg = e instanceof Error ? e.message : 'Сбой эфира';
      opts.onError(msg);
      opts.onStatus('error');
      scheduleRetry();
    }
  };

  void attempt();

  return {
    close: () => {
      closed = true;
      iceAbort?.();
      iceAbort = null;
      fetchAbort?.abort();
      fetchAbort = null;
      if (retryTimer != null) {
        window.clearTimeout(retryTimer);
        retryTimer = null;
      }
      opts.onStatus('closed');
      void cleanupPc();
    },
  };
}
