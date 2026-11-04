<script lang="ts">
  import type { OverlayAction, OverlayPlayerCards } from '../snapshot';
  import { playerCardsStripVisible } from '../playerCardsMode';
  import PlayerCard from './PlayerCard.svelte';

  let {
    cards,
    phase,
    action = null,
  }: {
    cards?: OverlayPlayerCards;
    phase?: string | null;
    action?: OverlayAction | null;
  } = $props();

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
  const killer = $derived(action?.attacker_steam_id ?? '');
  const victim = $derived(action?.victim_steam_id ?? '');
</script>

{#if visible}
  <div class="strip" aria-label="Состав">
    {#if teamA.length > 0}
      <div class="col a">
        {#each teamA as card (card.steam_id ?? `a-${card.nickname}`)}
          <PlayerCard
            {card}
            side="a"
            pulseKill={Boolean(killer && card.steam_id === killer)}
            pulseDeath={Boolean(victim && card.steam_id === victim)}
          />
        {/each}
      </div>
    {/if}
    {#if teamB.length > 0}
      <div class="col b">
        {#each teamB as card (card.steam_id ?? `b-${card.nickname}`)}
          <PlayerCard
            {card}
            side="b"
            pulseKill={Boolean(killer && card.steam_id === killer)}
            pulseDeath={Boolean(victim && card.steam_id === victim)}
          />
        {/each}
      </div>
    {/if}
  </div>
{/if}

<style>
  .strip {
    position: absolute;
    inset: 0;
    z-index: 1;
    pointer-events: none;
  }

  .col {
    position: absolute;
    top: 6.75rem;
    bottom: 2.4rem;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    gap: 0.28rem;
    width: min(12.1rem, 14.5vw);
  }

  .col.a {
    left: 0.45rem;
  }

  .col.b {
    right: 0.45rem;
  }
</style>
