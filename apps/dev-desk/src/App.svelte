<script lang="ts">
  import { onMount } from 'svelte';
  import {
    fetchDeskHealth,
    fetchProcesses,
    startProcess,
    stopProcess,
    type DeskProcess,
  } from './lib/api';
  import ProcessCard from './lib/ProcessCard.svelte';
  import MatchPanel from './lib/MatchPanel.svelte';

  /** Базовый стек: API → фронты → MediaMTX */
  const STACK_IDS = ['api', 'overlay', 'dashboard', 'judge', 'mediamtx'] as const;

  let deskUp = $state(false);
  let items = $state<DeskProcess[]>([]);
  let error = $state<string | null>(null);
  let loading = $state(true);
  let busyId = $state<string | null>(null);
  let stackBusy = $state(false);
  let toast = $state<string | null>(null);
  let pulse = $state(false);
  let lastRefreshAt = $state<number | null>(null);
  let activeMatch = $state('');

  let refreshAge = $state('—');

  async function refresh() {
    const up = await fetchDeskHealth();
    deskUp = up;
    if (!up) {
      items = [];
      error =
        'Desk API не отвечает на :7199. Запустите: .\\scripts\\dev-desk-api.ps1';
      loading = false;
      return;
    }
    try {
      items = await fetchProcesses();
      error = null;
      lastRefreshAt = Date.now();
      pulse = true;
      window.setTimeout(() => {
        pulse = false;
      }, 520);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  function flash(msg: string) {
    toast = msg;
    window.setTimeout(() => {
      if (toast === msg) toast = null;
    }, 2600);
  }

  async function onStart(id: string) {
    busyId = id;
    try {
      const updated = await startProcess(id, {
        matchId: activeMatch || undefined,
      });
      items = items.map((p) => (p.id === id ? updated : p));
      flash(updated.note || `${updated.title}: запущено`);
      window.setTimeout(() => void refresh(), 1200);
    } catch (e) {
      flash(e instanceof Error ? e.message : String(e));
    } finally {
      busyId = null;
    }
  }

  async function onStop(id: string) {
    busyId = id;
    try {
      const updated = await stopProcess(id);
      items = items.map((p) => (p.id === id ? updated : p));
      flash(updated.note || `${updated.title}: остановлено`);
      window.setTimeout(() => void refresh(), 800);
    } catch (e) {
      flash(e instanceof Error ? e.message : String(e));
    } finally {
      busyId = null;
    }
  }

  async function raiseBaseStack() {
    if (!deskUp) {
      flash('Сначала Desk API на :7199');
      return;
    }
    stackBusy = true;
    const started: string[] = [];
    const skipped: string[] = [];
    try {
      let snapshot = await fetchProcesses();
      items = snapshot;
      for (const id of STACK_IDS) {
        const proc = snapshot.find((p) => p.id === id);
        if (!proc) continue;
        if (proc.running) {
          skipped.push(proc.title);
          continue;
        }
        busyId = id;
        try {
          const updated = await startProcess(id);
          items = items.map((p) => (p.id === id ? updated : p));
          started.push(updated.title);
          snapshot = snapshot.map((p) => (p.id === id ? updated : p));
        } catch (e) {
          flash(e instanceof Error ? e.message : String(e));
          break;
        }
      }
      if (started.length) {
        flash(
          skipped.length
            ? `Поднято: ${started.join(', ')}. Уже работало: ${skipped.length}`
            : `Базовый стек: ${started.join(', ')}`,
        );
      } else if (skipped.length) {
        flash('Базовый стек уже запущен');
      }
      window.setTimeout(() => void refresh(), 1400);
    } finally {
      busyId = null;
      stackBusy = false;
    }
  }

  function onMatchChange(id: string) {
    activeMatch = id;
  }

  onMount(() => {
    void refresh();
    const poll = window.setInterval(() => void refresh(), 4000);
    const age = window.setInterval(() => {
      if (lastRefreshAt == null) {
        refreshAge = '—';
        return;
      }
      const sec = Math.max(0, Math.round((Date.now() - lastRefreshAt) / 1000));
      refreshAge = sec < 2 ? 'сейчас' : `${sec}с назад`;
    }, 1000);
    return () => {
      window.clearInterval(poll);
      window.clearInterval(age);
    };
  });
</script>

<div class="desk">
  <header class="head">
    <div>
      <p class="eyebrow">StudentTournamentKit</p>
      <h1>Dev Desk</h1>
      <p class="sub">
        Локальный стек и матч
        {#if activeMatch}
          · <span class="match-tag">{activeMatch}</span>
        {/if}
      </p>
    </div>
    <div class="head-actions">
      <span class="pill pulse-wrap" class:ok={deskUp} class:bad={!deskUp} class:pulse>
        <span class="pill-dot" aria-hidden="true"></span>
        {deskUp ? 'Desk API' : 'Нет Desk API'}
      </span>
      <span class="age" title="Авто-опрос каждые 4с">пульс {refreshAge}</span>
      <button type="button" class="btn" disabled={loading || stackBusy} onclick={() => refresh()}>
        Обновить
      </button>
    </div>
  </header>

  {#if error}
    <div class="banner" role="status">{error}</div>
  {/if}

  <div class="columns">
    <section class="block" aria-label="Процессы без match ID">
      <div class="block-head row-head">
        <div>
          <h2>Стек</h2>
          <p>Сервисы. Комментатор — invite из «Ссылки команды» (реальный /watch).</p>
        </div>
        <button
          type="button"
          class="btn primary"
          disabled={!deskUp || stackBusy || loading}
          onclick={() => void raiseBaseStack()}
        >
          {stackBusy ? 'Поднимаю…' : 'Поднять базовый стек'}
        </button>
      </div>

      <div class="quick-opens" aria-label="Быстро открыть">
        <button
          type="button"
          class="btn"
          onclick={() =>
            window.open('http://127.0.0.1:5173/overlay-lab', '_blank', 'noopener,noreferrer')
          }
        >
          Лаборатория оверлея
        </button>
        <button
          type="button"
          class="btn"
          disabled={!activeMatch}
          title={activeMatch ? undefined : 'Сначала задайте match ID в блоке «Матч»'}
          onclick={() =>
            window.open(
              `http://127.0.0.1:5174/director/${encodeURIComponent(activeMatch)}`,
              '_blank',
              'noopener,noreferrer',
            )
          }
        >
          Режиссёр
        </button>
        <button
          type="button"
          class="btn primary"
          disabled={!activeMatch}
          title={
            activeMatch
              ? 'Сначала «Получить ссылки команды» в блоке Матч — откроется /watch с invite'
              : 'Сначала задайте match ID'
          }
          onclick={() => {
            const el = document.querySelector('[aria-label="Комментаторы и команда"]');
            el?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
            flash(
              activeMatch
                ? 'Ниже: «Получить ссылки команды» → Открыть комментатора'
                : 'Сначала match ID',
            );
          }}
        >
          К комментатору
        </button>
      </div>

      {#if loading && items.length === 0 && !error}
        <p class="empty">Загрузка статусов…</p>
      {:else if items.length === 0 && !error}
        <p class="empty">Нет процессов в реестре.</p>
      {:else}
        <div class="grid">
          {#each items as item, i (item.id)}
            <div class="card-enter" style="--i: {i}">
              <ProcessCard
                {item}
                busy={busyId === item.id || stackBusy}
                matchId={activeMatch}
                onStart={() => onStart(item.id)}
                onStop={() => onStop(item.id)}
                onFlash={flash}
              />
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <div class="match-wrap">
      <MatchPanel onFlash={flash} onMatchChange={onMatchChange} />
    </div>
  </div>

  {#if toast}
    <div class="toast" role="status">{toast}</div>
  {/if}
</div>

<style>
  .desk {
    max-width: 1280px;
    margin: 0 auto;
    padding: 1rem 1rem 1.5rem;
  }

  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.75rem;
    padding-bottom: 0.85rem;
    border-bottom: 1px solid var(--border);
    margin-bottom: 0.95rem;
  }

  .eyebrow {
    margin: 0;
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--accent);
  }

  h1 {
    margin: 0.15rem 0 0;
    font-family: var(--font-display);
    font-size: clamp(1.35rem, 2.4vw, 1.75rem);
    letter-spacing: 0.02em;
  }

  .sub {
    margin: 0.25rem 0 0;
    color: var(--text-muted);
    font-size: 0.82rem;
  }

  .match-tag {
    font-family: var(--mono, ui-monospace, monospace);
    color: var(--accent);
  }

  .head-actions {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    flex-wrap: wrap;
  }

  .pill {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.3rem 0.6rem;
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    color: var(--text-muted);
    transition: border-color var(--ease), background var(--ease), color var(--ease);
  }

  .pill.ok {
    color: var(--ok);
    border-color: color-mix(in srgb, var(--ok) 35%, var(--border-strong));
    background: var(--ok-muted);
  }

  .pill.bad {
    color: var(--danger);
    border-color: color-mix(in srgb, var(--danger) 35%, var(--border-strong));
    background: var(--danger-muted);
  }

  .pill-dot {
    width: 0.38rem;
    height: 0.38rem;
    border-radius: 50%;
    background: currentColor;
  }

  .pulse .pill-dot {
    animation: status-pulse 0.52s var(--ease);
  }

  .age {
    font-size: 0.7rem;
    color: var(--text-dim);
    letter-spacing: 0.04em;
  }

  .btn {
    min-height: 2.15rem;
    padding: 0.35rem 0.75rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    color: var(--text);
    font-size: 0.8rem;
    font-weight: 650;
    cursor: pointer;
    transition: border-color var(--ease), background var(--ease), transform 120ms ease;
  }

  .btn.primary {
    border-color: color-mix(in srgb, var(--accent) 50%, var(--border-strong));
    background: color-mix(in srgb, var(--accent) 16%, var(--bg-elevated));
  }

  .btn:hover:not(:disabled) {
    border-color: var(--accent-line);
  }

  .btn:active:not(:disabled) {
    transform: translateY(1px);
  }

  .btn:disabled {
    opacity: 0.5;
  }

  .banner {
    margin-bottom: 0.75rem;
    padding: 0.6rem 0.8rem;
    border: 1px solid color-mix(in srgb, var(--warn) 40%, var(--border-strong));
    background: var(--warn-muted);
    color: var(--text);
    border-radius: var(--radius);
    font-size: 0.86rem;
    line-height: 1.35;
  }

  .columns {
    display: grid;
    gap: 1rem;
  }

  @media (min-width: 1100px) {
    .columns {
      grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
      align-items: start;
      gap: 1.15rem;
    }

    .match-wrap {
      margin-top: 0;
      padding-top: 0;
      border-top: none;
      border-left: 1px solid var(--border);
      padding-left: 1.15rem;
    }
  }

  .block-head {
    margin-bottom: 0.65rem;
  }

  .row-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.55rem;
  }

  .quick-opens {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-bottom: 0.75rem;
  }

  .block-head h2 {
    margin: 0;
    font-size: 0.68rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  .block-head p,
  .empty {
    margin: 0.25rem 0 0;
    color: var(--text-dim);
    font-size: 0.8rem;
  }

  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 0.55rem;
  }

  .card-enter {
    animation: card-in 0.35s var(--ease) both;
    animation-delay: calc(var(--i, 0) * 35ms);
  }

  .match-wrap {
    margin-top: 0.35rem;
    padding-top: 0.85rem;
    border-top: 1px solid var(--border);
  }

  .toast {
    position: fixed;
    left: 50%;
    bottom: 1.1rem;
    transform: translateX(-50%);
    z-index: 20;
    max-width: min(92vw, 440px);
    padding: 0.6rem 0.9rem;
    background: var(--bg-panel);
    border: 1px solid var(--accent-line);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    font-size: 0.86rem;
    animation: toast-in 0.28s var(--ease);
  }

  @keyframes status-pulse {
    0% {
      transform: scale(1);
      box-shadow: 0 0 0 0 color-mix(in srgb, currentColor 50%, transparent);
    }
    40% {
      transform: scale(1.35);
      box-shadow: 0 0 0 6px transparent;
    }
    100% {
      transform: scale(1);
      box-shadow: 0 0 0 0 transparent;
    }
  }

  @keyframes card-in {
    from {
      opacity: 0;
      transform: translateY(6px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  @keyframes toast-in {
    from {
      opacity: 0;
      transform: translate(-50%, 8px);
    }
    to {
      opacity: 1;
      transform: translate(-50%, 0);
    }
  }
</style>
