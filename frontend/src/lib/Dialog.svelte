<script lang="ts">
  import type { Snippet } from 'svelte';
  import Symbol from './Symbol.svelte';

  let { titel, schliessen, children }: { titel: string; schliessen: () => void; children: Snippet } = $props();
  const id = `dialog-${Math.random().toString(36).slice(2)}`;
  let fenster: HTMLDivElement;
  $effect(() => fenster.focus());
</script>

<svelte:window onkeydown={(e) => e.key === 'Escape' && schliessen()} />

<div class="hintergrund" role="presentation" onclick={(e) => e.target === e.currentTarget && schliessen()}>
  <div class="fenster" role="dialog" aria-modal="true" aria-labelledby={id} tabindex="-1" bind:this={fenster}>
    <header>
      <h2 {id}>{titel}</h2>
      <button class="symbol leise" aria-label="Schließen" onclick={schliessen}><Symbol name="schliessen" /></button>
    </header>
    {@render children()}
  </div>
</div>

<style>
  .hintergrund {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: grid;
    place-items: center;
    padding: 16px;
    background: rgb(30 28 25 / 40%);
  }
  .fenster {
    width: min(560px, 100%);
    max-height: calc(100dvh - 32px);
    overflow-y: auto;
    display: grid;
    gap: 16px;
    padding: 20px;
    background: var(--karte);
    border-radius: var(--radius);
    box-shadow: var(--schatten);
  }
  .fenster:focus { outline: none; }
  header { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  h2 { font-size: 1.1rem; }
  /* Am Handy über den ganzen Bildschirm. */
  @media (max-width: 600px) {
    .hintergrund { padding: 0; }
    .fenster { width: 100%; height: 100dvh; max-height: none; border-radius: 0; align-content: start; }
  }
</style>
