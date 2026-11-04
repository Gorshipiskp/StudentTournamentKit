<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import {
    getAdminDiagnostics,
    getOrganizerToken,
    loginOrganizer,
    setOrganizerToken,
    type HealthStatus,
    type PlatformDiagnostics,
  } from './api';
  import AdminShell from './AdminShell.svelte';
  import ToastHost from './ToastHost.svelte';
  import { humanApiError, toastErr, toastOk } from './toast';

  let token = $state<string | null>(null);
  let username = $state('organizer');
  let password = $state('');
  let loginError = $state<string | null>(null);
  let busy = $state(false);
  let loading = $state(false);
  let diag = $state<PlatformDiagnostics | null>(null);
  let timer: ReturnType<typeof setInterval> | null = null;

  const STATUS_RU: Record<HealthStatus, string> = {
    HEALTHY: 'Связь в порядке',
    DEGRADED: 'Есть сбои',
    OFFLINE: 'Нет связи',
    UNKNOWN: 'Проверяем',
  };

  const MATCH_RU: Record<string, string> = {
    live: 'Идёт',
    warmup: 'Разминка',
    knife: 'Ножевой',
    server_assigned: 'Сервер назначен',
  };

  onMount(() => {
    token = getOrganizerToken();
    if (token) void refresh(true);
  });

  onDestroy(() => stopTimer());

  function stopTimer() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    }
  }

  async function refresh(initial = false) {
    if (initial) loading = true;
    try {
      diag = await getAdminDiagnostics();
      if (!timer) {
        timer = setInterval(() => {
          void refresh(false);
        }, 8000);
      }
    } catch (e) {
      const raw = e instanceof Error ? e.message : String(e);
      toastErr(humanApiError(raw));
      if (raw.startsWith('401')) {
        setOrganizerToken(null);
        token = null;
        stopTimer();
      }
    } finally {
      loading = false;
    }
  }

  async function onLogin(e: Event) {
    e.preventDefault();
    loginError = null;
    busy = true;
    try {
      const res = await loginOrganizer(username, password);
      setOrganizerToken(res.access_token);
      token = res.access_token;
      password = '';
      await refresh(true);
      toastOk('Вы вошли');
    } catch (err) {
      loginError = humanApiError(err instanceof Error ? err.message : String(err));
    } finally {
      busy = false;
    }
  }

  function onLogout() {
    setOrganizerToken(null);
    token = null;
    diag = null;
    stopTimer();
  }

  const trouble = $derived(
    (diag?.checks.filter((c) => c.status === 'OFFLINE' || c.status === 'DEGRADED') ?? []).length,
  );
</script>

