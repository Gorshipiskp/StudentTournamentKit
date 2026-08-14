<script lang="ts">
  import type { OverlayPlayerCard, OverlayPlayerCards } from '../snapshot';
  import { playerCardsStripVisible } from '../playerCardsMode';

  let { cards, phase }: { cards?: OverlayPlayerCards; phase?: string | null } = $props();

  const teamA = $derived(cards?.team_a ?? []);
  const teamB = $derived(cards?.team_b ?? []);
  const visible = $derived(
    playerCardsStripVisible({
      mode: cards?.mode,
      phase,
      teamACount: teamA.length,
      teamBCount: teamB.length,
    }),
  );

  const NADE_LABEL: Record<string, string> = {
    he: 'ГЕ',
    flash: 'флеш',
    smoke: 'смок',
    molotov: 'огонь',
    incgrenade: 'огонь',
    decoy: 'обман',
  };

  const WEAPON_LABEL: Record<string, string> = {
    ak47: 'AK',
    m4a1: 'M4',
    m4a1_silencer: 'M4',
    awp: 'AWP',
    usp_silencer: 'USP',
    glock: 'Glock',
    deagle: 'Deagle',
    knife: 'нож',
  };

  function letter(card: OverlayPlayerCard): string {
    const ch = card.nickname.trim().charAt(0);
    return ch ? ch.toUpperCase() : '?';
  }

  function nadeLabel(n: string): string {
    return NADE_LABEL[n] ?? n;
  }

  function weaponLabel(w: string): string {
    if (!w) return '';
    return WEAPON_LABEL[w] ?? w;
  }
</script>

{#if visible}
  <div class="strip" aria-label="Состав">
    {#if teamA.length > 0}
      <div class="row a">
        {#each teamA as card (card.steam_id ?? card.nickname)}
          <article class="card" class:dead={!card.alive} class:side-a={true}>
            {#if card.avatar_url}
              <img class="face" src={card.avatar_url} alt="" />
            {:else}
              <span class="face stub" aria-hidden="true">{letter(card)}</span>
            {/if}
            <div class="meta">
              <span class="nick">{card.nickname}</span>
              <span class="stats">
                <span class="money">${card.money}</span>
                {#if weaponLabel(card.weapon)}
                  <span class="gun">{weaponLabel(card.weapon)}</span>
                {/if}
              </span>
              {#if card.nades.length}
                <span class="nades">
                  {#each card.nades as nade}
                    <span class="nade">{nadeLabel(nade)}</span>
                  {/each}
                </span>
              {/if}
            </div>
            <span class="hp" aria-label="HP {card.hp}">
              <span class="hp-fill" style="width: {Math.max(0, Math.min(100, card.hp))}%"></span>
            </span>
          </article>
        {/each}
      </div>
    {/if}
    {#if teamB.length > 0}
      <div class="row b">
        {#each teamB as card (card.steam_id ?? card.nickname)}
          <article class="card" class:dead={!card.alive} class:side-b={true}>
            {#if card.avatar_url}
              <img class="face" src={card.avatar_url} alt="" />
            {:else}
              <span class="face stub" aria-hidden="true">{letter(card)}</span>
            {/if}
            <div class="meta">
              <span class="nick">{card.nickname}</span>
              <span class="stats">
                <span class="money">${card.money}</span>
                {#if weaponLabel(card.weapon)}
                  <span class="gun">{weaponLabel(card.weapon)}</span>
                {/if}
              </span>
              {#if card.nades.length}
                <span class="nades">
                  {#each card.nades as nade}
                    <span class="nade">{nadeLabel(nade)}</span>
                  {/each}
                </span>
              {/if}
            </div>
            <span class="hp" aria-label="HP {card.hp}">
              <span class="hp-fill" style="width: {Math.max(0, Math.min(100, card.hp))}%"></span>
            </span>
          </article>
        {/each}
      </div>
    {/if}
  </div>
{/if}

<style>
  .strip {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 1;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 0.6rem;
    padding: 0 0.55rem 0.35rem;
    pointer-events: none;
  }

  .row {
    display: flex;
    gap: 0.28rem;
    max-width: 48%;
  }

  .row.b {
    flex-direction: row-reverse;
    margin-left: auto;
  }

  .card {
    --side: #8ec4f0;
    display: flex;
    flex-direction: column;
    width: 6.4rem;
    min-width: 0;
    padding: 0.22rem 0.28rem 0.18rem;
    background: var(--panel, rgba(8, 9, 11, 0.72));
    border: 1px solid color-mix(in srgb, var(--side) 38%, transparent);
    border-radius: var(--radius, 6px);
    box-shadow: var(--shadow, 0 4px 16px rgba(0, 0, 0, 0.35));
    backdrop-filter: blur(8px);
  }

  .side-b {
    --side: #f0a86a;
  }

  .dead {
    opacity: 0.42;
  }

  .face {
    width: 1.55rem;
    height: 1.55rem;
    border-radius: 50%;
    object-fit: cover;
    border: 1px solid color-mix(in srgb, var(--side) 55%, transparent);
  }

  .stub {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-display, inherit);
    font-size: 0.72rem;
    font-weight: 700;
    color: var(--side);
    background: color-mix(in srgb, var(--side) 18%, transparent);
  }

  .meta {
    display: flex;
    flex-direction: column;
    gap: 0.06rem;
    min-width: 0;
    margin-top: 0.12rem;
  }

  .nick {
    font-size: 0.62rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--text, #fff8eb);
  }

  .stats {
    display: flex;
    gap: 0.28rem;
    font-size: 0.55rem;
    color: var(--text-muted, rgba(255, 248, 235, 0.72));
  }

  .money {
    color: #9fdf9a;
    font-weight: 700;
  }

  .nades {
    display: flex;
    flex-wrap: wrap;
    gap: 0.12rem;
  }

  .nade {
    font-size: 0.48rem;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    color: var(--text-dim, rgba(255, 248, 235, 0.55));
  }

  .hp {
    display: block;
    height: 0.18rem;
    margin-top: 0.18rem;
    background: rgba(255, 248, 235, 0.12);
    border-radius: 99px;
    overflow: hidden;
  }

  .hp-fill {
    display: block;
    height: 100%;
    background: var(--side);
  }
</style>
