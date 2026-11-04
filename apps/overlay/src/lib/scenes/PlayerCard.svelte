<script lang="ts">
  import { untrack } from 'svelte';
  import type { OverlayPlayerCard } from '../snapshot';
  import { nadeTone, shortWeaponLabel } from '../playerCardView';

  let {
    card,
    side,
    pulseKill = false,
    pulseDeath = false,
  }: {
    card: OverlayPlayerCard;
    side: 'a' | 'b';
    pulseKill?: boolean;
    pulseDeath?: boolean;
  } = $props();

  function letter(name: string): string {
    const ch = name.trim().charAt(0);
    return ch ? ch.toUpperCase() : '?';
  }

  const gun = $derived(shortWeaponLabel(card.weapon));

  let prevMoney = $state(untrack(() => card.money));
  let spend = $state<number | null>(null);
  let gain = $state<number | null>(null);
  let spendSeq = $state(0);
  let gunSeq = $state(0);
  let prevWeapon = $state(untrack(() => card.weapon));
  let prevNades = $state(untrack(() => card.nades.join(',')));
  let nadeSeq = $state(0);
  let prevHp = $state(untrack(() => card.hp));
  let hitSeq = $state(0);
  let dmg = $state<number | null>(null);

  $effect(() => {
    const next = card.money;
    if (next === prevMoney) return;
    const delta = next - prevMoney;
    if (delta < 0) {
      spend = -delta;
      gain = null;
      spendSeq += 1;
    } else if (delta > 0 && prevMoney > 0) {
      gain = delta;
      spend = null;
      spendSeq += 1;
    }
    prevMoney = next;
  });

  $effect(() => {
    if (card.weapon === prevWeapon) return;
    if (card.weapon) gunSeq += 1;
    prevWeapon = card.weapon;
  });

  $effect(() => {
    const key = card.nades.join(',');
    if (key === prevNades) return;
    const prevCount = prevNades.split(',').filter(Boolean).length;
    if (card.nades.length > prevCount) nadeSeq += 1;
    prevNades = key;
  });

  $effect(() => {
    const next = card.hp;
    if (next === prevHp) return;
    if (next < prevHp && prevHp > 0) {
      dmg = prevHp - next;
      hitSeq += 1;
    }
    prevHp = next;
  });
</script>

<article
  class="card"
  class:dead={!card.alive}
  class:frag={pulseKill}
  class:drop={pulseDeath || !card.alive}
  class:side-a={side === 'a'}
  class:side-b={side === 'b'}
