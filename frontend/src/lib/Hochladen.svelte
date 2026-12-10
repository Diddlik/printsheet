<script lang="ts">
  // Upload-Fläche: Ziehen und Ablegen, Datei wählen, auf dem Handy direkt die Kamera.
  import Symbol from './Symbol.svelte';

  let { hochladen, gross = false }: { hochladen: (fotos: File[]) => void; gross?: boolean } = $props();
  let drueber = $state(false);
  const typen = 'image/jpeg,image/png,image/heic,image/heif,.heic,.heif';

  function gewaehlt(e: Event) {
    const eingabe = e.currentTarget as HTMLInputElement;
    if (eingabe.files?.length) hochladen([...eingabe.files]);
    eingabe.value = '';
  }
  function abgelegt(e: DragEvent) {
    e.preventDefault();
    e.stopPropagation(); // sonst lädt der Fenster-Handler in App.svelte dieselben Dateien ein zweites Mal hoch
    drueber = false;
    if (e.dataTransfer?.files.length) hochladen([...e.dataTransfer.files]);
  }
</script>

<div
  class="flaeche"
  class:gross
  class:drueber
  role="group"
  aria-label="Fotos hochladen"
  ondragover={(e) => { e.preventDefault(); drueber = true; }}
  ondragleave={() => (drueber = false)}
  ondrop={abgelegt}
>
  {#if gross}
    <div class="symbol"><Symbol name="hochladen" groesse={32} /></div>
    <h2>Foto hierher ziehen</h2>
    <p class="leise">JPG, PNG oder HEIC. Das Foto liegt danach sofort auf dem Bogen.</p>
  {/if}
  <div class="knoepfe">
    <label class="knopf primaer">
      <Symbol name="hochladen" />
      <span>{gross ? 'Foto auswählen' : 'Foto hinzufügen'}</span>
      <input class="unsichtbar" type="file" accept={typen} multiple onchange={gewaehlt} />
    </label>
    <label class="knopf kamera">
      <Symbol name="kamera" />
      <span>Kamera</span>
      <input class="unsichtbar" type="file" accept="image/*" capture="environment" aria-label="Mit der Kamera aufnehmen" onchange={gewaehlt} />
    </label>
  </div>
</div>

<style>
  .flaeche {
    border: 1.5px dashed var(--linie-stark);
    border-radius: var(--radius);
    padding: 12px;
    display: grid;
    gap: 8px;
    transition: border-color 120ms, background 120ms;
  }
  .flaeche.gross {
    justify-items: center;
    text-align: center;
    gap: 12px;
    padding: clamp(32px, 8vw, 72px) 24px;
    background: var(--flaeche);
  }
  .flaeche.drueber {
    border-color: var(--akzent);
    background: var(--akzent-hell);
  }
  .symbol {
    width: 64px;
    height: 64px;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--akzent-hell);
    color: var(--akzent);
    margin-bottom: 4px;
  }
  h2 { font-size: 1.35rem; font-weight: 600; letter-spacing: -0.01em; }
  .leise { color: var(--text-leise); max-width: 34ch; }
  .knoepfe { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
  .gross .knoepfe { margin-top: 8px; }
  .knopf {
    min-height: var(--ziel);
    padding: 0 18px;
    border-radius: var(--radius-klein);
    border: 1px solid var(--linie-stark);
    background: var(--karte);
    display: inline-flex;
    align-items: center;
    gap: 8px;
    cursor: pointer;
    position: relative;
  }
  .knopf.primaer { background: var(--akzent); border-color: var(--akzent); color: var(--akzent-text); font-weight: 600; }
  .knopf:focus-within { box-shadow: var(--fokus); }
  /* Die Kamera gibt es nur auf Touch-Geräten, am PC öffnet der Knopf nur die Dateiauswahl. */
  @media (pointer: fine) {
    .kamera { display: none; }
  }
</style>
