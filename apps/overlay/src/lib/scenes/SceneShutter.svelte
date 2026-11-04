<script lang="ts">
  import { sceneLabel } from '../watchAuth';
  import type { SceneShutterPhase } from '../sceneTransition';
  import { SCENE_SHUTTER_CLOSE_MS } from '../sceneTransition';

  let {
    phase,
    fromScene,
    toScene,
    openMs,
    logoUrl = null,
    watermark = 'STP',
  }: {
    phase: SceneShutterPhase;
    fromScene: string;
    toScene: string;
    openMs: number;
    logoUrl?: string | null;
    watermark?: string;
  } = $props();

  const caption = $derived(sceneLabel(toScene));
</script>

{#if phase !== 'idle'}
  <div
    class="scene-shutter phase-{phase}"
    style="--close-ms: {SCENE_SHUTTER_CLOSE_MS}ms; --open-ms: {openMs}ms"
    aria-hidden="true"
    data-from={fromScene}
    data-to={toScene}
  >
    <div class="shade"></div>
    <div class="bar top"></div>
    <div class="bar bottom"></div>
    <div class="rule"></div>
    <div class="mark">
      {#if logoUrl}
        <img class="logo" src={logoUrl} alt="" />
      {:else}
        <span class="wm">{watermark}</span>
      {/if}
      <span class="cap">{caption}</span>
    </div>
  </div>
{/if}

<style>
  .scene-shutter {
    position: absolute;
    inset: 0;
    z-index: 9;
    pointer-events: none;
    overflow: hidden;
    --fx: var(--brand-primary, var(--accent, #d4a84b));
  }

  .shade {
    position: absolute;
    inset: 0;
    background:
      radial-gradient(ellipse 70% 55% at 50% 48%, transparent 20%, rgba(0, 0, 0, 0.55) 100%),
      linear-gradient(180deg, rgba(0, 0, 0, 0.35), transparent 28%, transparent 72%, rgba(0, 0, 0, 0.4));
  }

  .bar {
    position: absolute;
    left: 0;
    right: 0;
    height: 42vh;
    background: linear-gradient(
      180deg,
      rgba(4, 8, 12, 0.96),
      rgba(4, 8, 12, 0.78) 55%,
      rgba(4, 8, 12, 0.2)
    );
  }

  .bar.top {
    top: 0;
    transform-origin: top;
  }

  .bar.bottom {
    bottom: 0;
    background: linear-gradient(
      0deg,
      rgba(4, 8, 12, 0.96),
      rgba(4, 8, 12, 0.78) 55%,
      rgba(4, 8, 12, 0.2)
    );
  }

  .phase-closing .bar.top {
    animation: cover-top var(--close-ms) cubic-bezier(0.16, 1, 0.3, 1) both;
  }

  .phase-closing .bar.bottom {
    animation: cover-bottom var(--close-ms) cubic-bezier(0.16, 1, 0.3, 1) both;
  }

  .phase-closing .shade,
  .phase-closing .mark,
  .phase-closing .rule {
    animation: fade-in var(--close-ms) ease-out both;
  }

  .phase-opening .bar.top {
    animation: reveal-top var(--open-ms) cubic-bezier(0.16, 1, 0.3, 1) both;
  }

  .phase-opening .bar.bottom {
    animation: reveal-bottom var(--open-ms) cubic-bezier(0.16, 1, 0.3, 1) both;
  }

  .phase-opening .shade,
  .phase-opening .mark,
  .phase-opening .rule {
    animation: fade-out var(--open-ms) ease-in both;
  }

  .rule {
    position: absolute;
    left: 12%;
    right: 12%;
    top: 50%;
    height: 2px;
    background: linear-gradient(90deg, transparent, var(--fx), transparent);
    transform: translateY(-50%);
  }

  .mark {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 0.55rem;
  }

  .logo {
    max-height: 8vh;
    max-width: 22vw;
    object-fit: contain;
    filter: drop-shadow(0 2px 8px rgba(0, 0, 0, 0.55));
  }

  .wm {
    font-family: var(--font-display, inherit);
    font-size: clamp(1.1rem, 2.4vw, 1.6rem);
    font-weight: 700;
    letter-spacing: 0.28em;
    text-transform: uppercase;
    color: color-mix(in srgb, var(--fx) 85%, #fff8eb);
  }

  .cap {
    font-size: 0.72rem;
    font-weight: 700;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: rgba(255, 248, 235, 0.78);
  }

  @keyframes cover-top {
    from {
      transform: translateY(-105%);
    }
    to {
      transform: translateY(0);
    }
  }

  @keyframes cover-bottom {
    from {
      transform: translateY(105%);
    }
    to {
      transform: translateY(0);
    }
  }

  @keyframes reveal-top {
    from {
      transform: translateY(0);
    }
    to {
      transform: translateY(-105%);
    }
  }

  @keyframes reveal-bottom {
    from {
      transform: translateY(0);
    }
    to {
      transform: translateY(105%);
    }
  }

  @keyframes fade-in {
    from {
      opacity: 0;
    }
    to {
      opacity: 1;
    }
  }

  @keyframes fade-out {
    from {
      opacity: 1;
    }
    to {
      opacity: 0;
    }
  }
</style>
