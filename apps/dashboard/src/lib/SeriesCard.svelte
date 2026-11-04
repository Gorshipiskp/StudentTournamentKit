<script lang="ts">
  import { onMount } from 'svelte';
  import {
    getMatch,
    getOrganizerToken,
    listTeams,
    postSeries,
    type PlayerPublic,
    type SeriesPublic,
    type TeamPublic,
  } from './api';
  import { humanApiError, toastErr, toastOk } from './toast';

  let {
    matchId,
    token = undefined,
    rollbackOnly = false,
  }: { matchId: string; token?: string | null; rollbackOnly?: boolean } = $props();

  const WINDOWS_7: Record<number, [number, number][]> = {
    1: [
      [3, 3],
      [6, 2],
      [7, 1],
    ],
    2: [
      [3, 3],
      [6, 2],
    ],
    3: [
      [3, 2],
      [6, 2],
    ],
  };
  const WINDOWS_8: Record<number, [number, number][]> = {
    1: [
      [3, 2],
      [6, 3],
      [7, 2],
    ],
    2: [
      [3, 2],
      [6, 2],
      [7, 2],
    ],
    3: [
      [3, 2],
      [6, 2],
      [7, 1],
    ],
  };
  const EMPTY_MAPS = Array.from({ length: 8 }, () => '').join('\n');

  const REASONS: Record<string, string> = {
    bans_due: 'Сначала баны этого окна.',
    ban_count: 'Столько карт банить нельзя.',
    banner: 'Банит победитель окна.',
    rounds: 'Семь раундов ещё не сыграны.',
    rounds_full: 'В этой дуэли уже семь раундов.',
    history: 'Пометка раунда — CT или T, без пропусков.',
    start_refused: 'Старт не прошёл.',
    counting: 'Счёт идёт сам. Поправьте ленту или отмените последний раунд.',
    spec: 'Не вышло перевести в наблюдатели.',
    pair: 'Сначала назовите пару.',
    extras: 'Лишних на сторонах нет.',
    map_started: 'Карта уже началась. Дальше только пауза судьи.',
    series_version: 'Пульт устарел. Обновите и нажмите ещё раз.',
    duel_slot: 'Сначала выберите номер дуэли.',
    duel_order: 'Этот номер дуэли сейчас нельзя открыть.',
    door: 'Сервер не подтвердил список команд.',
    phase: 'Сейчас это действие нельзя.',
    map_name: 'Имя карты — латиница, цифры и подчёркивание.',
    workshop: 'Номер мастерской — только цифры, и у каждой карты свой.',
    map_count: 'Нужны восемь разных карт, и одна должна остаться.',
    side: 'Сначала назовите сторону.',
    series: 'Сначала назовите восемь карт.',
    player: 'Нужны имена обоих игроков.',
  };

  let series = $state<SeriesPublic | null>(null);
  let extraNames = $state<string[]>([]);
  let history = $state<string[]>([]);
  let historyFor = $state<number | null>(null);
  let tournamentId = $state<string | null>(null);
  let teams = $state<TeamPublic[]>([]);
  let mapsText = $state(EMPTY_MAPS);
  let nameA = $state('');
  let nameB = $state('');
  let pickA = $state('');
  let pickB = $state('');
  let bans = $state<string[]>([]);
  let busy = $state(false);
  let err = $state<string | null>(null);
  let alive = true;

  const due = $derived(series ? windowDue(series) : null);
  const pool = $derived(series ? series.maps.filter((row) => row.state === 'pool') : []);
  const score = $derived(tally(series));

  function tally(current: SeriesPublic | null): { a: number; b: number } {
    const rounds = current?.rounds ?? [];
    const a = rounds.filter((row) => row.winner === 'a').length;
    return { a, b: rounds.length - a };
  }

  function windowDue(current: SeriesPublic): { end: number; count: number; by: 'a' | 'b' } | null {
    const table =
      current.maps.length === 7 ? WINDOWS_7 : current.maps.length === 8 ? WINDOWS_8 : null;
    if (!table) return null;
    const rows = table[current.duel] ?? [];
    let previous = 0;
    for (const [end, count] of rows) {
      const start = previous + 1;
      previous = end;
      if (current.rounds.length < end) break;
      if (current.bans.some((ban) => ban.duel === current.duel && ban.end === end)) continue;
      const chunk = current.rounds.filter((row) => row.n >= start && row.n <= end);
      const a = chunk.filter((row) => row.winner === 'a').length;
      return { end, count, by: a >= chunk.length - a ? 'a' : 'b' };
    }
    return null;
  }

  function authToken(): string | null {
    return token === undefined ? getOrganizerToken() : token;
  }

  function explain(error: unknown): string {
    const raw = error instanceof Error ? error.message : 'Ошибка';
    const code = raw.split(':').pop()?.trim() ?? raw;
    return REASONS[code] ?? humanApiError(raw);
  }

  async function load(force = false) {
    try {
      const match = await getMatch(matchId);
      if (!alive || (busy && !force)) return;
      series = match.series ?? null;
      extraNames = match.extra_names ?? [];
      tournamentId = match.tournament_id ?? null;
      err = null;
    } catch (error) {
      if (!alive) return;
      err = explain(error);
    }
  }

  async function loadTeams(id: string) {
    try {
      const listed = await listTeams(id);
      if (!alive) return;
      teams = listed.items;
    } catch {
      teams = [];
    }
  }

  onMount(() => {
    alive = true;
    void load();
    const timer = window.setInterval(() => void load(), 4000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  });

  $effect(() => {
    const id = tournamentId;
    if (!id || rollbackOnly) return;
    void loadTeams(id);
  });

  function playersOf(side: 'a' | 'b'): PlayerPublic[] {
    const index = side === 'a' ? 0 : 1;
    return (teams[index]?.players ?? []).filter((player) => !player.is_coach);
  }

  async function act(action: string, extra: Record<string, unknown> = {}) {
    if (busy) return;
    busy = true;
    err = null;
    try {
      const result = await postSeries(
        matchId,
        {
          action,
          action_id: crypto.randomUUID(),
          expected_version: series?.version,
          ...extra,
        },
        authToken(),
      );
      series = result.match.series ?? null;
      tournamentId = result.match.tournament_id ?? tournamentId;
      bans = [];
      if (action === 'show_map') {
        if (result.load && result.load.queued === false) {
          toastErr('Сервер смену не подтвердил. Карта на нём не открылась.');
        } else {
          toastOk('Сервер принял смену. Когда карта откроется, игра сама встанет. Раунд не начинать, пока она качается.');
        }
      } else if (action === 'start' && result.load && result.load.queued === false) {
        toastOk('Серия начата. Сервер карту сам не сменил — включите её у сервера.');
      } else {
        toastOk(result.duplicate ? 'Уже засчитано' : 'Записано');
      }
    } catch (error) {
      err = explain(error);
      toastErr(err);
      await load(true);
    } finally {
      busy = false;
    }
  }

  function openSeries() {
    const maps = mapsText
      .split(/\n+/)
      .flatMap((line) => line.split(','))
      .map((line) => line.trim().toLowerCase())
      .filter(Boolean);
    void act('open', { maps, expected_version: series?.version ?? null });
  }

  $effect(() => {
    const version = series?.version ?? null;
    const rounds = series?.rounds ?? [];
    if (version === historyFor) return;
    historyFor = version;
    history = rounds.map((row) => (row.side === 'ct' || row.side === 't' ? row.side : ''));
  });

  const historyReady = $derived(history.every((mark) => mark === 'ct' || mark === 't'));

  function savePlayers() {
    const left = playersOf('a').find((player) => player.id === pickA);
    const right = playersOf('b').find((player) => player.id === pickB);
    void act('players', {
      player_a_name: left?.nickname || nameA,
      player_a_id: left?.id || null,
      player_a_steam: left?.steam_id || null,
      player_b_name: right?.nickname || nameB,
      player_b_id: right?.id || null,
      player_b_steam: right?.steam_id || null,
    });
  }

  function cycleMark(index: number) {
    const mark = history[index] === 'ct' ? 't' : 'ct';
    history = history.map((item, at) => (at === index ? mark : item));
  }

  function toggleBan(name: string) {
    bans = bans.includes(name) ? bans.filter((item) => item !== name) : [...bans, name];
  }
</script>

<section class="series" aria-label="Серия дуэлей">
  <h3>Серия дуэлей</h3>
  {#if err}
    <p class="problem" role="alert">{err}</p>
  {/if}

  {#if !series}
    {#if rollbackOnly}
      <p class="hint">Серии ещё нет.</p>
    {:else}
      <p class="hint">
        Восемь строк. В строке короткое имя и номер мастерской. Без номера это обычная карта.
      </p>
      <textarea bind:value={mapsText} rows="8" placeholder="aim_map 123456789012345"></textarea>
      <button type="button" class="btn btn-primary" disabled={busy} onclick={openSeries}>
        Начать серию
      </button>
    {/if}
  {:else}
    {#if !rollbackOnly && series.pending && series.phase === 'duel'}
      {#if series.counting}
        <p class="hint">Этот раунд сам не засчитан: на CT не та пара или матч на паузе.</p>
      {:else}
        <p class="hint">Сервер видит раунд. Засчитайте его или пропустите. Сам он карту не банит.</p>
      {/if}
      <div class="row">
        {#if !series.counting}
          <button
            type="button"
            class="btn btn-primary"
            disabled={busy || !!due || series.rounds.length >= 7}
            onclick={() => act('round', { winner: 'a' })}
          >
            Засчитать левым
          </button>
          <button
            type="button"
            class="btn btn-primary"
            disabled={busy || !!due || series.rounds.length >= 7}
            onclick={() => act('round', { winner: 'b' })}
          >
            Засчитать правым
          </button>
        {/if}
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('skip')}>
          Пропустить
        </button>
      </div>
    {/if}
    <p class="scoreline">
      Дуэль {series.duel}
      <strong>{score.a}:{score.b}</strong>
      {#if series.phase === 'deathmatch'}· разогрев
      {:else if series.phase === 'map'}· карта
      {:else if series.phase === 'interview'}· интервью
      {/if}
    </p>
    <ul class="maps">
      {#each series.maps as row (row.name)}
        <li class={row.state}>
          {row.name.replace(/^de_/, '')}
          {#if row.workshop_id}
            <span class="workshop">{row.workshop_id}</span>
          {/if}
          {#if !rollbackOnly}
            <button
              type="button"
              class="btn btn-ghost"
              disabled={busy}
              onclick={() => act('show_map', { maps: [row.name] })}
            >
              Показать на сервере
            </button>
          {/if}
        </li>
      {/each}
    </ul>
    {#if series.maps.some((row) => row.workshop_id)}
      <p class="hint">Номер мастерской сервер отдаёт игрокам при заходе. Пока карта качается, раунд не начинать.</p>
    {/if}

    {#if !rollbackOnly && (series.phase === 'duel' || series.phase === 'deathmatch')}
      <div class="names">
        <label>
          Левый
          {#if playersOf('a').length}
            <select bind:value={pickA}>
              <option value="">Имя вручную</option>
              {#each playersOf('a') as player (player.id)}
                <option value={player.id}>{player.nickname}</option>
              {/each}
            </select>
          {/if}
          {#if !pickA}
            <input bind:value={nameA} placeholder="Ник" />
          {/if}
        </label>
        <label>
          Правый
          {#if playersOf('b').length}
            <select bind:value={pickB}>
              <option value="">Имя вручную</option>
              {#each playersOf('b') as player (player.id)}
                <option value={player.id}>{player.nickname}</option>
              {/each}
            </select>
          {/if}
          {#if !pickB}
            <input bind:value={nameB} placeholder="Ник" />
          {/if}
        </label>
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={savePlayers}>
          Записать игроков
        </button>
      </div>
      <p class="hint">
        {#if series.counting}
          Пара запомнена. Левый начал за CT, правый за T.
        {:else}
          Сначала назовите номер и двух игроков. Старт сам дверь не сужает: он только проверяет, что на сторонах уже эта пара.
        {/if}
      </p>
      <button type="button" class="btn" disabled={busy} onclick={() => act('arm')}>Старт дуэли</button>
      {#if series.players.a?.steam_id && series.players.b?.steam_id && extraNames.length && series.rounds.length < 7}
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('bench')}>
          Убрать лишних в наблюдатели ({extraNames.join(', ')})
        </button>
      {/if}
      {#if series.counting && series.rounds.length >= 7}
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('bench')}>
          В наблюдатели
        </button>
      {/if}
      <p class="hint">История раундов. Левый всё время за CT, правый за T.</p>
      <div class="row">
        {#each history as mark, index (`cell-${index}`)}
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => cycleMark(index)}>
            {index + 1}. {mark === 'ct' ? 'CT' : mark === 't' ? 'T' : '—'}
          </button>
        {/each}
        {#if history.length < 7}
          <button
            type="button"
            class="btn btn-ghost"
            disabled={busy}
            onclick={() => (history = [...history, 'ct'])}
          >
            Ещё раунд
          </button>
        {/if}
        {#if history.length}
          <button
            type="button"
            class="btn btn-ghost"
            disabled={busy}
            onclick={() => (history = history.slice(0, -1))}
          >
            Убрать последний
          </button>
        {/if}
      </div>
      <button
        type="button"
        class="btn btn-primary"
        disabled={busy || !historyReady}
        onclick={() => act('history', { marks: history })}
      >
        Применить историю
      </button>
    {/if}

    {#if !rollbackOnly}
      {#if series.phase === 'duel' && series.rounds.length === 0 && series.duel === 1}
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('deathmatch')}>
          Разогрев
        </button>
      {/if}
      {#if series.phase === 'deathmatch'}
        <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('duel')}>
          К дуэли
        </button>
      {/if}
      {#if due}
        <p class="hint">
          {due.by === 'a' ? 'Банят левые' : 'Банят правые'}: {due.count}. Отметьте ровно столько карт.
        </p>
        <div class="bans">
          {#each pool as row (row.name)}
            <label>
              <input
                type="checkbox"
                checked={bans.includes(row.name)}
                onchange={() => toggleBan(row.name)}
              />
              {row.name.replace(/^de_/, '')}
            </label>
          {/each}
        </div>
        <button
          type="button"
          class="btn btn-primary"
          disabled={busy || bans.length !== due.count}
          onclick={() => act('ban', { by: due.by, maps: bans })}
        >
          Забанить
        </button>
      {:else if series.phase === 'duel' && series.rounds.length < 7}
        <div class="row">
          <button type="button" class="btn btn-primary" disabled={busy} onclick={() => act('round', { winner: 'a' })}>
            Раунд левым
          </button>
          <button type="button" class="btn btn-primary" disabled={busy} onclick={() => act('round', { winner: 'b' })}>
            Раунд правым
          </button>
        </div>
      {/if}
      {#if series.phase === 'duel' && series.rounds.length === 7 && !due}
        <div class="row">
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('side', { side: 'ct' })}>
            {series.side === 'ct' ? 'CT выбрано' : 'Победитель на CT'}
          </button>
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('side', { side: 't' })}>
            {series.side === 't' ? 'T выбрано' : 'Победитель на T'}
          </button>
        </div>
        <button
          type="button"
          class="btn btn-primary"
          disabled={busy || !series.side || !!series.pending}
          onclick={() => act('start')}
        >
          Начать карту
        </button>
        <p class="hint">
          {#if series.pending}
            Сначала засчитайте раунд, который видит сервер, или пропустите его.
          {:else}
            Счёт карты на табло обнулится, и серверу уйдёт смена карты. Если он её не принял, включите карту у сервера до первого раунда. Пока игроки качают карту мастерской, раунд не начинать.
          {/if}
        </p>
      {/if}
      {#if series.phase === 'map'}
        <div class="row">
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('ot', { mark: 'ot1' })}>Доп 1</button>
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('ot', { mark: 'ot2' })}>Доп 2</button>
          <button type="button" class="btn btn-ghost" disabled={busy} onclick={() => act('ot', { mark: 'decider' })}>
            Решающий раунд
          </button>
        </div>
        <button type="button" class="btn btn-primary" disabled={busy} onclick={() => act('finish')}>
          Карта сыграна
        </button>
      {/if}
    {/if}

    <div class="row">
      <button
        type="button"
        class="btn btn-ghost"
        disabled={busy || series.phase !== 'duel' || series.rounds.length === 0}
        onclick={() => act('void')}
      >
        Отменить последний раунд
      </button>
      <button type="button" class="btn btn-ghost" disabled={busy || series.phase === 'map'} onclick={() => act('reset')}>
        Дуэль заново
      </button>
    </div>
  {/if}
</section>

<style>
  .series {
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
    margin: 0.75rem 0;
    padding: 0.9rem 1rem;
    border: 1px solid var(--border, rgba(255, 255, 255, 0.12));
    border-radius: 12px;
  }

  h3 {
    margin: 0;
    font-size: 1rem;
  }

  .hint,
  .scoreline,
  .problem {
    margin: 0;
  }

  .problem {
    color: var(--danger, #e0a0a0);
  }

  .scoreline strong {
    font-size: 1.4rem;
    margin: 0 0.35rem;
  }

  textarea,
  input,
  select {
    width: 100%;
    margin-top: 0.25rem;
  }

  .names,
  .row,
  .bans,
  .maps {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: end;
  }

  .maps {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .maps li {
    display: flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.15rem 0.45rem;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
  }

  .workshop {
    font-size: 0.75rem;
    opacity: 0.75;
  }

  .maps li.banned,
  .maps li.played {
    opacity: 0.45;
    text-decoration: line-through;
  }

  .names label {
    min-width: 9rem;
    flex: 1;
  }

  .bans label {
    display: flex;
    gap: 0.35rem;
    align-items: center;
  }
</style>
