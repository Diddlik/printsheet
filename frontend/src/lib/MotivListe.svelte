<script lang="ts">
  import type { Hintergrund, Motiv } from './api';
  import type { Ansicht, Sitzung } from './sitzung';
  import { exportFehler, herunterladen } from './datei';
  import MotivVorschau from './MotivVorschau.svelte';
  import Symbol from './Symbol.svelte';
  import { FARBVORGABEN, STAERKE_MM } from './hintergrund';

  let { sitzung, z }: { sitzung: Sitzung; z: Ansicht } = $props();

  // Auswahl im Arbeitsbereich. Feinere Einstellungen (eigene Farbe, Stärke) gibt es im Editor.
  const hintergruende: { wert: string; text: string; h: Hintergrund }[] = [
    { wert: 'original', text: 'Original', h: { art: 'original' } },
    ...FARBVORGABEN.map((f) => ({ wert: f.farbe, text: f.text, h: { art: 'farbe', farbe: f.farbe } as Hintergrund })),
    { wert: 'unscharf', text: 'Unscharf', h: { art: 'unscharf', staerke: STAERKE_MM } },
  ];
  function hintergrundWert(h: Hintergrund) {
    if (h.art === 'farbe') return FARBVORGABEN.find((f) => f.farbe === h.farbe)?.farbe ?? 'eigen';
    return h.art;
  }
  const freistellungText = { wartet: 'Freistellung wartet …', laeuft: 'Freistellung läuft …', fehler: 'Freistellung fehlgeschlagen', fertig: '' };

  const auf = (m: Motiv) => z.kopien.filter((k) => k.motiv_id === m.id).length;

  let pngFehler = $state<Record<string, string>>({});
  async function alsPng(m: Motiv) {
    delete pngFehler[m.id];
    try {
      herunterladen(await sitzung.motivPng(m.id), `motiv-${m.vorlage.name}.png`);
    } catch (e) {
      pngFehler[m.id] = exportFehler(e);
    }
  }
</script>

