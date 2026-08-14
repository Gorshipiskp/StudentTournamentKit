<script lang="ts">
  import type { DeskProcess } from './api';

  let {
    item,
    busy = false,
    matchId = '',
    onStart,
    onStop,
    onFlash,
  }: {
    item: DeskProcess;
    busy?: boolean;
    matchId?: string;
    onStart: () => void;
    onStop: () => void;
    onFlash?: (msg: string) => void;
  } = $props();

  function openUrl() {
    if (item.open_url) window.open(item.open_url, '_blank', 'noopener,noreferrer');
  }

  async function copyUrl() {
    if (!item.open_url) return;
    try {
      await navigator.clipboard.writeText(item.open_url);
      onFlash?.('Скопировано');
    } catch {
      onFlash?.('Не удалось скопировать');
    }
  }

  const statusLabel = $derived(item.running ? 'Работает' : 'Выключен');
  const startBlocked = $derived(
    Boolean(item.needs_match && !(matchId || item.match_id)?.trim()),
  );
</script>

<article class="card" class:on={item.running} data-id={item.id}>
  <div class="top">
    <span class="dot" class:live={item.running} aria-hidden="true"></span>
    <div class="titles">
      <h2>{item.title}</h2>
      <p class="meta">
        {#if item.port != null}
          :{item.port}
        {:else}
          —
        {/if}
        · {statusLabel}
        {#if item.managed}
          · desk
        {/if}
        {#if item.needs_match}
          · нужен матч
        {/if}
      </p>
    </div>
  </div>

  <p class="detail">{item.detail}</p>

  <div class="actions">
    <button
      type="button"
      class="btn primary"
      disabled={busy || item.running || startBlocked}
      title={startBlocked ? 'Сначала задайте match ID в блоке «Матч»' : undefined}
      onclick={onStart}
    >
      Запустить
    </button>
    <button
      type="button"
      class="btn"
      disabled={busy || !item.managed}
      onclick={onStop}
      title={!item.managed && item.running
        ? 'Запущено не через Desk — остановите окно вручную'
        : undefined}
    >
      Остановить
    </button>
    <button type="button" class="btn ghost" disabled={!item.open_url} onclick={openUrl}>
      Открыть
    </button>
    <button type="button" class="btn ghost" disabled={!item.open_url} onclick={() => void copyUrl()}>
      Копировать
    </button>
  </div>
</article>

<style>
  .card {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    padding: 0.75rem 0.8rem 0.8rem;
    background: var(--bg-panel);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    overflow: hidden;
    transition:
      border-color var(--ease),
      transform 160ms ease,
      box-shadow var(--ease);
  }

  .card:hover {
    border-color: color-mix(in srgb, var(--accent) 28%, var(--border-strong));
  }

  .card::before {
    content: '';
    position: absolute;
    left: 0;
    right: 0;
    top: 0;
    height: 2px;
    background: linear-gradient(90deg, transparent, var(--border-strong), transparent);
    transform: scaleX(0.35);
    opacity: 0.65;
    transition:
      transform 280ms var(--ease),
      opacity 280ms var(--ease),
      background 280ms var(--ease);
  }

  .card.on::before {
    background: linear-gradient(90deg, transparent, var(--accent), transparent);
    transform: scaleX(1);
    opacity: 1;
  }

  .top {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
  }

  .dot {
    flex-shrink: 0;
    width: 0.5rem;
    height: 0.5rem;
    margin-top: 0.3rem;
    border-radius: 50%;
    background: var(--text-dim);
    transition: background var(--ease), box-shadow var(--ease);
  }

  .dot.live {
    background: var(--ok);
    box-shadow: 0 0 10px color-mix(in srgb, var(--ok) 55%, transparent);
    animation: live-breathe 2.2s ease-in-out infinite;
  }

  h2 {
    margin: 0;
    font-family: var(--font-display);
    font-size: 0.95rem;
    font-weight: 700;
    letter-spacing: 0.01em;
  }

  .meta {
    margin: 0.15rem 0 0;
    font-size: 0.7rem;
    color: var(--text-muted);
    letter-spacing: 0.04em;
  }

  .detail {
    margin: 0;
    font-size: 0.75rem;
    line-height: 1.3;
    color: var(--text-dim);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
    margin-top: 0.1rem;
  }

  .btn {
    min-height: 2rem;
    padding: 0.3rem 0.55rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    color: var(--text);
    font-size: 0.75rem;
    font-weight: 650;
    cursor: pointer;
    transition: border-color var(--ease), background var(--ease);
  }

  .btn:hover:not(:disabled) {
    border-color: var(--accent-line);
    background: var(--bg-hover);
  }

  .btn:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  .btn.primary {
    background: color-mix(in srgb, var(--accent) 18%, var(--bg-elevated));
    border-color: color-mix(in srgb, var(--accent) 40%, var(--border-strong));
  }

  .btn.ghost {
    background: transparent;
  }

  @keyframes live-breathe {
    0%,
    100% {
      box-shadow: 0 0 6px color-mix(in srgb, var(--ok) 40%, transparent);
    }
    50% {
      box-shadow: 0 0 12px color-mix(in srgb, var(--ok) 70%, transparent);
    }
  }
</style>
