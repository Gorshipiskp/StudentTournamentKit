<script lang="ts">
  import { onMount } from 'svelte';
  import {
    createPlayer,
    createTeam,
    deletePlayer,
    deletePlayerAvatar,
    deleteTeam,
    getOrganizerToken,
    getTournament,
    listTeams,
    patchPlayer,
    patchTeam,
    pullPlayerSteamAvatar,
    setOrganizerToken,
    uploadPlayerAvatar,
    type PlayerPublic,
    type TeamPublic,
    type TournamentPublic,
  } from './api';
  import AdminShell from './AdminShell.svelte';
  import AdminStepper from './AdminStepper.svelte';
  import ConfirmDialog from './ConfirmDialog.svelte';
  import { humanApiError, toastErr, toastOk } from './toast';

  let { tournamentId }: { tournamentId: string } = $props();

  let tournament = $state<TournamentPublic | null>(null);
  let teams = $state<TeamPublic[]>([]);
  let busy = $state(false);
  let loading = $state(true);

  let newTeamName = $state('');
  let newTeamTag = $state('');
  let playerDraft = $state<Record<string, string>>({});
  let playerSteamDraft = $state<Record<string, string>>({});
  let steamEdit = $state<Record<string, string>>({});
  let editingId = $state<string | null>(null);
  let editName = $state('');
  let teamNameInput = $state<HTMLInputElement | null>(null);
  let avatarInput = $state<HTMLInputElement | null>(null);
  let avatarPlayerId = $state<string | null>(null);
  let brokenAvatars = $state<Record<string, boolean>>({});

  let confirmOpen = $state(false);
  let confirmTitle = $state('');
  let confirmBody = $state('');
  let confirmAction = $state<(() => Promise<void>) | null>(null);

  const need = 4;
  let progress = $derived(Math.min(100, Math.round((teams.length / need) * 100)));
  let readyForBracket = $derived(teams.length >= need);
  let emptyRosters = $derived(teams.filter((t) => t.players.length === 0).length);
  let missingSteam = $derived(
    teams.reduce((n, t) => n + t.players.filter((p) => !p.steam_id).length, 0),
  );
  let nextHint = $derived.by(() => {
    if (teams.length === 0) {
      return 'Сначала добавьте команду формой ниже. Для сетки нужно 4 команды.';
    }
    if (!readyForBracket) {
      const left = need - teams.length;
      return left === 1
        ? 'Ещё одна команда — потом можно собрать сетку.'
        : `Ещё ${left} команды — потом можно собрать сетку.`;
    }
    if (emptyRosters > 0) {
      return emptyRosters === 1
        ? 'Сетка уже доступна. У одной команды нет игроков — добавьте ники.'
        : `Сетка уже доступна. У ${emptyRosters} команд нет игроков — добавьте ники.`;
    }
    if (missingSteam > 0) {
      return `Дальше — сетка. У ${missingSteam} игрок(ов) нет Steam: на живой сервер их не пустят.`;
    }
    return 'Команд достаточно. Дальше — сетка (кнопка внизу). Оформление эфира можно сделать позже.';
  });

  onMount(() => {
    if (!getOrganizerToken()) {
      window.location.href = '/admin';
      return;
    }
    void reload();
  });

  async function reload() {
    try {
      tournament = await getTournament(tournamentId);
      const res = await listTeams(tournamentId);
      teams = res.items;
      brokenAvatars = {};
    } catch (e) {
      const text = e instanceof Error ? e.message : String(e);
      if (text.startsWith('401')) {
        setOrganizerToken(null);
        window.location.href = '/admin';
        return;
      }
      toastErr(humanApiError(text));
    } finally {
      loading = false;
    }
  }

  async function onAddTeam(e: Event) {
    e.preventDefault();
    busy = true;
    try {
      await createTeam(tournamentId, {
        name: newTeamName.trim(),
        tag: newTeamTag.trim(),
      });
      newTeamName = '';
      newTeamTag = '';
      toastOk('Команда добавлена');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  function startRename(team: TeamPublic) {
    editingId = team.id;
    editName = team.name;
  }

  async function saveRename(team: TeamPublic) {
    const name = editName.trim();
    if (!name || name === team.name) {
      editingId = null;
      return;
    }
    busy = true;
    try {
      await patchTeam(tournamentId, team.id, { name });
      editingId = null;
      toastOk('Название обновлено');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  function askDeleteTeam(team: TeamPublic) {
    confirmTitle = 'Удалить команду?';
    confirmBody = `«${team.name}» и все игроки будут удалены.`;
    confirmAction = async () => {
      busy = true;
      try {
        await deleteTeam(tournamentId, team.id);
        toastOk(`Удалена: ${team.name}`);
        await reload();
      } catch (err) {
        toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
      } finally {
        busy = false;
        confirmOpen = false;
      }
    };
    confirmOpen = true;
  }

  async function onAddPlayer(team: TeamPublic) {
    const nick = (playerDraft[team.id] || '').trim();
    if (!nick) return;
    const steam = (playerSteamDraft[team.id] || '').trim();
    busy = true;
    try {
      await createPlayer(tournamentId, team.id, {
        nickname: nick,
        steam_id: steam || null,
      });
      playerDraft = { ...playerDraft, [team.id]: '' };
      playerSteamDraft = { ...playerSteamDraft, [team.id]: '' };
      toastOk('Игрок добавлен');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  function steamField(player: PlayerPublic): string {
    return steamEdit[player.id] ?? player.steam_id ?? '';
  }

  async function onSaveSteam(team: TeamPublic, player: PlayerPublic) {
    const value = steamField(player).trim();
    if (value === (player.steam_id || '')) return;
    busy = true;
    try {
      await patchPlayer(tournamentId, team.id, player.id, { steam_id: value });
      const next = { ...steamEdit };
      delete next[player.id];
      steamEdit = next;
      toastOk(value ? 'Steam сохранён' : 'Steam снят');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  function playerAvatarSrc(player: PlayerPublic): string {
    if (player.avatar_url) return player.avatar_url;
    const v = player.avatar_version || 'stub';
    return `/api/v1/players/${encodeURIComponent(player.id)}/avatar?v=${encodeURIComponent(v)}`;
  }

  function nickInitial(nick: string): string {
    const t = nick.trim();
    return t ? t[0].toUpperCase() : '?';
  }

  function avatarCaption(player: PlayerPublic): string {
    if (player.avatar_source === 'upload' || player.has_own_avatar) return 'своё фото';
    if (player.avatar_source === 'steam' || player.has_steam_avatar) return 'из Steam';
    return 'нет фото';
  }

  function markAvatarBroken(playerId: string) {
    if (brokenAvatars[playerId]) return;
    brokenAvatars = { ...brokenAvatars, [playerId]: true };
  }

  function pickAvatar(player: PlayerPublic) {
    avatarPlayerId = player.id;
    avatarInput?.click();
  }

  async function onAvatarFile(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    const pid = avatarPlayerId;
    input.value = '';
    avatarPlayerId = null;
    if (!file || !pid) return;
    busy = true;
    try {
      await uploadPlayerAvatar(pid, file);
      toastOk('Фото загружено');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  async function onRemoveAvatar(player: PlayerPublic) {
    busy = true;
    try {
      await deletePlayerAvatar(player.id);
      toastOk('Фото убрано');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  async function onPullSteam(player: PlayerPublic) {
    busy = true;
    try {
      await pullPlayerSteamAvatar(player.id);
      toastOk(player.has_own_avatar ? 'Аватар Steam сохранён, своё фото остаётся сверху' : 'Аватар из Steam');
      await reload();
    } catch (err) {
      toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
    } finally {
      busy = false;
    }
  }

  function askDeletePlayer(team: TeamPublic, playerId: string, nick: string) {
    confirmTitle = 'Удалить игрока?';
    confirmBody = `Убрать «${nick}» из команды «${team.name}»?`;
    confirmAction = async () => {
      busy = true;
      try {
        await deletePlayer(tournamentId, team.id, playerId);
        toastOk('Игрок удалён');
        await reload();
      } catch (err) {
        toastErr(humanApiError(err instanceof Error ? err.message : String(err)));
      } finally {
        busy = false;
        confirmOpen = false;
      }
    };
    confirmOpen = true;
  }
</script>

<AdminShell
  title="Команды"
  subtitle={`${teams.length} из ${need} команд для сетки`}
  tournamentName={tournament?.name ?? null}
  {tournamentId}
  current="teams"
  {loading}
  hint={nextHint}
>
  {#snippet footer()}
    {#if readyForBracket}
      <a class="btn btn-primary" href={`/admin/tournaments/${encodeURIComponent(tournamentId)}/bracket`}
        >Дальше: сетка</a
      >
    {:else}
      <span class="muted">Ещё {need - teams.length} до сетки</span>
    {/if}
    <a class="btn btn-ghost" href={`/admin/tournaments/${encodeURIComponent(tournamentId)}/branding`}
      >Оформление</a
    >
  {/snippet}

  <AdminStepper {tournamentId} current="teams" tournamentName={tournament?.name ?? null} />

  <div class="prog" class:ready={readyForBracket} role="progressbar" aria-valuenow={progress} aria-valuemin={0} aria-valuemax={100}>
    <span style={`width: ${progress}%`}></span>
  </div>

  <section class="surface">
    <h2 class="display">Добавить команду</h2>
    <form class="form row" onsubmit={onAddTeam}>
      <label class="field grow">
        Название
        <input bind:this={teamNameInput} bind:value={newTeamName} placeholder="Alpha" required />
      </label>
      <label class="field">
        Тег
        <input bind:value={newTeamTag} placeholder="ALP" maxlength="16" />
      </label>
      <button type="submit" class="btn btn-primary" disabled={busy}>
        {busy ? 'Добавляем…' : 'Добавить'}
      </button>
    </form>
  </section>

  {#each teams as team (team.id)}
    <section class="surface team">
      <div class="team-head">
        {#if editingId === team.id}
          <form
            class="rename"
            onsubmit={(e) => {
              e.preventDefault();
              void saveRename(team);
            }}
          >
            <label class="field grow">
              Новое название
              <input bind:value={editName} required />
            </label>
            <button type="submit" class="btn btn-primary" disabled={busy}>Сохранить</button>
            <button type="button" class="btn btn-ghost" onclick={() => (editingId = null)}
              >Отмена</button
            >
          </form>
        {:else}
          <div>
            <h2>
              {team.name}{#if team.tag}
                <span class="tag muted">[{team.tag}]</span>{/if}
            </h2>
            <span class="muted">{team.players.length} игрок(ов)</span>
          </div>
          <div class="actions">
            <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => startRename(team)}
              >Переименовать</button
            >
            <button
              type="button"
              class="btn btn-danger"
              disabled={busy}
              onclick={() => askDeleteTeam(team)}>Удалить</button
            >
          </div>
        {/if}
      </div>

      <ul class="players">
        {#each team.players as p (p.id)}
          <li>
            <div class="player-face">
              {#if brokenAvatars[p.id]}
                <span class="avatar avatar-stub" aria-hidden="true">{nickInitial(p.nickname)}</span>
              {:else}
                <img
                  class="avatar"
                  src={playerAvatarSrc(p)}
                  alt=""
                  onerror={() => markAvatarBroken(p.id)}
                />
              {/if}
              <span class="avatar-cap">{avatarCaption(p)}</span>
            </div>
            <div class="player-meta">
              <div class="player-name">
                <span>{p.nickname}{#if p.is_coach} <em class="muted">(тренер)</em>{/if}</span>
                {#if p.steam_id}
                  <span class="badge badge-live">есть Steam</span>
                {:else}
                  <span class="badge badge-draft">нет Steam</span>
                {/if}
              </div>
              {#if p.steam_id}
                <code class="steam-id">{p.steam_id}</code>
              {:else}
                <span class="muted steam-hint">без Steam на живой сервер не пустят</span>
              {/if}
              <div class="photo-actions">
                <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => pickAvatar(p)}
                  >Загрузить фото</button
                >
                {#if p.has_own_avatar}
                  <button
                    type="button"
                    class="btn btn-ghost"
                    disabled={busy}
                    onclick={() => void onRemoveAvatar(p)}>Убрать фото</button
                  >
                {/if}
                {#if p.steam_id}
                  <button
                    type="button"
                    class="btn btn-ghost"
                    disabled={busy}
                    onclick={() => void onPullSteam(p)}>Фото из Steam</button
                  >
                {/if}
              </div>
              <form
                class="form row steam-row"
                onsubmit={(e) => {
                  e.preventDefault();
                  void onSaveSteam(team, p);
                }}
              >
                <label class="field grow">
                  Steam
                  <input
                    value={steamField(p)}
                    oninput={(e) => {
                      steamEdit = {
                        ...steamEdit,
                        [p.id]: (e.currentTarget as HTMLInputElement).value,
                      };
                    }}
                    placeholder="ID64 или ссылка на профиль"
                    autocomplete="off"
                  />
                </label>
                <button type="submit" class="btn btn-ghost" disabled={busy}>Сохранить</button>
              </form>
            </div>
            <button
              type="button"
              class="btn btn-ghost"
              disabled={busy}
              onclick={() => askDeletePlayer(team, p.id, p.nickname)}>Убрать</button
            >
          </li>
        {:else}
          <li class="empty muted">Пока нет игроков — впишите ник в поля ниже</li>
        {/each}
      </ul>

      <form
        class="form row"
        onsubmit={(e) => {
          e.preventDefault();
          void onAddPlayer(team);
        }}
      >
        <label class="field grow">
          Ник игрока
          <input
            value={playerDraft[team.id] || ''}
            oninput={(e) => {
              playerDraft = {
                ...playerDraft,
                [team.id]: (e.currentTarget as HTMLInputElement).value,
              };
            }}
            placeholder="nickname"
          />
        </label>
        <label class="field grow">
          Steam
          <input
            value={playerSteamDraft[team.id] || ''}
            oninput={(e) => {
              playerSteamDraft = {
                ...playerSteamDraft,
                [team.id]: (e.currentTarget as HTMLInputElement).value,
              };
            }}
            placeholder="ID64 или ссылка на профиль"
            autocomplete="off"
          />
        </label>
        <button type="submit" class="btn btn-primary" disabled={busy}>Добавить игрока</button>
      </form>
    </section>
  {:else}
    <p class="empty muted">Добавьте первую команду формой выше — без команд сетки не будет.</p>
  {/each}

  <ConfirmDialog
    open={confirmOpen}
    title={confirmTitle}
    body={confirmBody}
    oncancel={() => {
      confirmOpen = false;
      confirmAction = null;
    }}
    onconfirm={() => {
      void confirmAction?.();
    }}
  />
</AdminShell>

<input
  bind:this={avatarInput}
  class="file-hidden"
  type="file"
  accept="image/png,image/jpeg,image/webp"
  onchange={onAvatarFile}
/>

<style>
  .prog {
    height: 6px;
    border-radius: 999px;
    background: var(--bg-input);
    overflow: hidden;
    margin-bottom: 1rem;
    border: 1px solid var(--border);
  }
  .prog.ready {
    border-color: color-mix(in srgb, var(--ok) 40%, var(--border));
  }
  .prog span {
    display: block;
    height: 100%;
    background: var(--accent);
    border-radius: inherit;
    transition: width 0.25s ease;
  }
  .empty {
    margin: 0.75rem 0 0;
  }
  h2 {
    margin: 0 0 0.75rem;
    font-size: 1.15rem;
  }
  .team h2 {
    margin: 0;
  }
  .form {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
  }
  .form.row {
    flex-direction: row;
    flex-wrap: wrap;
    align-items: flex-end;
  }
  .grow {
    flex: 1 1 12rem;
  }
  .team {
    margin-top: 0.85rem;
  }
  .team-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 0.75rem;
  }
  .actions,
  .rename {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    align-items: flex-end;
  }
  .rename {
    width: 100%;
  }
  .tag {
    font-weight: 500;
  }
  .players {
    list-style: none;
    margin: 0 0 0.85rem;
    padding: 0;
  }
  .players li {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 0.5rem;
    padding: 0.65rem 0;
    border-top: 1px solid var(--border);
    min-height: var(--touch);
  }
  .players .empty {
    border-top: none;
  }
  .player-face {
    flex: 0 0 auto;
    padding-top: 0.1rem;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.25rem;
    width: 56px;
  }
  .avatar {
    display: block;
    width: 56px;
    height: 56px;
    object-fit: cover;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--bg-input);
  }
  .avatar-stub {
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-display, inherit);
    font-weight: 600;
    font-size: 1.25rem;
    color: var(--text-muted);
    background: var(--bg-input);
  }
  .avatar-cap {
    font-size: 0.68rem;
    line-height: 1.2;
    text-align: center;
    color: var(--text-muted);
  }
  .player-meta {
    flex: 1 1 14rem;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
  }
  .player-name {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }
  .photo-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }
  .file-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
  }
  .steam-id {
    font-size: 0.82rem;
    color: var(--text-muted);
  }
  .steam-hint {
    font-size: 0.82rem;
  }
  .steam-row {
    margin-top: 0.15rem;
  }
  em {
    font-style: normal;
    font-size: 0.85rem;
  }
</style>