<section class="motive" aria-labelledby="motive-titel">
  <h2 id="motive-titel">Motive</h2>
  {#if !z.motive.length}
    <p class="leer">Noch kein Motiv. Lade ein Foto hoch.</p>
  {/if}
  <ul>
    {#each z.motive as m (m.id)}
      {@const foto = z.fotos.find((f) => f.id === m.foto_id)}
      {@const status = foto?.freistellung ?? 'wartet'}
      <li class="motiv">
        <button class="vorschau leise" onclick={() => sitzung.motivBearbeiten(m.id)} aria-label="{m.vorlage.name} bearbeiten">
          <svg viewBox="-1 -1 {m.vorlage.breite_mm + 2} {m.vorlage.hoehe_mm + 2}" aria-hidden="true">
            <MotivVorschau motiv={m} {foto} {sitzung} uid="l-{m.id}" />
          </svg>
        </button>
        <div class="felder">
          <label class="feld">
            <select value={m.vorlage.id} aria-label="Vorlage"
              onchange={(e) => {
                const v = z.vorlagen.find((x) => x.id === e.currentTarget.value);
                if (v) sitzung.motivVorlage(m.id, v);
              }}>
              {#each z.vorlagen as v (v.id)}<option value={v.id}>{v.name}</option>{/each}
              {#if !z.vorlagen.some((v) => v.id === m.vorlage.id)}<option value={m.vorlage.id}>{m.vorlage.name}</option>{/if}
            </select>
          </label>
          <div class="zeile">
            <div class="anzahl" role="group" aria-label="Anzahl">
              <button class="symbol" aria-label="Anzahl verringern" disabled={m.anzahl <= 1}
                onclick={() => sitzung.motivAnzahl(m.id, m.anzahl - 1)}><Symbol name="minus" /></button>
              <output aria-live="polite">{m.anzahl}×</output>
              <button class="symbol" aria-label="Anzahl erhöhen"
                onclick={() => sitzung.motivAnzahl(m.id, m.anzahl + 1)}><Symbol name="plus" /></button>
            </div>
            {#if auf(m) < m.anzahl}
              <span class="warnung">{m.anzahl - auf(m)} passt nicht</span>
            {/if}
            <button class="leise klein-knopf" title="So viele Kopien wie auf den Bogen passen"
              onclick={() => sitzung.bogenFuellen(m.id)}>Bogen füllen</button>
          </div>
          <label class="feld">
            <span class="klein">Hintergrund</span>
            <select value={hintergrundWert(m.hintergrund)} disabled={status !== 'fertig'}
              aria-describedby={status !== 'fertig' ? `status-${m.id}` : undefined}
              onchange={(e) => {
                const h = hintergruende.find((x) => x.wert === e.currentTarget.value);
                if (h) sitzung.motivAendern(m.id, { hintergrund: { ...h.h, kante_mm: m.hintergrund.kante_mm } });
              }}>
              {#each hintergruende as h (h.wert)}<option value={h.wert}>{h.text}</option>{/each}
              {#if hintergrundWert(m.hintergrund) === 'eigen'}<option value="eigen">Eigene Farbe</option>{/if}
              {#if m.hintergrund.art === 'transparent'}<option value="transparent">Transparent</option>{/if}
            </select>
          </label>
          {#if status !== 'fertig'}
            <p class="status" class:fehler={status === 'fehler'} id="status-{m.id}">{freistellungText[status]}</p>
          {/if}
          {#if pngFehler[m.id]}
            <p class="png-fehler" role="alert">{pngFehler[m.id]}</p>
          {/if}
        </div>
        <div class="aktionen">
          <button class="symbol leise" aria-label="Bearbeiten" title="Bearbeiten" onclick={() => sitzung.motivBearbeiten(m.id)}><Symbol name="bearbeiten" /></button>
          <button class="symbol leise" aria-label="Duplizieren" title="Duplizieren" onclick={() => sitzung.duplizieren(m.id)}><Symbol name="kopieren" /></button>
          <button class="symbol leise" aria-label="Motiv einzeln exportieren (PNG)" title="Motiv einzeln exportieren (PNG)"
            onclick={() => alsPng(m)}><Symbol name="export" /></button>
          <button class="symbol leise" aria-label="Löschen" title="Löschen" onclick={() => sitzung.loeschen(m.id)}><Symbol name="loeschen" /></button>
        </div>
      </li>
    {/each}
  </ul>
</section>

<style>
  h2 { font-size: 0.8rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-leise); margin-bottom: 10px; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
  .leer { color: var(--text-leise); }
  .motiv {
    display: grid;
    grid-template-columns: 72px 1fr auto;
    gap: 12px;
    padding: 12px;
    background: var(--karte);
    border: 1px solid var(--linie);
    border-radius: var(--radius);
    align-items: start;
  }
  .vorschau { width: 72px; height: 72px; padding: 4px; border-radius: var(--radius-klein); }
  .vorschau svg { width: 100%; height: 100%; }
  .felder { display: grid; gap: 8px; min-width: 0; }
  .feld { display: grid; gap: 2px; }
  .feld select { width: 100%; }
  .klein { font-size: 0.8rem; color: var(--text-leise); }
  .zeile { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .anzahl {
    display: inline-flex;
    align-items: center;
    border: 1px solid var(--linie-stark);
    border-radius: var(--radius-klein);
    background: var(--karte);
  }
  .anzahl button { border: 0; background: transparent; min-height: 42px; }
  .anzahl output { min-width: 3ch; text-align: center; font-weight: 600; }
  .klein-knopf { font-size: 0.85rem; }
  .png-fehler { font-size: 0.85rem; color: var(--warn); }
  .warnung { color: var(--warn); font-size: 0.85rem; font-weight: 600; }
  .status { font-size: 0.85rem; color: var(--text-leise); display: flex; align-items: center; gap: 6px; }
  .status::before {
    content: '';
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: currentColor;
    opacity: 0.6;
    animation: pulsieren 1.4s ease-in-out infinite;
  }
  .status.fehler { color: var(--warn); }
  .status.fehler::before { animation: none; opacity: 1; }
  .aktionen { display: grid; gap: 2px; }
  @keyframes pulsieren { 50% { opacity: 0.15; } }
</style>
