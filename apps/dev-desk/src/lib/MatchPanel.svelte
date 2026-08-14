<script lang="ts">
  import { onMount } from 'svelte';
  import {
    createPlatformMatch,
    fetchPlatformMatch,
    fetchPlatformStatus,
    fetchStaffLinks,
    getOrganizerToken,
    launchLiveCs2,
    loginOrganizer,
    setDeskMatchContext,
    type StaffLinks,
  } from './api';
  import { buildMatchLinks, openAllMatchTabs, type MatchLink } from './matchLinks';

  const LS_ID = 'stk-dev-desk-match-id';
  const LS_RECENT = 'stk-dev-desk-recent-matches';
  const staffCacheKey = (id: string) => `stk-dev-desk-staff-${id}`;

  let {
    onFlash,
    onMatchChange,
  }: {
    onFlash?: (msg: string) => void;
    onMatchChange?: (matchId: string) => void;
  } = $props();

  let matchId = $state('');
  let draftId = $state('');
  let recent = $state<string[]>([]);
  let platformUp = $state(false);
  let platformDetail = $state<string | null>(null);
  let verifyNote = $state<string | null>(null);
  let busy = $state(false);
  let staffLinks = $state<StaffLinks | null>(null);
  let organizerPassword = $state('');
  let hasOrganizerToken = $state(false);

  let links = $derived(buildMatchLinks(matchId));

  function loadRecent(): string[] {
    try {
      const raw = localStorage.getItem(LS_RECENT);
      if (!raw) return [];
      const parsed = JSON.parse(raw) as unknown;
      if (!Array.isArray(parsed)) return [];
      return parsed
        .filter((x): x is string => typeof x === 'string' && x.trim().length > 0)
        .slice(0, 8);
    } catch {
      return [];
    }
  }

  function syncQuery(id: string) {
    const url = new URL(window.location.href);
    if (id) url.searchParams.set('match', id);
    else url.searchParams.delete('match');
    window.history.replaceState({}, '', url);
  }

  function persist(id: string) {
    const clean = id.trim();
    if (!clean) return;
    localStorage.setItem(LS_ID, clean);
    const next = [clean, ...loadRecent().filter((x) => x !== clean)].slice(0, 8);
    localStorage.setItem(LS_RECENT, JSON.stringify(next));
    recent = next;
  }

  function applyId(id: string, writeQuery = true) {
    const clean = id.trim();
    matchId = clean;
    draftId = clean;
    if (clean) persist(clean);
    if (writeQuery) syncQuery(clean);
    onMatchChange?.(clean);
    verifyNote = null;
    staffLinks = loadStaffCache(clean);
    void setDeskMatchContext(clean || null);
  }

  function loadStaffCache(id: string): StaffLinks | null {
    if (!id) return null;
    try {
      const raw = sessionStorage.getItem(staffCacheKey(id));
      if (!raw) return null;
      return JSON.parse(raw) as StaffLinks;
    } catch {
      return null;
    }
  }

  function saveStaffCache(id: string, links: StaffLinks) {
    try {
      sessionStorage.setItem(staffCacheKey(id), JSON.stringify(links));
    } catch {
      /* ignore */
    }
  }

  function flash(msg: string) {
    onFlash?.(msg);
  }

  async function refreshPlatform() {
    try {
      const st = await fetchPlatformStatus();
      platformUp = st.up;
      platformDetail = st.up ? null : st.detail || 'Platform API не отвечает на :8000';
    } catch (e) {
      platformUp = false;
      platformDetail = e instanceof Error ? e.message : String(e);
    }
  }

  async function onApply() {
    applyId(draftId);
    if (!matchId) {
      flash('Укажите match ID');
      return;
    }
    flash(`Матч: ${matchId}`);
    if (platformUp) {
      busy = true;
      try {
        const m = await fetchPlatformMatch(matchId);
        const status = typeof m.status === 'string' ? m.status : 'ok';
        verifyNote = `На API: ${status}`;
      } catch (e) {
        verifyNote = e instanceof Error ? e.message : String(e);
      } finally {
        busy = false;
      }
    } else {
      verifyNote = 'Локальные ссылки готовы (API выключен — проверка пропущена)';
    }
  }

  async function onCreate() {
    busy = true;
    try {
      await refreshPlatform();
      if (!platformUp) {
        flash(platformDetail || 'Сначала поднимите API платформы');
        return;
      }
      const wanted = draftId.trim() || undefined;
      const created = await createPlatformMatch(wanted ? { match_id: wanted } : {});
      const id = typeof created.match_id === 'string' ? created.match_id : wanted;
      if (!id) {
        flash('API не вернул match_id');
        return;
      }
      applyId(id);
      verifyNote = `Создан: ${id}`;
      flash(`Матч создан: ${id}`);
    } catch (e) {
      flash(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  function onOpenAll() {
    if (!matchId.trim()) {
      flash('Сначала задайте match ID');
      return;
    }
    openAllMatchTabs(matchId);
    flash('Открыты overlay, режиссёр, lab');
  }

  async function onLiveCs2() {
    if (!matchId.trim()) {
      flash('Сначала задайте match ID');
      return;
    }
    busy = true;
    try {
      const res = await launchLiveCs2(matchId);
      flash(res.note || 'Окно Live CS2 открыто');
    } catch (e) {
      const hint = `Вручную: .\\scripts\\live-cs2-local.ps1 -MatchId ${matchId.trim()}`;
      flash(`${e instanceof Error ? e.message : String(e)}. ${hint}`);
    } finally {
      busy = false;
    }
  }

  async function onStaffLinks() {
    if (!matchId.trim()) {
      flash('Сначала задайте match ID');
      return;
    }
    if (!platformUp) {
      flash('Нужен Platform API на :8000');
      return;
    }
    busy = true;
    try {
      let token = getOrganizerToken();
      if (!token && organizerPassword.trim()) {
        token = await loginOrganizer(organizerPassword.trim());
        hasOrganizerToken = true;
        organizerPassword = '';
      }
      const links = await fetchStaffLinks(matchId, token);
      staffLinks = links;
      saveStaffCache(matchId, links);
      flash('Ссылки команды готовы');
    } catch (e) {
      flash(e instanceof Error ? e.message : String(e));
    } finally {
      busy = false;
    }
  }

  function openStaffUrl(url: string) {
    window.open(url, '_blank', 'noopener,noreferrer');
  }

  async function copyStaffUrl(label: string, url: string) {
    try {
      await navigator.clipboard.writeText(url);
      flash(`Скопировано: ${label}`);
    } catch {
      flash('Не удалось скопировать');
    }
  }

  function openLink(link: MatchLink) {
    window.open(link.url, '_blank', 'noopener,noreferrer');
  }

  async function copyLink(link: MatchLink, e: MouseEvent) {
    e.stopPropagation();
    try {
      await navigator.clipboard.writeText(link.url);
      flash(`Скопировано: ${link.title}`);
    } catch {
      flash('Не удалось скопировать');
    }
  }

  onMount(() => {
    hasOrganizerToken = Boolean(getOrganizerToken());
    recent = loadRecent();
    const fromQuery = new URLSearchParams(window.location.search).get('match')?.trim() || '';
    const saved = localStorage.getItem(LS_ID) || '';
    const initial = fromQuery || saved;
    if (initial) {
      matchId = initial;
      draftId = initial;
      staffLinks = loadStaffCache(initial);
      if (fromQuery) persist(fromQuery);
      syncQuery(initial);
      onMatchChange?.(initial);
      void setDeskMatchContext(initial);
    }
    void refreshPlatform();
  });
</script>

<section class="match" aria-label="Контекст матча">
  <div class="block-head">
    <h2>Матч</h2>
    <p>
      ID → ссылки. {#if platformUp}API доступен.{:else}Без API ссылки всё равно локальные.{/if}
    </p>
  </div>

  {#if !platformUp && platformDetail}
    <div class="hint" role="status">{platformDetail}</div>
  {/if}

  <div class="row">
    <label class="field">
      <span>Match ID</span>
      <input
        type="text"
        bind:value={draftId}
        placeholder="m_dev или uuid"
        spellcheck="false"
        onkeydown={(e) => {
          if (e.key === 'Enter') void onApply();
        }}
      />
    </label>
    <div class="actions">
      <button type="button" class="btn primary" disabled={busy} onclick={() => void onApply()}>
        Применить
      </button>
      <button type="button" class="btn" disabled={busy} onclick={() => void onCreate()}>
        Создать
      </button>
    </div>
  </div>

  {#if recent.length > 0}
    <div class="recent" aria-label="Недавние матчи">
      {#each recent as id (id)}
        <button
          type="button"
          class="chip"
          class:active={id === matchId}
          onclick={() => applyId(id)}
        >
          {id}
        </button>
      {/each}
    </div>
  {/if}

  {#if verifyNote}
    <p class="verify">{verifyNote}</p>
  {/if}

  {#if matchId}
    <div class="links">
      {#each links as link (link.id)}
        <div class="link-card">
          <button type="button" class="link-main" onclick={() => openLink(link)}>
            <strong>{link.title}</strong>
            <span class="url">{link.url}</span>
            {#if link.hint}
              <span class="link-hint">{link.hint}</span>
            {/if}
          </button>
          <button
            type="button"
            class="copy"
            title="Копировать URL"
            onclick={(e) => void copyLink(link, e)}
          >
            Копировать
          </button>
        </div>
      {/each}
    </div>

    <div class="presets">
      <button type="button" class="btn primary" onclick={onOpenAll}>Открыть всё по матчу</button>
      <button type="button" class="btn" disabled={busy} onclick={() => void onLiveCs2()}>
        Live CS2
      </button>
    </div>

    <section class="staff" aria-label="Комментаторы и команда">
      <h3>Комментаторы и команда</h3>
      <p class="staff-lead">
        Эфир комментатора — <code>/watch</code> на overlay (:5173). Нужен invite с Platform API.
      </p>

      {#if !hasOrganizerToken}
        <label class="field staff-pass">
          <span>Пароль организатора</span>
          <input
            type="password"
            bind:value={organizerPassword}
            placeholder="из .env ORGANIZER_PASSWORD"
            autocomplete="current-password"
          />
        </label>
      {:else}
        <p class="staff-note muted">Вход организатора сохранён (как в /admin).</p>
      {/if}

      <button
        type="button"
        class="btn primary"
        disabled={busy || !platformUp}
        onclick={() => void onStaffLinks()}
      >
        Получить ссылки команды
      </button>

      {#if staffLinks}
        <ul class="staff-links">
          <li>
            <span>Комментатор (эфир)</span>
            <code>{staffLinks.commentator.url}</code>
            <div class="staff-actions">
              <button type="button" class="btn" onclick={() => openStaffUrl(staffLinks!.commentator.url)}>
                Открыть
              </button>
              <button
                type="button"
                class="btn"
                onclick={() => void copyStaffUrl('комментатор', staffLinks!.commentator.url)}
              >
                Копировать
              </button>
            </div>
          </li>
          <li>
            <span>Судья</span>
            <code>{staffLinks.judge.url}</code>
            <div class="staff-actions">
              <button type="button" class="btn" onclick={() => openStaffUrl(staffLinks!.judge.url)}>
                Открыть
              </button>
              <button
                type="button"
                class="btn"
                onclick={() => void copyStaffUrl('судья', staffLinks!.judge.url)}
              >
                Копировать
              </button>
            </div>
          </li>
        </ul>
        <p class="staff-hint muted">
          Для live-картинки: OBS WHIP → MediaMTX, затем откройте ссылку комментатора.
        </p>
      {:else}
        <p class="staff-hint muted">
          Нажмите «Получить ссылки команды» — откроется реальный /watch с invite (после OBS WHIP).
        </p>
      {/if}
    </section>

    <p class="live-hint">
      <code>.\scripts\live-cs2-local.ps1 -MatchId {matchId}</code>
    </p>
  {:else}
    <p class="empty">Введите ID → «Применить». Можно открыть с <code>?match=…</code>.</p>
  {/if}
</section>

<style>
  .block-head {
    margin-bottom: 0.65rem;
  }

  .block-head h2 {
    margin: 0;
    font-size: 0.68rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  .block-head p,
  .empty,
  .verify,
  .live-hint {
    margin: 0.25rem 0 0;
    color: var(--text-dim);
    font-size: 0.8rem;
    line-height: 1.35;
  }

  .hint {
    margin-bottom: 0.55rem;
    padding: 0.5rem 0.65rem;
    border: 1px solid color-mix(in srgb, var(--warn) 40%, var(--border-strong));
    background: var(--warn-muted);
    border-radius: var(--radius);
    font-size: 0.8rem;
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
    align-items: flex-end;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
    flex: 1 1 180px;
    min-width: 0;
  }

  .field span {
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  input {
    min-height: 2.15rem;
    padding: 0.35rem 0.6rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    color: var(--text);
    font-family: var(--mono, ui-monospace, monospace);
    font-size: 0.86rem;
  }

  input:focus {
    outline: 2px solid color-mix(in srgb, var(--accent) 45%, transparent);
    outline-offset: 1px;
  }

  .actions,
  .presets {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .btn {
    min-height: 2.15rem;
    padding: 0.35rem 0.7rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    background: var(--bg-elevated);
    color: var(--text);
    font-size: 0.78rem;
    font-weight: 650;
    cursor: pointer;
    transition: border-color var(--ease), background var(--ease);
  }

  .btn.primary {
    border-color: color-mix(in srgb, var(--accent) 50%, var(--border-strong));
    background: color-mix(in srgb, var(--accent) 16%, var(--bg-elevated));
  }

  .btn:hover:not(:disabled) {
    border-color: var(--accent-line);
  }

  .btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .recent {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    margin-top: 0.55rem;
  }

  .chip {
    padding: 0.22rem 0.5rem;
    border: 1px solid var(--border);
    border-radius: 999px;
    background: transparent;
    color: var(--text-muted);
    font-family: var(--mono, ui-monospace, monospace);
    font-size: 0.7rem;
    cursor: pointer;
    transition: border-color var(--ease), color var(--ease);
  }

  .chip.active,
  .chip:hover {
    border-color: var(--accent-line);
    color: var(--text);
  }

  .links {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 0.45rem;
    margin-top: 0.75rem;
  }

  .link-card {
    display: flex;
    flex-direction: column;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-panel);
    overflow: hidden;
    transition: border-color var(--ease), transform 140ms ease;
    animation: link-in 0.3s var(--ease) both;
  }

  .link-card:hover {
    border-color: var(--accent-line);
  }

  .link-main {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.2rem;
    text-align: left;
    padding: 0.6rem 0.7rem 0.35rem;
    border: 0;
    background: transparent;
    color: var(--text);
    cursor: pointer;
    width: 100%;
  }

  .link-main strong {
    font-size: 0.82rem;
  }

  .url {
    font-size: 0.66rem;
    color: var(--text-dim);
    word-break: break-all;
    font-family: var(--mono, ui-monospace, monospace);
  }

  .link-hint {
    font-size: 0.66rem;
    color: var(--warn);
  }

  .copy {
    align-self: stretch;
    margin: 0;
    padding: 0.35rem 0.7rem 0.55rem;
    border: 0;
    border-top: 1px solid var(--border);
    background: transparent;
    color: var(--accent);
    font-size: 0.7rem;
    font-weight: 650;
    cursor: pointer;
    text-align: left;
  }

  .copy:hover {
    background: var(--bg-hover);
  }

  .presets {
    margin-top: 0.65rem;
  }

  .live-hint code,
  .empty code {
    font-size: 0.72rem;
  }

  .verify {
    color: var(--text-muted);
  }

  .staff {
    margin-top: 1rem;
    padding-top: 0.85rem;
    border-top: 1px dashed var(--border-strong);
  }

  .staff h3 {
    margin: 0;
    font-size: 0.68rem;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  .staff-lead,
  .staff-note,
  .staff-hint {
    margin: 0.35rem 0 0;
    font-size: 0.78rem;
    line-height: 1.35;
    color: var(--text-dim);
  }

  .staff-pass {
    margin-top: 0.65rem;
    margin-bottom: 0.55rem;
  }

  .staff-links {
    list-style: none;
    margin: 0.75rem 0 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
  }

  .staff-links li {
    padding: 0.55rem 0.65rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--bg-panel);
  }

  .staff-links span {
    display: block;
    font-size: 0.72rem;
    font-weight: 650;
    color: var(--text-muted);
    margin-bottom: 0.25rem;
  }

  .staff-links code {
    display: block;
    font-size: 0.66rem;
    word-break: break-all;
    color: var(--text-dim);
    margin-bottom: 0.45rem;
  }

  .staff-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .muted {
    color: var(--text-muted);
  }

  @keyframes link-in {
    from {
      opacity: 0;
      transform: translateY(4px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }
</style>