{#if !token}
  <div class="login-wrap">
    <main class="login surface">
      <h1 class="display">Состояние</h1>
      <p class="muted">Войдите как организатор — увидите, что работает и что починить.</p>
      <form class="form" onsubmit={onLogin}>
        <label class="field">
          Логин
          <input bind:value={username} autocomplete="username" />
        </label>
        <label class="field">
          Пароль
          <input type="password" bind:value={password} autocomplete="current-password" />
        </label>
        {#if loginError}
          <p class="err" role="alert">{loginError}</p>
        {/if}
        <button class="btn btn-primary" type="submit" disabled={busy}>Войти</button>
      </form>
    </main>
    <ToastHost />
  </div>
{:else}
  <AdminShell
    title="Состояние"
    subtitle="Что сломано и что сделать. Обновляется само."
    current="status"
    showLogout
    {loading}
    onlogout={onLogout}
  >
    <div class="toolbar">
      {#if diag}
        <span class="pill status-{diag.overall}">{diag.summary}</span>
      {/if}
      <button type="button" class="btn btn-ghost" disabled={busy || loading} onclick={() => refresh()}
        >Проверить снова</button
      >
    </div>

    {#if trouble > 0}
      <p class="callout warn" role="status">
        Сначала закройте красные и жёлтые карточки — без них эфир и матч не соберутся.
      </p>
    {/if}

    <section class="grid" aria-label="Системы">
      {#each diag?.checks ?? [] as row (row.id)}
        <article class="card status-{row.status}">
          <header>
            <h2>{row.title}</h2>
            <span class="pill status-{row.status}">{STATUS_RU[row.status]}</span>
          </header>
          <p class="why">{row.why}</p>
          <p class="where muted">Где: {row.where}</p>
          {#if row.fix}
            <p class="fix"><strong>Что сделать.</strong> {row.fix}</p>
          {/if}
        </article>
      {/each}
    </section>

    <section class="matches" aria-label="Матчи">
      <h2 class="block-title">Активные матчи</h2>
      {#if !diag?.matches.length}
        <p class="muted">Сейчас нет матча в разминке или в игре.</p>
      {:else}
        {#each diag.matches as m (m.match_id)}
          <article class="match status-{m.overall}">
            <header>
              <h3>
                {MATCH_RU[m.status] ?? m.status}
                {#if m.map}<span class="muted"> · {m.map}</span>{/if}
              </h3>
              <a class="btn btn-ghost" href={`/director/${encodeURIComponent(m.match_id)}`}
                >Пульт</a
              >
            </header>
            <p class="muted id">{m.match_id}</p>
            {#if m.problems.length === 0}
              <p class="why">Матч в порядке. Табло смотрят: {m.overlay_viewers}.</p>
            {:else}
              <ul>
                {#each m.problems as p}
                  <li>
                    <strong>{p.title}.</strong>
                    {p.why}
                    {#if p.fix}<span class="fix-inline"> {p.fix}</span>{/if}
                  </li>
                {/each}
              </ul>
            {/if}
          </article>
        {/each}
      {/if}
    </section>
  </AdminShell>
{/if}

<style>
  .login-wrap {
    min-height: 100vh;
    display: grid;
    place-items: center;
    padding: 1.5rem;
  }
  .login {
    width: min(100%, 22rem);
    padding: 1.5rem;
  }
  .form {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    margin-top: 1rem;
  }
  .err {
    color: var(--danger, #d48484);
    margin: 0;
  }
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 1rem;
  }
  .callout {
    padding: 0.7rem 0.9rem;
    border-radius: var(--radius-sm, 6px);
    margin: 0 0 1rem;
  }
  .callout.warn {
    background: color-mix(in srgb, #e8b86d 16%, transparent);
    border: 1px solid color-mix(in srgb, #e8b86d 40%, transparent);
  }
  .grid {
    display: grid;
    gap: 0.75rem;
    grid-template-columns: repeat(auto-fill, minmax(17rem, 1fr));
  }
  .card,
  .match {
    padding: 0.85rem 0.95rem;
    border-radius: var(--radius, 8px);
    border: 1px solid var(--border, rgba(255, 248, 235, 0.12));
    background: rgba(8, 9, 11, 0.45);
  }
  .card header,
  .match header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.5rem;
  }
  h2,
  h3 {
    margin: 0;
    font-size: 1rem;
  }
  .block-title {
    margin: 1.5rem 0 0.7rem;
    font-size: 1.15rem;
  }
  .why,
  .where,
  .fix {
    margin: 0.4rem 0 0;
    font-size: 0.9rem;
    line-height: 1.4;
  }
  .fix {
    color: var(--accent, #d4a84b);
  }
  .id {
    margin: 0.2rem 0 0.5rem;
    font-size: 0.78rem;
    word-break: break-all;
  }
  ul {
    margin: 0.4rem 0 0;
    padding-left: 1.1rem;
  }
  li {
    margin: 0.35rem 0;
    font-size: 0.9rem;
    line-height: 1.4;
  }
  .fix-inline {
    color: var(--accent, #d4a84b);
  }
  .pill {
    flex-shrink: 0;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    padding: 0.2rem 0.5rem;
    border-radius: 99px;
  }
  .status-HEALTHY {
    color: #9fdf9a;
  }
  .pill.status-HEALTHY {
    background: color-mix(in srgb, #9fdf9a 18%, transparent);
  }
  .status-DEGRADED {
    color: #e8b86d;
  }
  .pill.status-DEGRADED {
    background: color-mix(in srgb, #e8b86d 18%, transparent);
  }
  .status-OFFLINE {
    color: #d48484;
  }
  .pill.status-OFFLINE {
    background: color-mix(in srgb, #d48484 18%, transparent);
  }
  .status-UNKNOWN {
    color: var(--text-muted, #9a948a);
  }
  .pill.status-UNKNOWN {
    background: rgba(255, 248, 235, 0.08);
  }
  .card.status-OFFLINE,
  .match.status-OFFLINE {
    border-color: color-mix(in srgb, #d48484 45%, transparent);
  }
  .card.status-DEGRADED,
  .match.status-DEGRADED {
    border-color: color-mix(in srgb, #e8b86d 40%, transparent);
  }
</style>
