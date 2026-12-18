<script lang="ts">
  import {
    createStaffLinks,
    fetchWhipPublish,
    getMatchHealth,
    getMatchPublic,
    getProduction,
    postServer,
    postServerCancel,
    startMatch,
    startMatchLive,
    syncMatchScoreboard,
    type JoinListItem,
    type StaffLinks,
    type WhipPublishCredentials,
  } from './api';
  import SeriesCard from './SeriesCard.svelte';
  import ServerDoor from './ServerDoor.svelte';
  import { humanApiError, toastErr, toastOk } from './toast';

  let { matchId }: { matchId: string } = $props();

  let status = $state<string>('…');
  let busy = $state(false);
  let links = $state<StaffLinks | null>(null);
  let whip = $state<WhipPublishCredentials | null>(null);
  let whipReady = $state<boolean | null>(null);
  let whipDetail = $state<string | null>(null);
  let copied = $state<string | null>(null);
  let liveNote = $state<string | null>(null);
  let scoreA = $state('0');
  let scoreB = $state('0');
  let roundNo = $state('0');
  let joinItems = $state<JoinListItem[]>([]);
  let joinError = $state<string | null>(null);
  let doorReload = $state(0);
  let cancelArmed = $state(false);
  let gamePaused = $state(false);
  let onBreak = $state(false);

  $effect(() => {
    void refreshStatus(matchId);
    void pollWhip(matchId);
    const t = window.setInterval(() => void pollWhip(matchId), 3000);
    return () => window.clearInterval(t);
  });

  function statusBadge(s: string): string {
    if (s === 'live') return 'badge-live';
    if (s === 'completed' || s === 'finished') return 'badge-completed';
    return 'badge-idle';
  }

  function statusLabel(s: string): string {
    if (s === 'live') return 'Идёт';
    if (s === 'pending' || s === 'created' || s === 'ready') return 'Ожидает';
    if (s === 'completed' || s === 'finished') return 'Завершён';
    if (s === 'forfeited') return 'Тех. поражение';
    if (s === 'cancelled') return 'Отменён';
    return s;
  }

  async function refreshStatus(id: string) {
    try {
      const m = await getMatchPublic(id);
      status = m.status;
      scoreA = String(m.score?.team_a ?? 0);
      scoreB = String(m.score?.team_b ?? 0);
      roundNo = String(m.round ?? 0);
      gamePaused = !!(m.actual_paused || m.desired_paused);
      try {
        const picture = await getProduction(id);
        onBreak = picture.desired.scene === 'break';
      } catch {
        /* картинка эфира неизвестна, пауза уже прочитана */
      }
    } catch {
      status = '?';
    }
    doorReload += 1;
  }

  async function pollWhip(id: string) {
    try {
      const h = await getMatchHealth(id);
      const w = h.components.whip;
      if (!w) {
        whipReady = null;
        whipDetail = null;
        return;
      }
      whipReady = w.status === 'HEALTHY';
      whipDetail = w.detail ?? w.status;
    } catch {
      whipReady = null;
      whipDetail = null;
    }
  }

  async function fetchLinks(silent = false) {
    try {
      links = await createStaffLinks(matchId);
      if (!silent) toastOk('Ссылки готовы');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    }
  }

  async function onCancel() {
    if (busy) return;
    if (!cancelArmed) {
      cancelArmed = true;
      return;
    }
    busy = true;
    try {
      const data = await postServerCancel(matchId);
      toastOk(
        data.duplicate
          ? 'Матч уже отменён'
          : 'Матч отменён. На эфире карточка без победителя, паузу снять нельзя.',
      );
      cancelArmed = false;
      if (data.match?.status) status = data.match.status;
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onServer(action: 'pause' | 'resume' | 'break' | 'return') {
    if (busy) return;
    busy = true;
    try {
      const data = await postServer(matchId, action);
      if (!data.confirmed) {
        toastErr('Сервер не ответил');
        return;
      }
      if (action === 'break' || action === 'pause') gamePaused = true;
      if (action === 'return' || action === 'resume') gamePaused = false;
      if (action === 'break') onBreak = true;
      if (action === 'return') onBreak = false;
      if (action === 'break') {
        toastOk(data.scene_live ? 'Перерыв. Игра стоит.' : 'Игра стоит. Картинка в OBS не сменилась.');
      } else if (action === 'return') {
        toastOk(data.scene_live ? 'Игра идёт.' : 'Пауза снята. Картинка в OBS не сменилась.');
      } else {
        toastOk(action === 'pause' ? 'Игра на паузе' : 'Пауза снята');
      }
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onStartFake() {
    busy = true;
    liveNote = null;
    try {
      const res = await startMatch(matchId);
      status = res.match.status;
      toastOk('Репетиция запущена — ссылки для команды готовы');
      await fetchLinks(true);
      await refreshStatus(matchId);
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onStartLive() {
    const allowed = joinItems.filter((i) => i.allowed).length;
    if (allowed === 0) {
      const go = window.confirm(
        'Никого с Steam ID нет — сервер никого не пустит. Запустить матч всё равно?',
      );
      if (!go) return;
    }
    busy = true;
    liveNote = null;
    try {
      const res = await startMatchLive(matchId);
      status = res.match.status;
      const cfg = res.bridge_config;
      liveNote = res.note
        ? res.note
        : cfg
          ? `Локальный сервер: матч ${cfg.MatchId}, сервер ${cfg.ServerId}`
          : 'Старт на локальном сервере выполнен';
      toastOk('Матч на локальном сервере запущен');
      await fetchLinks(true);
      await refreshStatus(matchId);
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onLinks() {
    busy = true;
    try {
      await fetchLinks(false);
    } finally {
      busy = false;
    }
  }

  async function onWhip() {
    busy = true;
    try {
      whip = await fetchWhipPublish(matchId);
      toastOk('Данные для OBS готовы — скопируйте сервер и токен');
      await pollWhip(matchId);
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onScoreSyncFromServer() {
    busy = true;
    try {
      const res = await syncMatchScoreboard(matchId, { from_server: true });
      scoreA = String(res.match.score.team_a);
      scoreB = String(res.match.score.team_b);
      roundNo = String(res.match.round);
      toastOk(res.note || 'Табло взято с игрового сервера');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onScoreSyncManual() {
    busy = true;
    try {
      const a = Number(scoreA);
      const b = Number(scoreB);
      const r = Number(roundNo);
      if (![a, b, r].every((n) => Number.isFinite(n) && n >= 0)) {
        toastErr('Счёт и раунд — целые числа от 0');
        return;
      }
      const res = await syncMatchScoreboard(matchId, {
        from_server: false,
        score_team_a: Math.trunc(a),
        score_team_b: Math.trunc(b),
        round: Math.trunc(r),
      });
      scoreA = String(res.match.score.team_a);
      scoreB = String(res.match.score.team_b);
      roundNo = String(res.match.round);
      toastOk(res.note || 'Табло записано вручную');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function copy(label: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      copied = label;
      setTimeout(() => {
        if (copied === label) copied = null;
      }, 1600);
    } catch {
      toastErr('Не удалось скопировать — выделите текст вручную');
    }
  }

  const nextHint = $derived.by(() => {
    if (status === 'completed' || status === 'finished' || status === 'forfeited' || status === 'cancelled') {
      return 'Матч уже закончен. Ссылки и OBS можно не трогать.';
    }
    if (status === 'live') {
      if (whipReady === false) {
        return 'Дальше: подключите OBS — комментаторы ещё без картинки.';
      }
      if (!links) {
        return 'Дальше: раздайте ссылки режиссёру, судье и комментатору.';
      }
      if (whipReady === true) {
        return 'Эфир идёт. Откройте пульт, чтобы менять сцены.';
      }
      return 'Эфир запущен. Раздайте ссылки и при необходимости подключите OBS.';
    }
    if (!joinItems.some((p) => p.allowed) && !joinError) {
      return 'Сначала у кого-то должен быть Steam ID — иначе сервер никого не пустит.';
    }
    return 'Когда состав готов — репетиция (без CS2) или живой матч на локальном сервере.';
  });
</script>

<div class="ops surface">
  <div class="ops-head">
    <h3 class="display">Этот матч</h3>
    <span class="badge {statusBadge(status)}">{statusLabel(status)}</span>
    <code class="mid" title="Номер матча">{matchId}</code>
    <button
      type="button"
      class="btn btn-ghost refresh"
      disabled={busy}
      onclick={() => void copy('mid', matchId)}
    >
      {copied === 'mid' ? 'Скопировано' : 'Копировать номер'}
    </button>
    <a class="btn btn-ghost" href={`/director/${encodeURIComponent(matchId)}`}>Открыть пульт</a>
    <button type="button" class="btn btn-ghost refresh" disabled={busy} onclick={() => refreshStatus(matchId)}
      >Обновить</button
    >
  </div>

  <p class="next-hint" role="status">{nextHint}</p>

  <section class="step" aria-labelledby="step-join">
    <h4 class="step-h display" id="step-join">
      <span class="step-n">1</span>
      Кого пускаем на сервер
    </h4>
    {#if !joinError && !joinItems.some((p) => p.allowed)}
      <p class="join-warn">
        Никого с Steam ID нет — если запустить матч, пустой список на сервер не уйдёт.
      </p>
    {/if}
    <ServerDoor
      {matchId}
      reload={doorReload}
      onlist={(people) => {
        joinItems = people;
        joinError = null;
      }}
    />
  </section>

  <section class="step" aria-labelledby="step-start">
    <h4 class="step-h display" id="step-start">
      <span class="step-n">2</span>
      Запустить
    </h4>
    <div class="launch-grid">
      <div class="launch-item">
        <button type="button" class="btn btn-primary" disabled={busy} onclick={onStartFake}>
          {busy ? 'Запускаем…' : 'Репетиция'}
        </button>
        <span class="btn-cap">Без CS2 — проверка эфира и ссылок</span>
      </div>
      <div class="launch-item">
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={onStartLive}>
          Живой матч
        </button>
        <span class="btn-cap">Локальный dedicated, игроки заходят в CS2</span>
      </div>
    </div>
  </section>

  <section class="step" aria-labelledby="step-links">
    <h4 class="step-h display" id="step-links">
      <span class="step-n">3</span>
      Ссылки команде эфира
    </h4>
    <p class="hint muted">
      Секрет на экране не показываем (скриншоты). Скопируйте и отправьте человеку в мессенджер.
    </p>
    <button type="button" class="btn btn-ghost" disabled={busy} onclick={onLinks}>
      {links ? 'Обновить ссылки' : 'Показать ссылки'}
    </button>
    {#if links}
      <ul class="links">
        <li>
          <span>Режиссёр — пульт сцен</span>
          <button type="button" class="btn btn-ghost" onclick={() => copy('dir', links!.director_url)}>
            {copied === 'dir' ? 'Скопировано' : 'Скопировать'}
          </button>
        </li>
        <li>
          <span>Судья — пауза и решение</span>
          <button type="button" class="btn btn-ghost" onclick={() => copy('judge', links!.judge.url)}>
            {copied === 'judge' ? 'Скопировано' : 'Скопировать'}
          </button>
        </li>
        <li>
          <span>Комментатор — смотреть эфир</span>
          <button
            type="button"
            class="btn btn-ghost"
            onclick={() => copy('watch', links!.commentator.url)}
          >
            {copied === 'watch' ? 'Скопировано' : 'Скопировать'}
          </button>
        </li>
      </ul>
    {/if}
  </section>

  <section class="step" aria-labelledby="step-obs">
    <h4 class="step-h display" id="step-obs">
      <span class="step-n">4</span>
      Картинка комментаторам
    </h4>
    <p
      class="whip-status"
      class:ok={whipReady === true}
      class:bad={whipReady === false}
      role="status"
    >
      {#if whipReady === true}
        Эфир с OBS доходит до сервера — комментаторы должны видеть картинку.
      {:else if whipReady === false}
        OBS ещё не шлёт картинку. Нажмите «Подключить OBS», вставьте сервер и токен, затем «Начать
        трансляцию».
      {:else}
        Проверяем, доходит ли картинка с OBS…
      {/if}
    </p>
    {#if liveNote}
      <p class="note">{liveNote}</p>
    {/if}
    <button type="button" class="btn btn-ghost" disabled={busy} onclick={onWhip}>
      {whip ? 'Обновить данные OBS' : 'Подключить OBS'}
    </button>
    {#if whip}
      <div class="whip">
        <ol class="steps muted">
          <li>OBS → Настройки → Трансляция → сервис <strong>WHIP</strong> (не Twitch и не «Свой»).</li>
          <li>
            Поле <strong>Сервер</strong> = строка ниже целиком (должна заканчиваться на
            <code>/whip</code>).
          </li>
          <li>
            Поле <strong>Токен предъявителя</strong> — скопируйте токен <em>без</em> слова Bearer.
          </li>
          <li>«Применить» → «Начать трансляцию». Статус выше должен стать зелёным.</li>
        </ol>
        <p class="hint muted">
          Токен ~{Math.round(whip.ttl / 60)} мин. Если OBS пишет ошибку — обновите данные и вставьте
          заново. Нужен OBS Studio 30+.
        </p>
        <ul class="links">
          <li>
            <span>Сервер</span>
            <code>{whip.whip_url}</code>
            <button type="button" class="btn btn-ghost" onclick={() => copy('whip-url', whip!.whip_url)}>
              {copied === 'whip-url' ? 'Скопировано' : 'Скопировать'}
            </button>
          </li>
          <li>
            <span>Токен</span>
            <button type="button" class="btn btn-ghost" onclick={() => copy('whip-tok', whip!.bearer)}>
              {copied === 'whip-tok' ? 'Скопировано' : 'Скопировать токен'}
            </button>
          </li>
        </ul>
        {#if whipDetail && whipReady === false}
          <p class="hint muted">Сервер: {whipDetail}</p>
        {/if}
      </div>
    {/if}
  </section>

  <section class="step" aria-label="Сервер">
    <h4 class="step-h display">Сервер</h4>
    {#if status !== 'cancelled'}
      <p class="hint muted">Перерыв ставит игру и просит картинку «перерыв».</p>
    {/if}
    <div class="launch-grid">
      {#if status === 'cancelled'}
        <p class="hint">Матч отменён. Паузу снять нельзя, победителя нет.</p>
      {:else}
        {#if gamePaused}
          <button type="button" class="btn btn-primary" disabled={busy} onclick={() => onServer('resume')}>Возобновить матч</button>
        {:else}
          <button type="button" class="btn btn-primary" disabled={busy} onclick={() => onServer('pause')}>Приостановить матч</button>
        {/if}
        {#if onBreak}
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => onServer('return')}>Вернуть игру</button>
        {:else}
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => onServer('break')}>Перерыв</button>
        {/if}
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={onCancel}>
          {cancelArmed ? 'Да, отменить без победителя' : 'Отменить матч'}
        </button>
      {/if}
    </div>
  </section>

  <SeriesCard {matchId} />

  <section class="step" aria-labelledby="step-score">
    <h4 class="step-h display" id="step-score">
      <span class="step-n">5</span>
      Табло на эфире
    </h4>
    <p class="hint muted">
      Если счёт на оверлее отстал — «С сервера» запросит актуальный снимок. «Записать вручную» —
      если сервер молчит.
    </p>
    <div class="score-row">
      <button
        type="button"
        class="btn btn-primary"
        disabled={busy}
        onclick={onScoreSyncFromServer}
      >
        С сервера
      </button>
      <label class="field">
        Счёт A
        <input bind:value={scoreA} type="number" min="0" step="1" />
      </label>
      <label class="field">
        Счёт B
        <input bind:value={scoreB} type="number" min="0" step="1" />
      </label>
      <label class="field">
        Раунд
        <input bind:value={roundNo} type="number" min="0" step="1" />
      </label>
      <button type="button" class="btn btn-ghost" disabled={busy} onclick={onScoreSyncManual}>
        Записать вручную
      </button>
    </div>
  </section>
</div>

<style>
  .ops {
    margin-top: 0.75rem;
    padding: 1rem 1.05rem;
  }
  .ops-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
    margin-bottom: 0.75rem;
  }
  .next-hint {
    margin: 0 0 0.15rem;
    padding: 0.7rem 0.85rem;
    border-radius: var(--radius-sm);
    background: var(--bg-input);
    border: 1px solid var(--border);
    font-size: 0.9rem;
    line-height: 1.4;
  }
  .step {
    margin-top: 1rem;
    padding-top: 0.85rem;
    border-top: 1px solid var(--border);
  }
  .step-h {
    display: flex;
    gap: 0.5rem;
    align-items: baseline;
    margin: 0 0 0.4rem;
    font-size: 0.98rem;
  }
  .step-n {
    font-weight: 800;
    color: var(--accent);
    font-variant-numeric: tabular-nums;
  }
  .launch-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 0.85rem 1.25rem;
    margin-top: 0.35rem;
  }
  .launch-item {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    align-items: flex-start;
  }
  .btn-cap {
    font-size: 0.78rem;
    color: var(--muted);
    line-height: 1.3;
    max-width: 16rem;
  }
  h3 {
    margin: 0;
    font-size: 1.05rem;
  }
  .mid {
    font-family: var(--mono, ui-monospace, monospace);
    font-size: 0.78rem;
    word-break: break-all;
    max-width: 100%;
    padding: 0.15rem 0.4rem;
    background: var(--bg-input);
    border-radius: var(--radius-sm);
    color: var(--text-muted);
  }
  h4 {
    margin: 0.85rem 0 0.35rem;
    font-size: 0.98rem;
  }
  .refresh {
    margin-left: auto;
    min-height: 2.2rem;
    padding: 0.35rem 0.7rem;
    font-size: 0.85rem;
  }
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
  }
  .score-sync {
    margin-top: 0.85rem;
    padding-top: 0.75rem;
    border-top: 1px solid var(--border);
  }
  .join-warn {
    margin: 0.4rem 0 0;
    font-size: 0.88rem;
    line-height: 1.4;
    color: var(--danger);
  }
  .score-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
    align-items: flex-end;
    margin-top: 0.45rem;
  }
  .score-row .field {
    margin: 0;
    min-width: 5.5rem;
  }
  .score-row .field input {
    width: 5.5rem;
  }
  .whip-status {
    margin: 0.75rem 0 0;
    padding: 0.55rem 0.75rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border);
    font-size: 0.9rem;
    line-height: 1.35;
    background: var(--bg-input);
  }
  .whip-status.ok {
    border-color: color-mix(in srgb, var(--ok) 45%, var(--border));
    color: var(--ok);
  }
  .whip-status.bad {
    border-color: color-mix(in srgb, var(--accent) 40%, var(--border));
    color: var(--text);
  }
  .whip {
    margin-top: 0.75rem;
    padding-top: 0.65rem;
    border-top: 1px solid var(--border);
  }
  .steps {
    margin: 0.35rem 0 0.5rem;
    padding-left: 1.2rem;
    font-size: 0.88rem;
    line-height: 1.45;
  }
  .hint {
    margin: 0.45rem 0 0;
    font-size: 0.85rem;
    line-height: 1.4;
  }
  .note {
    margin: 0.5rem 0 0;
    font-size: 0.88rem;
  }
  .more {
    margin-top: 0.65rem;
  }
  .more summary {
    cursor: pointer;
    font-size: 0.85rem;
  }
  .links {
    list-style: none;
    margin: 0.75rem 0 0;
    padding: 0;
    border-top: 1px solid var(--border);
  }
  .whip .links {
    margin-top: 0.5rem;
    border-top: none;
  }
  .links li {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    align-items: center;
    padding: 0.55rem 0;
    border-top: 1px solid var(--border);
    font-size: 0.9rem;
  }
  .whip .links li:first-child {
    border-top: none;
  }
  .links span {
    min-width: 9rem;
    flex: 1 1 12rem;
    color: var(--muted);
    font-weight: 600;
  }
  .links code {
    flex: 1 1 12rem;
    word-break: break-all;
    font-size: 0.78rem;
    background: var(--bg-input);
    padding: 0.35rem 0.5rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border);
    font-family: var(--mono);
  }
  .links code.token {
    user-select: all;
  }
</style>
