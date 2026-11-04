<script lang="ts">
  import { onMount } from 'svelte';
  import {
    exportAdminEnv,
    getAdminEnv,
    getOrganizerToken,
    importAdminEnv,
    loginOrganizer,
    patchAdminEnv,
    setOrganizerToken,
    type EnvVarItem,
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
  let reveal = $state(false);
  let query = $state('');
  let items = $state<EnvVarItem[]>([]);
  let envPath = $state('');
  let drafts = $state<Record<string, string>>({});
  let importMode = $state<'merge' | 'replace'>('merge');
  let fileInput = $state<HTMLInputElement | null>(null);

  const dirtyCount = $derived(Object.keys(drafts).length);

  const groups = $derived.by(() => {
    const q = query.trim().toLowerCase();
    const map = new Map<string, EnvVarItem[]>();
    for (const item of items) {
      const help = (item.help || '').toLowerCase();
      if (
        q &&
        !item.key.toLowerCase().includes(q) &&
        !item.group.toLowerCase().includes(q) &&
        !help.includes(q)
      ) {
        continue;
      }
      const list = map.get(item.group) ?? [];
      list.push(item);
      map.set(item.group, list);
    }
    return [...map.entries()];
  });

  onMount(() => {
    token = getOrganizerToken();
    if (token) void refresh(true);
  });

  async function refresh(initial = false) {
    if (initial) loading = true;
    try {
      const res = await getAdminEnv(reveal);
      items = res.items;
      envPath = res.path;
    } catch (e) {
      const raw = e instanceof Error ? e.message : String(e);
      toastErr(humanApiError(raw));
      if (raw.startsWith('401')) {
        setOrganizerToken(null);
        token = null;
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
    items = [];
    drafts = {};
  }

  function displayValue(item: EnvVarItem): string {
    if (item.key in drafts) return drafts[item.key];
    if (item.secret && !reveal) return '';
    return item.value ?? '';
  }

  function onEdit(item: EnvVarItem, next: string) {
    drafts = { ...drafts, [item.key]: next };
  }

  async function save() {
    if (dirtyCount === 0) return;
    busy = true;
    try {
      const res = await patchAdminEnv({ ...drafts });
      drafts = {};
      toastOk(
        res.restart_needed
          ? 'Сохранено. Перезапустите API, если меняли MySQL или порт.'
          : 'Сохранено в .env',
      );
      await refresh();
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function toggleReveal() {
    if (!reveal) {
      if (!confirm('Показать секреты на этом экране? Их увидит любой, кто смотрит в монитор.')) {
        return;
      }
    }
    reveal = !reveal;
    drafts = {};
    await refresh();
  }

  async function onExport() {
    if (!confirm('Скачать полный .env со всеми секретами? Файл нельзя класть в git.')) {
      return;
    }
    busy = true;
    try {
      const dumped = await exportAdminEnv();
      const blob = new Blob([dumped.content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = dumped.filename || '.env';
      a.click();
      URL.revokeObjectURL(url);
      toastOk('Файл скачан — храните его как секрет');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onPickFile(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    const content = await file.text();
    const label = importMode === 'replace' ? 'заменить весь .env' : 'дописать и обновить ключи';
    if (!confirm(`Импорт: ${label}. Продолжить?`)) return;
    busy = true;
    try {
      const res = await importAdminEnv(content, importMode);
      drafts = {};
      toastOk(
        res.restart_needed
          ? `Импорт: ${res.updated.length} ключей. Перезапустите API при смене MySQL/порта.`
          : `Импорт: ${res.updated.length} ключей`,
      );
      await refresh();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }
</script>

{#if !token}
  <div class="login-wrap">
    <main class="surface hero">
      <span class="mark">STK</span>
      <h1 class="display">Настройки</h1>
      <p class="lead muted">Войдите как организатор, чтобы править настройки сервера.</p>
      <form class="form" onsubmit={onLogin}>
        <label class="field">
          Логин
          <input bind:value={username} autocomplete="username" />
        </label>
        <label class="field">
          Пароль
          <input type="password" bind:value={password} autocomplete="current-password" required />
        </label>
        {#if loginError}
          <p class="err" role="alert">{loginError}</p>
        {/if}
        <button type="submit" class="btn btn-primary" disabled={busy}>
          {busy ? 'Входим…' : 'Войти'}
        </button>
      </form>
    </main>
    <ToastHost />
  </div>
{:else}
  <AdminShell
    title="Настройки"
    subtitle="Все настройки стенда. Под каждым именем — что это и где взять значение."
    current="env"
    showLogout
    {loading}
    onlogout={onLogout}
  >
    <p class="hint muted">
      Часть значений (токены, ссылки) подхватывается сразу. Хост MySQL и порт API — после перезапуска
      сервиса.
    </p>
    {#if envPath}
      <p class="path muted">Файл: <code>{envPath}</code></p>
    {/if}

    <div class="toolbar">
      <label class="field search">
        <span class="sr-only">Найти переменную</span>
        <input bind:value={query} placeholder="Найти по имени или по смыслу…" type="search" />
      </label>
      <div class="toolbar-actions">
        <button type="button" class="btn btn-ghost" disabled={busy || loading} onclick={() => refresh()}
          >Обновить</button
        >
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => toggleReveal()}>
          {reveal ? 'Скрыть секреты' : 'Показать секреты'}
        </button>
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => onExport()}
          >Скачать .env</button
        >
        <button type="button" class="btn btn-primary" disabled={busy || dirtyCount === 0} onclick={() => save()}>
          {dirtyCount ? `Сохранить (${dirtyCount})` : 'Сохранить'}
        </button>
      </div>
    </div>

    <div class="import-bar">
      <label class="field">
        Импорт
        <select bind:value={importMode}>
          <option value="merge">Дописать к текущему</option>
          <option value="replace">Заменить файл целиком</option>
        </select>
      </label>
      <button
        type="button"
        class="btn btn-ghost"
        disabled={busy}
        onclick={() => fileInput?.click()}>Выбрать файл</button
      >
      <input
        bind:this={fileInput}
        class="sr-only"
        type="file"
        accept=".env,.txt,text/plain"
        onchange={onPickFile}
      />
    </div>

    {#each groups as [group, rows] (group)}
      <section class="group">
        <h2>{group}</h2>
        <ul>
          {#each rows as item (item.key)}
            <li class="row">
              <label class="field">
                <span class="key">
                  {item.key}
                  {#if item.secret}<span class="tag">секрет</span>{/if}
                  {#if item.restart}<span class="tag dim">нужен перезапуск</span>{/if}
                  {#if !item.set}<span class="tag dim">нет в файле</span>{/if}
                </span>
                {#if item.help}
                  <span class="help">{item.help}</span>
                {/if}
                <input
                  type={item.secret && !reveal ? 'password' : 'text'}
                  value={displayValue(item)}
                  placeholder={item.secret && !reveal ? 'скрыто — введите, чтобы сменить' : ''}
                  spellcheck="false"
                  autocomplete="off"
                  oninput={(e) => onEdit(item, e.currentTarget.value)}
                />
              </label>
            </li>
          {/each}
        </ul>
      </section>
    {/each}

    {#if groups.length === 0}
      <p class="muted">
        {#if query.trim()}
          Нет строк с таким именем.
          <button type="button" class="btn btn-ghost" onclick={() => (query = '')}>Сбросить поиск</button>
        {:else}
          Список настроек пуст.
        {/if}
      </p>
    {/if}
  </AdminShell>
{/if}

<style>
  .login-wrap {
    min-height: 100vh;
    display: grid;
    place-items: center;
    padding: 1.5rem;
  }
  .hero {
    width: min(24rem, 100%);
    padding: 1.75rem 1.5rem 1.5rem;
  }
  .mark {
    display: inline-grid;
    place-items: center;
    width: 2.6rem;
    height: 2.6rem;
    margin: 0 0 0.75rem;
    border-radius: var(--radius);
    background: var(--cta);
    color: var(--cta-text);
    font-weight: 700;
  }
  h1 {
    margin: 0;
    font-size: 1.55rem;
  }
  .lead {
    margin: 0.55rem 0 1.15rem;
    line-height: 1.4;
  }
  .form {
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
  }
  .err {
    margin: 0;
    color: var(--danger);
    font-size: 0.92rem;
  }
  .hint {
    margin: 0 0 0.5rem;
    line-height: 1.4;
  }
  .path {
    margin: 0 0 1rem;
    font-size: 0.82rem;
    word-break: break-all;
  }
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 0.85rem;
  }
  .search {
    flex: 1 1 12rem;
    max-width: 18rem;
    margin: 0;
  }
  .toolbar-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin-left: auto;
  }
  .import-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 0.55rem;
    margin-bottom: 1.25rem;
  }
  .import-bar select {
    min-height: var(--touch, 2.4rem);
    padding: 0.4rem 0.5rem;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--bg);
    color: var(--text);
    font: inherit;
  }
  .group {
    margin-bottom: 1.35rem;
  }
  .group h2 {
    margin: 0 0 0.55rem;
    font-size: 0.92rem;
  }
  .row :global(input) {
    width: 100%;
    min-height: var(--touch, 2.4rem);
    padding: 0.4rem 0.55rem;
    border: 1px solid var(--border);
    border-radius: var(--radius-sm);
    background: var(--bg-input, var(--bg));
    color: var(--text);
    font: inherit;
    font-family: var(--mono, ui-monospace, monospace);
    font-size: 0.88rem;
  }
  .field {
    display: grid;
    gap: 0.3rem;
    font-size: 0.82rem;
    color: var(--text-dim);
  }
  .key {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    font-family: var(--mono, ui-monospace, monospace);
    font-size: 0.82rem;
  }
  .help {
    font-family: inherit;
    font-size: 0.88rem;
    line-height: 1.35;
    color: var(--text);
  }
  .tag {
    font-family: inherit;
    font-size: 0.68rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 0.1rem 0.35rem;
    border-radius: 3px;
    background: var(--warn-muted, rgba(255, 180, 80, 0.15));
    color: var(--warn, #d4a017);
  }
  .tag.dim {
    background: var(--bg-hover);
    color: var(--text-dim);
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    border: 0;
  }
</style>
