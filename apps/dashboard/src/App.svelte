<script lang="ts">
  import { onMount } from 'svelte';
  import {
    isAdminBracketPath,
    isAdminBrandingPath,
    isAdminDiagnosticsPath,
    isAdminEnvPath,
    isAdminPath,
    resolveAdminTournamentId,
    resolveMatchId,
  } from './lib/api';
  import AdminPage from './lib/AdminPage.svelte';
  import AdminDiagnosticsPage from './lib/AdminDiagnosticsPage.svelte';
  import AdminEnvPage from './lib/AdminEnvPage.svelte';
  import BracketPage from './lib/BracketPage.svelte';
  import BrandingPage from './lib/BrandingPage.svelte';
  import DirectorPage from './lib/DirectorPage.svelte';
  import TeamsPage from './lib/TeamsPage.svelte';
  import { bakedBuildId, liveActionBusy, pageMayReload, startLiveReload, textFieldFocused, versionUrlFor } from '@stk/live-page';

  let mode = $state<
    | 'boot'
    | 'admin'
    | 'env'
    | 'status'
    | 'teams'
    | 'bracket'
    | 'branding'
    | 'director'
    | 'home'
  >('boot');
  let matchId = $state<string | null>(null);
  let tournamentId = $state<string | null>(null);
  let directorDraft = $state('');

  $effect(() => {
    return startLiveReload({
      versionUrl: versionUrlFor(window.location.pathname),
      baked: bakedBuildId(),
      allowed: () => pageMayReload(textFieldFocused(), liveActionBusy()),
    });
  });

  function openDirector() {
    const id = directorDraft.trim();
    if (!id) return;
    try {
      localStorage.setItem('stk_dashboard_last_match', id);
    } catch {
      /* ignore */
    }
    window.location.href = `/director/${encodeURIComponent(id)}`;
  }

  onMount(() => {
    const path = window.location.pathname;
    if (isAdminPath(path)) {
      if (isAdminEnvPath(path)) {
        mode = 'env';
        return;
      }
      if (isAdminDiagnosticsPath(path)) {
        mode = 'status';
        return;
      }
      const tid = resolveAdminTournamentId(path);
      if (tid && isAdminBrandingPath(path)) {
        tournamentId = tid;
        mode = 'branding';
      } else if (tid && isAdminBracketPath(path)) {
        tournamentId = tid;
        mode = 'bracket';
      } else if (tid) {
        tournamentId = tid;
        mode = 'teams';
      } else {
        mode = 'admin';
      }
      return;
    }
    const id = resolveMatchId(path, window.location.search);
    matchId = id;
    if (!id) {
      try {
        directorDraft = localStorage.getItem('stk_dashboard_last_match') || '';
      } catch {
        directorDraft = '';
      }
      mode = 'home';
    } else {
      mode = 'director';
    }
  });
</script>

{#if mode === 'admin'}
  <AdminPage />
{:else if mode === 'env'}
  <AdminEnvPage />
{:else if mode === 'status'}
  <AdminDiagnosticsPage />
{:else if mode === 'teams' && tournamentId}
  <TeamsPage {tournamentId} />
{:else if mode === 'bracket' && tournamentId}
  <BracketPage {tournamentId} />
{:else if mode === 'branding' && tournamentId}
  <BrandingPage {tournamentId} />
{:else if mode === 'home'}
  <main class="boot">
    <p class="eyebrow">StudentTournamentKit</p>
    <h1 class="display">Турнир по CS2</h1>
    <p class="lead">Сначала соберите турнир. В день матча откройте пульт сцен.</p>

    <a class="path-card" href="/admin">
      <strong>Подготовить турнир</strong>
      <span>Команды, сетка, запуск матча, ссылки команде эфира</span>
    </a>

    <form
      class="path-card form-card"
      onsubmit={(e) => {
        e.preventDefault();
        openDirector();
      }}
    >
      <strong>Открыть пульт матча</strong>
      <span>Сцены на эфире. Нужна ссылка организатора или вход в админку в этом браузере.</span>
      <div class="row">
        <label class="sr-only" for="director-match">Номер матча</label>
        <input
          id="director-match"
          type="text"
          bind:value={directorDraft}
          placeholder="Номер матча, например m_dev"
          spellcheck="false"
          autocomplete="off"
        />
        <button type="submit" class="btn btn-primary" disabled={!directorDraft.trim()}>
          Открыть
        </button>
      </div>
    </form>
  </main>
{:else if mode === 'director' && matchId}
  <DirectorPage {matchId} />
{:else}
  <main class="boot"><p>Загружаем…</p></main>
{/if}

<style>
  .boot {
    max-width: 28rem;
    margin: 3.5rem auto;
    padding: 0 1.25rem 2rem;
  }

  .eyebrow {
    margin: 0;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--accent);
  }

  h1 {
    margin: 0.35rem 0 0;
    font-size: 1.75rem;
  }

  .lead {
    margin: 0.5rem 0 0;
    color: var(--text-muted);
    line-height: 1.45;
  }

  .path-card {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    margin-top: 1.25rem;
    padding: 1rem 1.05rem;
    border-radius: var(--radius);
    border: 1px solid var(--border);
    background: var(--bg-elevated, var(--bg-input));
    color: inherit;
    text-decoration: none;
  }

  a.path-card:hover {
    border-color: color-mix(in srgb, var(--accent) 45%, var(--border));
  }

  .path-card strong {
    font-size: 1.05rem;
  }

  .path-card span {
    color: var(--text-muted);
    font-size: 0.88rem;
    line-height: 1.4;
  }

  .form-card {
    margin-top: 0.85rem;
  }

  .row {
    display: flex;
    gap: 0.5rem;
    align-items: stretch;
    margin-top: 0.55rem;
  }

  .row input {
    flex: 1;
    min-width: 0;
    min-height: var(--touch);
    padding: 0.5rem 0.65rem;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border);
    background: var(--bg-input);
    color: var(--text);
    font-family: var(--mono, ui-monospace, monospace);
    font-size: 0.9rem;
  }

  .row input:focus {
    outline: 2px solid color-mix(in srgb, var(--accent) 45%, transparent);
    outline-offset: 1px;
  }

  .row .btn {
    flex-shrink: 0;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
    border: 0;
  }
</style>
