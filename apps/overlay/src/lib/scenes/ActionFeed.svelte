<script lang="ts">
  import { onDestroy } from 'svelte';
  import type { OverlayAction } from '../snapshot';
  import { shortWeaponLabel } from '../playerCardView';

  let { action }: { action: OverlayAction | null } = $props();

  let visible = $state(false);
  let shown = $state<OverlayAction | null>(null);
  let hideTimer: number | undefined;

  function clearTimer() {
    if (hideTimer) window.clearTimeout(hideTimer);
    hideTimer = undefined;
  }

  function apply(next: OverlayAction | null) {
    clearTimer();
    if (!next) {
      visible = false;
      shown = null;
      return;
    }
    shown = next;
    visible = true;
    hideTimer = window.setTimeout(() => {
      visible = false;
    }, Math.max(700, next.ttl_ms || 2400));
  }

  let lastSeq: number | null | undefined = undefined;

  $effect(() => {
    const next = action;
    const seq = next?.seq ?? null;
    if (seq === lastSeq) return;
    lastSeq = seq;
    apply(next);
  });

  onDestroy(clearTimer);

  const gun = $derived(shown?.weapon ? shortWeaponLabel(shown.weapon) : '');
  const ace = $derived(shown?.kind === 'ace');
</script>

{#if visible && shown}
  {#key shown.seq}
    <div
      class="feed"
      class:ace
      class:hs={shown.headshot}
      class:side-a={shown.side === 'team_a'}
      class:side-b={shown.side === 'team_b'}
      role="status"
      aria-live="polite"
    >
      {#if ace}
        <span class="tag">Эйс</span>
      {:else if shown.headshot}
        <span class="tag">в голову</span>
      {/if}
      {#if shown.attacker_name}
        <span class="who">{shown.attacker_name}</span>
      {/if}
      {#if gun}
        <span class="gun">{gun}</span>
      {/if}
      {#if shown.victim_name}
        <span class="whom">{shown.victim_name}</span>
      {/if}
    </div>
  {/key}
{/if}

<style>
  .feed {
    position: absolute;
    top: 6.15rem;
    left: 50%;
    z-index: 6;
    display: flex;
    align-items: baseline;
    gap: 0.45rem;
    max-width: min(28rem, 46vw);
    padding: 0.28rem 0.7rem 0.32rem;
    transform: translateX(-50%);
    pointer-events: none;
    color: #fff8eb;
    background: rgba(6, 8, 10, 0.62);
    border: 1px solid rgba(255, 248, 235, 0.14);
    border-radius: 3px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35);
    backdrop-filter: blur(10px);
    animation: chip-in 0.32s cubic-bezier(0.16, 1, 0.3, 1) both;
  }

  .side-a {
    border-color: color-mix(in srgb, #8ec4f0 45%, transparent);
  }

  .side-b {
    border-color: color-mix(in srgb, #f0a86a 45%, transparent);
  }

  .ace {
    padding-inline: 0.85rem;
    border-color: color-mix(in srgb, #d4a84b 70%, transparent);
    box-shadow: 0 0 24px rgba(212, 168, 75, 0.28);
  }

  .tag {
    font-size: 0.62rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #d4a84b;
  }

  .hs .tag {
    color: #ff8b8b;
  }

  .who,
  .whom {
    font-weight: 700;
    font-size: 0.92rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 8.5rem;
  }

  .whom {
    opacity: 0.72;
  }

  .gun {
    font-size: 0.68rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    color: rgba(255, 248, 235, 0.55);
  }

  @keyframes chip-in {
    from {
      opacity: 0;
      transform: translateX(-50%) translateY(-0.4rem) scale(0.96);
    }
    to {
      opacity: 1;
      transform: translateX(-50%) translateY(0) scale(1);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .feed {
      animation: none;
    }
  }
</style>