>
  {#if card.avatar_url}
    <img class="face" src={card.avatar_url} alt="" />
  {:else}
    <span class="face stub" aria-hidden="true">{letter(card.nickname)}</span>
  {/if}
  <div class="meta">
    <span class="nick">{card.nickname}</span>
    <span class="stats">
      <span class="money-wrap">
        <span class="money">${card.money}</span>
        {#key spendSeq}
          {#if spend}
            <span class="delta spend">−${spend}</span>
          {:else if gain}
            <span class="delta gain">+${gain}</span>
          {/if}
        {/key}
      </span>
      {#if gun}
        {#key gunSeq}
          <span class="gun">{gun}</span>
        {/key}
      {/if}
    </span>
    {#if card.nades.length}
      {#key nadeSeq}
        <span class="nades" aria-hidden="true">
          {#each card.nades as nade}
            <i class="dot {nadeTone(nade)}"></i>
          {/each}
        </span>
      {/key}
    {/if}
  </div>
  <span class="hp" aria-label="HP {card.hp}">
    {#key hitSeq}
      <span class="hp-fill" class:hurt={dmg != null} style="width: {Math.max(0, Math.min(100, card.hp))}%"></span>
    {/key}
  </span>
  {#key hitSeq}
    {#if dmg && card.alive}
      <span class="hit-flash" aria-hidden="true"></span>
    {/if}
  {/key}
</article>

<style>
  .card {
    --side: #8ec4f0;
    position: relative;
    display: grid;
    grid-template-columns: 2.15rem minmax(0, 1fr);
    grid-template-areas:
      'face meta'
      'hp hp';
    column-gap: 0.4rem;
    row-gap: 0.22rem;
    flex: 0 0 auto;
    width: 100%;
    padding: 0.32rem 0.4rem 0.28rem;
    background: rgba(6, 8, 10, 0.5);
    border: 1px solid color-mix(in srgb, var(--side) 22%, transparent);
    border-left: 2px solid var(--side);
    border-radius: 3px;
    box-shadow: none;
    backdrop-filter: blur(8px);
  }

  .side-b {
    --side: #f0a86a;
    grid-template-columns: minmax(0, 1fr) 2.15rem;
    grid-template-areas:
      'meta face'
      'hp hp';
    border-left-width: 1px;
    border-right: 2px solid var(--side);
  }

  .dead {
    opacity: 0.38;
    filter: grayscale(0.55);
  }

  .drop {
    animation: card-drop 0.45s cubic-bezier(0.16, 1, 0.3, 1);
  }

  .frag {
    box-shadow: 0 0 0 1px color-mix(in srgb, var(--side) 55%, transparent);
  }

  .hit-flash {
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: color-mix(in srgb, #ff8b8b 28%, transparent);
    animation: hit-fade 0.35s ease-out both;
  }

  .face {
    grid-area: face;
    width: 2.15rem;
    height: 2.15rem;
    border-radius: 3px;
    object-fit: cover;
  }

  .stub {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: var(--font-display, inherit);
    font-size: 0.78rem;
    font-weight: 700;
    color: var(--side);
    background: color-mix(in srgb, var(--side) 16%, transparent);
  }

  .meta {
    grid-area: meta;
    display: flex;
    flex-direction: column;
    gap: 0.06rem;
    min-width: 0;
    justify-content: center;
  }

  .side-b .meta {
    align-items: flex-end;
    text-align: right;
  }

  .nick {
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.02em;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    color: var(--text, #fff8eb);
    max-width: 100%;
  }

  .stats {
    display: flex;
    flex-wrap: nowrap;
    align-items: baseline;
    gap: 0.32rem;
    font-size: 0.68rem;
    color: var(--text-muted, rgba(255, 248, 235, 0.72));
  }

  .side-b .stats {
    justify-content: flex-end;
  }

  .money-wrap {
    position: relative;
    display: inline-flex;
    align-items: baseline;
  }

  .money {
    color: #9fdf9a;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    font-size: 0.72rem;
  }

  .delta {
    position: absolute;
    left: 100%;
    margin-left: 0.15rem;
    font-weight: 800;
    font-size: 0.68rem;
    white-space: nowrap;
    pointer-events: none;
    animation: float-delta 0.9s ease-out forwards;
  }

  .side-b .delta {
    left: auto;
    right: 100%;
    margin-left: 0;
    margin-right: 0.15rem;
  }

  .delta.spend {
    color: #ff8b8b;
  }

  .delta.gain {
    color: #9fdf9a;
  }

  .gun {
    display: inline-block;
    font-weight: 700;
    letter-spacing: 0.04em;
    color: rgba(255, 248, 235, 0.82);
    animation: gun-in 0.4s cubic-bezier(0.16, 1, 0.3, 1);
  }

  .nades {
    display: flex;
    gap: 0.16rem;
    animation: nade-in 0.35s ease-out;
  }

  .side-b .nades {
    justify-content: flex-end;
  }

  .dot {
    width: 0.38rem;
    height: 0.38rem;
    border-radius: 50%;
    background: rgba(255, 248, 235, 0.45);
  }

  .dot.he {
    background: #e07070;
  }

  .dot.flash {
    background: #f2efe0;
  }

  .dot.smoke {
    background: #8b95a0;
  }

  .dot.molotov {
    background: #e8943a;
  }

  .dot.decoy {
    background: #7ecb8a;
  }

  .hp {
    grid-area: hp;
    display: block;
    height: 0.16rem;
    background: rgba(255, 248, 235, 0.12);
    border-radius: 99px;
    overflow: hidden;
  }

  .hp-fill {
    display: block;
    height: 100%;
    background: var(--side);
    transition: width 0.2s ease;
  }

  .hp-fill.hurt {
    background: #ff8b8b;
    animation: hp-flash 0.45s ease-out;
  }

  @keyframes float-delta {
    0% {
      opacity: 1;
      transform: translateY(0);
    }
    100% {
      opacity: 0;
      transform: translateY(-0.85rem);
    }
  }

  @keyframes gun-in {
    0% {
      opacity: 0.2;
      transform: scale(0.8) translateY(0.15rem);
    }
    70% {
      transform: scale(1.06);
    }
    100% {
      opacity: 1;
      transform: scale(1) translateY(0);
    }
  }

  @keyframes nade-in {
    from {
      opacity: 0.4;
      transform: translateY(0.12rem);
    }
    to {
      opacity: 1;
      transform: none;
    }
  }

  @keyframes card-drop {
    from {
      transform: translateY(-0.2rem);
      opacity: 0.9;
    }
    to {
      transform: none;
    }
  }

  @keyframes hp-flash {
    from {
      filter: brightness(1.8);
    }
    to {
      filter: none;
    }
  }

  @keyframes hit-fade {
    from {
      opacity: 1;
    }
    to {
      opacity: 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .delta,
    .gun,
    .nades,
    .drop,
    .hit-flash,
    .hp-fill.hurt {
      animation: none !important;
    }
  }
</style>
