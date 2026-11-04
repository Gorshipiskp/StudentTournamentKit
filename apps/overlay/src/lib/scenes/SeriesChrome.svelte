<script lang="ts">
  import { onDestroy } from 'svelte';
  import type { OverlayData, OverlaySeries } from '../snapshot';

  let { data, mode = 'compact' }: { data: OverlayData; mode?: 'notice' | 'compact' | 'large' } = $props();

  const series = $derived(data.series ?? null);
  let visibleKey = $state<string | null>(null);
  let noticeKey = '';
  let timer: ReturnType<typeof setTimeout> | undefined;

  $effect(() => {
    const notice = series?.notice;
    const key = notice?.text ? `${series?.version ?? 0}:${notice.text}` : '';
    if (key === noticeKey) return;
    noticeKey = key;
    visibleKey = key || null;
    clearTimeout(timer);
    if (!key || !notice) return;
    const ttl = Math.max(1000, notice.ttl_ms || 5000);
    timer = setTimeout(() => {
      if (noticeKey === key) visibleKey = null;
    }, ttl);
  });

  onDestroy(() => clearTimeout(timer));

  function mapLabel(name: string): string {
    return name.replace(/^de_/, '').replaceAll('_', ' ');
  }

  function cards(count: number): string {
    if (count === 1) return '1 карта';
    if (count > 1 && count < 5) return `${count} карты`;
    return `${count} карт`;
  }

  function line(s: OverlaySeries): string {
    if (s.phase === 'deathmatch') return 'Разогрев';
    if (s.phase === 'interview' || s.phase === 'done') return 'Дуэли закончились';
    if (s.phase === 'map') {
      const chosen = s.maps.find((row) => row.state === 'chosen');
      const who = s.side_team === 'a' ? 'левые' : s.side_team === 'b' ? 'правые' : '';
      const side = s.side === 'ct' ? 'CT' : s.side === 't' ? 'T' : '';
      const ot =
        s.ot === 'ot1' ? 'Доп 1' : s.ot === 'ot2' ? 'Доп 2' : s.ot === 'decider' ? 'Решающий раунд' : '';
      return [chosen ? mapLabel(chosen.name) : '', who && side ? `${who} на ${side}` : '', ot]
        .filter(Boolean)
        .join(' · ');
    }
    if (s.due) {
      const who = s.due.by === 'a' ? 'Левые банят' : 'Правые банят';
      return `${who} ${cards(s.due.count)}`;
    }
    if (s.upcoming) return `Ещё ${s.upcoming.left}, потом ${cards(s.upcoming.count)}`;
    const chosen = s.maps.find((row) => row.state === 'chosen');
    if (chosen) return `Осталась ${mapLabel(chosen.name)}`;
    return `Дуэль ${s.duel}`;
  }

  const names = $derived(
    [series?.players.a?.name, series?.players.b?.name].filter((name): name is string => !!name).join(' · '),
  );
</script>

{#if mode === 'notice' && series && visibleKey}
  <p class="notice" role="status">{series.notice?.text}</p>
{:else if series && mode !== 'notice'}
  <div class="pool" class:large={mode === 'large'}>
    <p class="line">{line(series)}{#if names} · {names}{/if}</p>
    {#if series.marks.length}
      <p class="marks">
        {#each series.marks as mark, index (`${index}-${mark}`)}
          <span>{index + 1} {mark === 'ct' ? 'CT' : 'T'}</span>
        {/each}
      </p>
    {/if}
    <ul>
      {#each series.maps as row (row.name)}
        <li class={row.state}>{mapLabel(row.name)}</li>
      {/each}
    </ul>
  </div>
{/if}

<style>
  .notice {
    position: absolute;
    top: 16vh;
    left: 50%;
    transform: translateX(-50%);
    z-index: 6;
    margin: 0;
    padding: 0.55rem 1.1rem;
    border-radius: 999px;
    background: rgba(8, 12, 16, 0.88);
    color: #fff8eb;
    font-size: 1.35rem;
    font-weight: 750;
    letter-spacing: 0.02em;
    pointer-events: none;
  }

  .marks {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    margin: 0.2rem 0 0;
    font-size: 0.85rem;
    letter-spacing: 0.04em;
  }

  .pool {
    display: flex;
    flex-direction: column;
    gap: 0.28rem;
    margin-top: 0.35rem;
    pointer-events: none;
  }

  .line {
    margin: 0;
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    color: rgba(255, 248, 235, 0.78);
  }

  ul {
    display: flex;
    flex-wrap: wrap;
    gap: 0.28rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    padding: 0.12rem 0.4rem;
    border-radius: 999px;
    color: #fff8eb;
    background: rgba(255, 248, 235, 0.12);
  }

  li.banned {
    opacity: 0.38;
    text-decoration: line-through;
  }

  li.played {
    opacity: 0.28;
  }

  li.chosen {
    background: rgba(212, 168, 75, 0.85);
    color: #1a1408;
  }

  .large {
    margin-top: 1.1rem;
    align-items: center;
  }

  .large .line {
    font-size: 1.15rem;
  }

  .large li {
    font-size: 1.05rem;
    padding: 0.35rem 0.7rem;
  }
</style>
