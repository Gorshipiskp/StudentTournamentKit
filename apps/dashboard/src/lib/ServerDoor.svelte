<script lang="ts">
  import {
    addMatchJoinExtra,
    addMatchStaff,
    applyMatchJoinList,
    chooseDoorTeams,
    postServerRemove,
    postServerRestore,
    confirmDuelPair,
    getMatchJoinList,
    openTeamDoor,
    selectDuelNumber,
    removeMatchStaff,
    type DoorTeam,
    type JoinListItem,
    type LivePerson,
    type JoinListServer,
    type StaffRow,
  } from './api';
  import { humanApiError, toastErr, toastOk } from './toast';

  let {
    matchId,
    token = undefined,
    editStaff = true,
    reload = 0,
    onlist = undefined,
  }: {
    matchId: string;
    token?: string | null;
    editStaff?: boolean;
    reload?: number;
    onlist?: (items: JoinListItem[]) => void;
  } = $props();

  let items = $state<JoinListItem[]>([]);
  let teams = $state<DoorTeam[]>([]);
  let staff = $state<StaffRow[]>([]);
  let live = $state<LivePerson[]>([]);
  let kicked = $state<string[]>([]);
  let server = $state<JoinListServer | null>(null);
  let source = $state<'bracket' | 'chosen'>('bracket');
  let missing = $state<string[]>([]);
  let duel = $state<number | null>(null);
  let narrow = $state(false);
  let pickA = $state('');
  let pickB = $state('');
  let pairA = $state('');
  let pairB = $state('');
  let extraSteam = $state('');
  let staffSteam = $state('');
  let staffLabel = $state('');
  let error = $state<string | null>(null);
  let busy = $state(false);

  $effect(() => {
    void load(matchId, reload, token);
  });

  function applyBody(data: {
    items: JoinListItem[];
    server?: JoinListServer;
    teams?: DoorTeam[];
    staff?: StaffRow[];
    live?: LivePerson[];
    kicked?: string[];
    door?: {
      source: 'bracket' | 'chosen';
      team_ids: string[];
      missing: string[];
      duel?: number | null;
      narrow?: boolean;
      player_ids?: string[];
    };
  }) {
    items = data.items;
    server = data.server ?? server;
    teams = data.teams ?? teams;
    staff = data.staff ?? staff;
    live = data.live ?? [];
    kicked = data.kicked ?? [];
    source = data.door?.source ?? source;
    missing = data.door?.missing ?? [];
    duel = data.door?.duel ?? null;
    narrow = data.door?.narrow === true;
    if (data.door?.team_ids?.length === 2) {
      pickA = data.door.team_ids[0];
      pickB = data.door.team_ids[1];
    }
    if (data.door?.player_ids?.length === 2) {
      pairA = data.door.player_ids[0];
      pairB = data.door.player_ids[1];
    }
    error = null;
    onlist?.(items);
  }

  async function load(id: string, _tick: number, auth: string | null | undefined) {
    try {
      applyBody(await getMatchJoinList(id, auth));
    } catch {
      items = [];
      error = 'Список не загрузился';
      onlist?.([]);
    }
  }

  function doorNote(data: { ack_status?: string | null; error?: string | null }, back: boolean) {
    if (data.ack_status === 'confirmed') {
      toastOk(back ? 'Снова пускаем' : 'Убран с сервера');
      return;
    }
    if (data.ack_status === 'empty') {
      toastErr('Вычеркнут, но на сервере он останется: больше некого пускать.');
      return;
    }
    toastErr(data.error || 'Сервер список не подтвердил.');
  }

  async function onRemove(steamId: string) {
    busy = true;
    try {
      const data = await postServerRemove(matchId, steamId, token);
      applyBody(data);
      doorNote(data, false);
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onRestore(steamId: string) {
    busy = true;
    try {
      const data = await postServerRestore(matchId, steamId, token);
      applyBody(data);
      doorNote(data, true);
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onStaff() {
    const raw = staffSteam.trim();
    if (!raw) {
      toastErr('Вставьте Steam ID персонала');
      return;
    }
    busy = true;
    try {
      applyBody(await addMatchStaff(matchId, raw, staffLabel.trim() || undefined));
      staffSteam = '';
      staffLabel = '';
      toastOk('Персонал записан. На сервер уйдёт, когда обновите список.');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onRemoveStaff(steamId: string) {
    busy = true;
    try {
      applyBody(await removeMatchStaff(matchId, steamId));
      toastOk('Убрали из персонала. На сервере он ещё есть, пока не обновите список.');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onExtra() {
    const raw = extraSteam.trim();
    if (!raw) {
      toastErr('Вставьте Steam ID или ссылку на профиль');
      return;
    }
    busy = true;
    try {
      applyBody(await addMatchJoinExtra(matchId, raw));
      extraSteam = '';
      toastOk('Гость добавлен. На сервер уйдёт, когда обновите список.');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onChoose() {
    if (!pickA || !pickB || pickA === pickB) {
      toastErr('Нужны две разные команды');
      return;
    }
    busy = true;
    try {
      const data = await chooseDoorTeams(matchId, pickA, pickB, token);
      applyBody(data);
      if (data.ack_status === 'confirmed') toastOk(data.server?.text || 'Список на сервере');
      else if (data.ack_status === 'accepted') toastOk('Отправлено, сервер ещё не подтвердил');
      else if (data.ack_status) toastErr(data.error || 'Сервер не отвечает. Выбор команд сохранён.');
      else toastOk('Команды запомнены. На сервер уйдёт при запуске или по кнопке обновить.');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  const players = $derived(items.filter((person) => person.role === 'player'));

  function playersOf(teamId: string) {
    return players.filter((person) => person.team_id === teamId);
  }

  async function onDuel(number: number) {
    busy = true;
    try {
      applyBody(await selectDuelNumber(matchId, number, token));
      toastOk(`Пишем в дуэль ${number}. Дверь пока на команды.`);
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onPair() {
    if (!pairA || !pairB || pairA === pairB) {
      toastErr('Нужен один игрок от каждой команды');
      return;
    }
    busy = true;
    try {
      const data = await confirmDuelPair(matchId, pairA, pairB, token);
      applyBody(data);
      if (data.ack_status === 'confirmed') toastOk('На сервер пускаем только эту пару и персонал');
      else if (data.ack_status) toastErr(data.error || 'Сервер не ответил. Пара запомнена.');
      else toastOk('Пара запомнена. На сервер уйдёт, когда он будет запущен.');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onOpenTeams() {
    busy = true;
    try {
      const data = await openTeamDoor(matchId, token);
      applyBody(data);
      if (data.ack_status === 'confirmed') toastOk('Снова пускаем обе команды');
      else if (data.ack_status) toastErr(data.error || 'Сервер не ответил. Пара на месте.');
      else toastOk('Дверь снова на обе команды');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }

  async function onApply() {
    busy = true;
    try {
      const res = await applyMatchJoinList(matchId, token);
      if (res.server) server = res.server;
      if (res.ack_status === 'confirmed') toastOk(res.server?.text || `На сервере ${res.count} человек`);
      else if (res.ack_status === 'accepted') toastOk('Отправлено, сервер ещё не подтвердил');
      else toastErr(res.error || 'Сервер не отвечает');
    } catch (e) {
      toastErr(humanApiError(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }
</script>

<div class="door">
  <p class="hint muted">
    {#if source === 'chosen'}
      Пускаем выбранные команды, персонал и гостей этого матча. Тренер сам не проходит.
    {:else}
      Команды ещё не выбраны — пускаем тех, кто стоит в сетке, плюс персонал и гости.
    {/if}
  </p>
  {#if missing.length}
    <p class="warn">Одна из команд пропала из турнира. Выберите пару заново.</p>
  {/if}
  {#if error}
    <p class="hint muted">{error}</p>
  {:else if items.length === 0}
    <p class="hint muted">В списке пока никого.</p>
  {:else}
    <ul>
      {#each items as person (person.player_id)}
        <li>
          <span class="nick">{person.nickname}</span>
          {#if person.team_name}<span class="muted">{person.team_name}</span>{/if}
          {#if person.allowed}
            <span class="badge badge-live">пустят</span>
          {:else}
            <span class="badge deny">{person.reason || 'не пустим'}</span>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}

  <div class="row">
    <label>
      Команда слева
      <select bind:value={pickA} disabled={busy}>
        <option value="">Выберите</option>
        {#each teams as team (team.id)}
          <option value={team.id}>{team.name}</option>
        {/each}
      </select>
    </label>
    <label>
      Команда справа
      <select bind:value={pickB} disabled={busy}>
        <option value="">Выберите</option>
        {#each teams as team (team.id)}
          <option value={team.id}>{team.name}</option>
        {/each}
      </select>
    </label>
    <button type="button" class="btn btn-primary" disabled={busy} onclick={onChoose}>
      Пускать эти команды
    </button>
  </div>

  <p class="hint muted">
    {#if duel}
      Сейчас пишем в дуэль {duel}.
    {:else}
      Номер дуэли не выбран. Раунды никуда не пишутся.
    {/if}
    {#if narrow}
      Дверь узкая: только названная пара, персонал и гости не из этих команд.
    {/if}
  </p>
  <div class="row">
    {#each [1, 2, 3] as number (number)}
      <button
        type="button"
        class="btn"
        class:btn-primary={duel === number}
        disabled={busy}
        onclick={() => onDuel(number)}
      >
        {number === 1 ? 'Первая дуэль' : number === 2 ? 'Вторая дуэль' : 'Третья дуэль'}
      </button>
    {/each}
  </div>
  <div class="row">
    <label>
      Игрок слева
      <select bind:value={pairA} disabled={busy}>
        <option value="">Выберите</option>
        {#each playersOf(pickA) as person (person.player_id)}
          <option value={person.player_id}>{person.nickname}</option>
        {/each}
      </select>
    </label>
    <label>
      Игрок справа
      <select bind:value={pairB} disabled={busy}>
        <option value="">Выберите</option>
        {#each playersOf(pickB) as person (person.player_id)}
          <option value={person.player_id}>{person.nickname}</option>
        {/each}
      </select>
    </label>
    <button type="button" class="btn btn-primary" disabled={busy} onclick={onPair}>Пускать этих двоих</button>
    <button type="button" class="btn btn-ghost" disabled={busy || !narrow} onclick={onOpenTeams}>
      Открыть команды
    </button>
  </div>

  <section class="live" aria-label="Кто на сервере">
    <h3>Кто на сервере</h3>
    {#if live.length === 0}
      <p class="hint muted">На сторонах сейчас никого с номером Steam. Бота и трансляцию убрать нельзя.</p>
    {:else}
      <ul>
        {#each live as person (person.steam_id)}
          <li>
            <span class="nick">{person.name}</span>
            <button
              type="button"
              class="btn btn-ghost"
              disabled={busy || person.kicked}
              onclick={() => onRemove(person.steam_id)}
            >
              Убрать с сервера
            </button>
          </li>
        {/each}
      </ul>
    {/if}
    {#if kicked.length}
      <p class="hint muted">Вычеркнуты только с этого матча. В команде и в персонале они остаются.</p>
      <ul>
        {#each kicked as sid (sid)}
          <li>
            <span class="muted">{sid}</span>
            <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => onRestore(sid)}>
              Вернуть
            </button>
          </li>
        {/each}
      </ul>
    {/if}
  </section>

  {#if editStaff}
    <div class="row">
      <label>
        Персонал
        <input bind:value={staffSteam} placeholder="SteamID64 или ссылка /profiles/…" />
      </label>
      <label>
        Кто это
        <input bind:value={staffLabel} placeholder="админ, судья…" />
      </label>
      <button type="button" class="btn btn-ghost" disabled={busy} onclick={onStaff}>Добавить в персонал</button>
    </div>
    {#if staff.length}
      <ul>
        {#each staff as row (row.steam_id)}
          <li>
            <span class="nick">{row.label}</span>
            <span class="muted">{row.steam_id}</span>
            <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => onRemoveStaff(row.steam_id)}>
              Убрать
            </button>
          </li>
        {/each}
      </ul>
    {/if}
    <div class="row">
      <label>
        Гость этого матча
        <input bind:value={extraSteam} placeholder="SteamID64 или ссылка /profiles/…" />
      </label>
      <button type="button" class="btn btn-ghost" disabled={busy} onclick={onExtra}>Добавить гостя</button>
    </div>
  {/if}

  <button type="button" class="btn btn-primary" disabled={busy} onclick={onApply}>Обновить на сервере</button>
  <p class="status" class:ok={server?.kind === 'ok'} class:bad={server?.kind === 'error'} role="status">
    {server?.text ?? 'На сервер ещё не отправляли'}
    {#if server?.kind === 'error' && server.error}<span class="muted"> {server.error}</span>{/if}
  </p>
</div>

<style>
  .hint,
  .warn,
  .status {
    margin: 0.35rem 0;
  }
  .warn,
  .bad {
    color: var(--danger, #c0392b);
  }
  .ok {
    color: var(--ok, #1e7a46);
  }
  ul {
    list-style: none;
    margin: 0.4rem 0;
    padding: 0;
  }
  li,
  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem 0.7rem;
    align-items: end;
    padding: 0.35rem 0;
  }
  label {
    display: flex;
    flex-direction: column;
    gap: 0.2rem;
    font-size: 0.85rem;
  }
  input,
  select {
    min-width: 14rem;
    min-height: 2.2rem;
  }
  .nick {
    font-weight: 650;
  }
  .muted {
    color: var(--text-muted);
  }
  .deny {
    background: transparent;
  }
</style>
