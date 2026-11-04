/** Silent page pickup. The broadcast overlay does not reload itself. */

const TRIED = "stk_live_reload_for";

export function versionUrlFor(pathname: string): string | null {
  const path = pathname.toLowerCase();
  if (path.startsWith("/director")) return "/director/version.json";
  if (path.startsWith("/judge")) return "/judge/version.json";
  if (path.startsWith("/watch")) return "/watch/version.json";
  return null;
}

export function shouldSilentReload(opts: {
  baked: string;
  remote: string;
  alreadyTried: string | null;
  allowed: boolean;
}): boolean {
  if (!opts.baked || !opts.remote || opts.baked === opts.remote) return false;
  if (opts.alreadyTried === opts.remote) return false;
  return opts.allowed;
}

export function pageMayReload(textFocused: boolean, actionBusy: boolean): boolean {
  return !textFocused && !actionBusy;
}

export function watchMayReload(phase: string | null, paused: boolean, mediaReconnecting: boolean): boolean {
  if (mediaReconnecting) return true;
  return paused || phase === "warmup" || phase === "freeze" || phase === "ended";
}

let actionBusy = false;

export function setLiveActionBusy(busy: boolean): void {
  actionBusy = busy;
}

export function liveActionBusy(): boolean {
  return actionBusy;
}

export function textFieldFocused(doc: Document = document): boolean {
  const el = doc.activeElement;
  if (!el) return false;
  const tag = el.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
}

export function startLiveReload(opts: {
  versionUrl: string | null;
  baked: string;
  allowed: () => boolean;
  periodMs?: number;
  reload?: () => void;
  fetchImpl?: typeof fetch;
  storage?: Storage;
}): () => void {
  if (!opts.versionUrl || !opts.baked) return () => undefined;
  const period = opts.periodMs ?? 15000;
  const fetchImpl = opts.fetchImpl ?? fetch;
  const storage = opts.storage ?? sessionStorage;
  const reload = opts.reload ?? (() => window.location.reload());
  let timer = 0;
  let stopped = false;

  const tick = async () => {
    if (stopped) return;
    try {
      const res = await fetchImpl(opts.versionUrl + "?t=" + Date.now(), { cache: "no-store" });
      if (!res.ok) return;
      const body = (await res.json()) as { id?: string };
      const remote = (body.id || "").trim();
      const tried = storage.getItem(TRIED);
      if (
        shouldSilentReload({
          baked: opts.baked,
          remote,
          alreadyTried: tried,
          allowed: opts.allowed(),
        })
      ) {
        storage.setItem(TRIED, remote);
        reload();
      }
    } catch {
      /* next poll */
    }
  };

  timer = window.setInterval(() => void tick(), period);
  void tick();
  return () => {
    stopped = true;
    window.clearInterval(timer);
  };
}

export function bakedBuildId(): string {
  const id = (import.meta as ImportMeta & { env?: Record<string, string> }).env?.VITE_STK_BUILD_ID;
  return (id || "").trim();
}
