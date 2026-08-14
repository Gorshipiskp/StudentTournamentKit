<script lang="ts">
  import { onMount } from 'svelte';
  import {
    isAdminBracketPath,
    isAdminBrandingPath,
    isAdminPath,
    resolveAdminTournamentId,
    resolveMatchId,
  } from './lib/api';
  import AdminPage from './lib/AdminPage.svelte';
  import BracketPage from './lib/BracketPage.svelte';
  import BrandingPage from './lib/BrandingPage.svelte';
  import DirectorPage from './lib/DirectorPage.svelte';
  import TeamsPage from './lib/TeamsPage.svelte';

  let mode = $state<
    'boot' | 'admin' | 'teams' | 'bracket' | 'branding' | 'director' | 'home'
  >('boot');
  let matchId = $state<string | null>(null);
  let tournamentId = $state<string | null>(null);
  let directorDraft = $state('');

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
{:else if mode === 'teams' && tournamentId}
  <TeamsPage {tournamentId} />
{:else if mode === 'bracket' && tournamentId}
  <BracketPage {tournamentId} />
{:else if mode === 'branding' && tournamentId}
  <BrandingPage {tournamentId} />
{:else if mode === 'home'}
  <main class="boot">
    <p class="eyebrow">StudentTournamentKit</p>
    <h1 class="display">Организатор</h1>
    <p class="lead">Турниры и панель режиссёра на одном фронте.</p>

    <div class="boot-actions">
      <a class="btn btn-primary" href="/admin">Админ — турниры</a>
    </div>

    <form
      class="director-form"
      onsubmit={(e) => {
        e.preventDefault();
        openDirector();
      }}
    >
      <div class="field">
        <label for="director-match">Панель режиссёра</label>
        <div class="row">
          <input
            id="director-match"
            type="text"
            bind:value={directorDraft}
            placeholder="m_dev или uuid матча"
            spellcheck="false"
            autocomplete="off"
          />
          <button type="submit" class="btn btn-primary" disabled={!directorDraft.trim()}>
            Открыть
          </button>
        </div>
      </div>
    </form>

    <p class="hint muted">
      Прямая ссылка: <code>/director/&lt;matchId&gt;</code>
    </p>
  </main>
{:else if mode === 'director' && matchId}
  <DirectorPage {matchId} />
{:else}
  <main class="boot"><p>Загрузка…</p></main>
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

  .boot-actions {
    margin-top: 1.35rem;
  }

  .director-form {
    margin-top: 1.5rem;
    padding-top: 1.25rem;
    border-top: 1px solid var(--border);
  }

  .director-form .field {
    margin-bottom: 0;
  }

  .row {
    display: flex;
    gap: 0.5rem;
    align-items: stretch;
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

  .hint {
    margin-top: 1rem;
    font-size: 0.85rem;
  }

  code {
    background: var(--bg-panel);
    padding: 0.15rem 0.4rem;
    border-radius: 3px;
    font-size: 0.82rem;
  }
</style>
