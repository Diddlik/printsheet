<script lang="ts">
  import type { Api, ExportErgebnis } from './api';
  import { exportFehler, herunterladen, teilbar } from './datei';
  import Dialog from './Dialog.svelte';
  import type { Sitzung } from './sitzung';
  import Symbol from './Symbol.svelte';

  let { api, sitzung }: { api: Api; sitzung: Sitzung } = $props();

  // Standardwerte aus REQUIREMENTS.md: Schnittlinie an, hellgrau, 0,25 mm; Schnittmarken aus.
  let format = $state<'jpg' | 'pdf'>('jpg');
  let linie = $state(true);
  let farbe = $state('#c8c8c8');
  let staerke = $state(0.25);
  let marken = $state(false);

  let laeuft = $state(false);
  let fehler = $state('');
  let ergebnis = $state<(ExportErgebnis & { name: string; teilen: File | null }) | null>(null);

  const schliessen = () => sitzung.exportDialog.set(false);

  async function exportieren() {
    laeuft = true;
    fehler = '';
    ergebnis = null;
    try {
      const daten = sitzung.exportDaten();
      const e = await api.exportBogen({
        format, ...daten,
        schnittlinie: { an: linie, farbe, staerke_mm: staerke > 0 ? staerke : 0.25 },
        schnittmarken: { an: marken },
      });
      const name = `druckbogen-${daten.bogen.breite_mm}x${daten.bogen.hoehe_mm}mm.${format}`;
      const teilen = teilbar(e.datei, name);
      ergebnis = { ...e, name, teilen };
      if (!teilen) herunterladen(e.datei, name); // am Handy entscheidet man selbst: Teilen oder Herunterladen
    } catch (e) {
      fehler = exportFehler(e);
    } finally {
      laeuft = false;
    }
  }
</script>

<Dialog titel="Bogen exportieren" {schliessen}>
  <fieldset class="format">
    <legend>Format</legend>
    <label class="wahl"><input type="radio" name="format" value="jpg" bind:group={format} /> JPG</label>
    <label class="wahl"><input type="radio" name="format" value="pdf" bind:group={format} /> PDF</label>
  </fieldset>

  <div class="optionen">
    <label class="schalter"><input type="checkbox" bind:checked={linie} /> Schnittlinie</label>
    {#if linie}
      <div class="linie">
        <label><span>Farbe</span><input type="color" bind:value={farbe} /></label>
        <label><span>Stärke</span>
          <span class="einheit"><input type="number" min="0.05" step="0.05" inputmode="decimal" bind:value={staerke} /> mm</span>
        </label>
      </div>
    {/if}
    <label class="schalter"><input type="checkbox" bind:checked={marken} /> Schnittmarken</label>
  </div>

  <p class="druckhinweis"><strong>Mit 100 % drucken, nicht an Seite anpassen.</strong> Sonst stimmen die Maße nicht.</p>

  {#if fehler}
    <p class="fehler" role="alert">{fehler}</p>
  {/if}

  {#if ergebnis}
    <div class="ergebnis" aria-live="polite">
      <p>Auflösung: <strong>{ergebnis.dpi} dpi</strong>{ergebnis.warnungen.length ? '' : ' – gut für den Druck'}</p>
      {#if ergebnis.warnungen.length}
        <ul class="warnungen">
          {#each ergebnis.warnungen as w (w)}<li>{w}</li>{/each}
        </ul>
      {/if}
      <div class="knoepfe">
        {#if ergebnis.teilen}
          <button class="primaer" onclick={() => navigator.share({ files: [ergebnis!.teilen!] }).catch(() => {})}>Teilen</button>
        {/if}
        <button onclick={() => herunterladen(ergebnis!.datei, ergebnis!.name)}>
          <Symbol name="export" />{ergebnis.teilen ? 'Herunterladen' : 'Erneut herunterladen'}
        </button>
      </div>
    </div>
  {/if}

  <button class="primaer los" onclick={exportieren} disabled={laeuft} aria-busy={laeuft}>
    <Symbol name="export" />{laeuft ? 'Wird erstellt …' : 'Bogen exportieren'}
  </button>
</Dialog>

<style>
  fieldset { border: 0; margin: 0; padding: 0; display: flex; gap: 8px; flex-wrap: wrap; }
  legend { font-size: 0.8rem; color: var(--text-leise); margin-bottom: 4px; padding: 0; }
  .wahl, .schalter { display: inline-flex; align-items: center; gap: 8px; min-height: var(--ziel); cursor: pointer; }
  .wahl { padding: 0 16px; border: 1px solid var(--linie-stark); border-radius: var(--radius-klein); }
  .wahl:has(input:checked) { border-color: var(--akzent); background: var(--akzent-hell); font-weight: 600; }
  input[type='radio'], input[type='checkbox'] { accent-color: var(--akzent); width: 18px; height: 18px; margin: 0; }
  .optionen { display: grid; gap: 4px; }
  .linie { display: flex; gap: 16px; padding-left: 26px; align-items: end; }
  .linie label { display: grid; gap: 2px; }
  .linie label > span:first-child { font-size: 0.8rem; color: var(--text-leise); }
  input[type='color'] { width: 56px; height: var(--ziel); padding: 2px; border: 1px solid var(--linie-stark); border-radius: var(--radius-klein); background: var(--karte); }
  .einheit { display: flex; align-items: center; gap: 6px; color: var(--text-leise); }
  .einheit input { width: 90px; color: var(--text); }
  .druckhinweis { padding: 10px 12px; border-radius: var(--radius-klein); background: var(--akzent-hell); }
  .fehler { padding: 10px 12px; border-radius: var(--radius-klein); background: var(--warn-hell); color: var(--warn); }
  .ergebnis { display: grid; gap: 8px; padding: 12px; border: 1px solid var(--linie); border-radius: var(--radius-klein); }
  .warnungen { margin: 0; padding-left: 18px; color: var(--warn); }
  .knoepfe { display: flex; gap: 8px; flex-wrap: wrap; }
  .los { width: 100%; }
</style>
