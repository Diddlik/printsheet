<script lang="ts">
  import type { Ansicht, Sitzung } from './sitzung';
  import Symbol from './Symbol.svelte';

  let { sitzung, z }: { sitzung: Sitzung; z: Ansicht } = $props();

  function zahl(e: Event & { currentTarget: HTMLInputElement }) {
    const n = e.currentTarget.valueAsNumber;
    return Number.isFinite(n) && n >= 0 ? n : null;
  }
</script>

<section aria-labelledby="bogen-titel">
  <h2 id="bogen-titel">Bogen</h2>
  <div class="raster">
    <label class="breit">
      <span>Format</span>
      <select value={z.bogen?.id}
        onchange={(e) => {
          const b = z.boegen.find((x) => x.id === e.currentTarget.value);
          if (b) sitzung.bogenWaehlen(b);
        }}>
        {#each z.boegen as b (b.id)}<option value={b.id}>{b.name}</option>{/each}
      </select>
    </label>
    <div class="breit ausrichtung" role="group" aria-label="Ausrichtung">
      <button aria-pressed={!z.quer} onclick={() => z.quer && sitzung.drehen()}>Hochkant</button>
      <button aria-pressed={z.quer} onclick={() => !z.quer && sitzung.drehen()}>Quer</button>
    </div>
    <label>
      <span>Rand</span>
      <span class="einheit"><input type="number" min="0" step="0.5" inputmode="decimal" value={z.rand_mm}
        onchange={(e) => { const n = zahl(e); if (n !== null) sitzung.abstaende(n, z.abstand_mm); }} /> mm</span>
    </label>
    <label>
      <span>Abstand</span>
      <span class="einheit"><input type="number" min="0" step="0.5" inputmode="decimal" value={z.abstand_mm}
        onchange={(e) => { const n = zahl(e); if (n !== null) sitzung.abstaende(z.rand_mm, n); }} /> mm</span>
    </label>
    <button class="breit" disabled={!z.motive.length} onclick={() => sitzung.anordnen()}>
      <Symbol name="anordnen" /> Automatisch anordnen
    </button>
  </div>
</section>

<style>
  h2 { font-size: 0.8rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-leise); margin-bottom: 10px; }
  .raster { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .breit { grid-column: 1 / -1; }
  label { display: grid; gap: 2px; }
  label > span:first-child { font-size: 0.8rem; color: var(--text-leise); }
  select { width: 100%; }
  .einheit { display: flex; align-items: center; gap: 6px; color: var(--text-leise); }
  .einheit input { width: 100%; color: var(--text); }
  .ausrichtung { display: grid; grid-template-columns: 1fr 1fr; padding: 3px; gap: 3px; background: var(--linie); border-radius: var(--radius-klein); }
  .ausrichtung button { border: 0; min-height: 38px; background: transparent; }
  .ausrichtung button[aria-pressed='true'] { background: var(--karte); box-shadow: 0 1px 2px rgb(30 28 25 / 12%); font-weight: 600; }
</style>
