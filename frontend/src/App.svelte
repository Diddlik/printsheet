<script lang="ts">
  import { createApi } from './lib/api';
  import { createSitzung, EMPFOHLEN_MM, type Sitzung } from './lib/sitzung';
  import BogenEinstellungen from './lib/BogenEinstellungen.svelte';
  import BogenVorschau from './lib/BogenVorschau.svelte';
  import Editor from './lib/Editor.svelte';
  import ExportDialog from './lib/ExportDialog.svelte';
  import Verwaltung from './lib/Verwaltung.svelte';
  import FotoListe from './lib/FotoListe.svelte';
  import Hochladen from './lib/Hochladen.svelte';
  import MotivListe from './lib/MotivListe.svelte';
  import Symbol from './lib/Symbol.svelte';

  // Die Sitzung braucht die API, die API die Sitzungs-ID: deshalb die späte Bindung.
  const api = createApi(() => sitzung.sitzungId());
  const sitzung: Sitzung = createSitzung(api, localStorage);

  let server = $state('Verbinde …');
  let serverOk = $state(false);
  let ladefehler = $state('');
  api.health()
    .then((h) => { server = `Server bereit (${h.gpu})`; serverOk = true; })
    .catch(() => (server = 'Server nicht erreichbar'));
  sitzung.laden().catch(() => (ladefehler = 'Vorlagen und Bögen konnten nicht geladen werden.'));

  const z = $derived($sitzung);
  const editorMotiv = sitzung.editorMotiv;
  const exportDialog = sitzung.exportDialog;
  let verwaltung = $state(false);
  const start = $derived(!z.fotos.length && !z.motive.length);
  const ueberzaehlig = $derived(z.ueberlauf.reduce((s, u) => s + u.anzahl, 0));
  const abstaendeKnapp = $derived(z.rand_mm < EMPFOHLEN_MM || z.abstand_mm < EMPFOHLEN_MM);
  const exportGesperrt = $derived(!z.motive.length || ueberzaehlig > 0 || !z.kopien.length);
  const groessererBogenMoeglich = $derived(
    !!z.bogen && z.boegen.some((b) => b.breite_mm * b.hoehe_mm > z.bogen!.breite_mm * z.bogen!.hoehe_mm),
  );

  function tasten(e: KeyboardEvent) {
    const ziel = e.target as HTMLElement;
    if (!(e.ctrlKey || e.metaKey) || ziel.matches('input, select, textarea')) return;
    const taste = e.key.toLowerCase();
    if (taste === 'z' && !e.shiftKey) { e.preventDefault(); sitzung.zurueck(); }
    else if (taste === 'y' || (taste === 'z' && e.shiftKey)) { e.preventDefault(); sitzung.vor(); }
  }
  // Fotos lassen sich überall im Fenster ablegen.
  function ablegen(e: DragEvent) {
    if (!e.dataTransfer?.files.length) return;
    e.preventDefault();
    sitzung.hochladen([...e.dataTransfer.files]);
  }
</script>

<svelte:window onkeydown={tasten} ondragover={(e) => e.preventDefault()} ondrop={ablegen} />

<div class="app" class:start>
  <header>
    <div class="marke">
      <h1>printsheet</h1>
      <span class="server" class:ok={serverOk} title={server}><span class="punkt" aria-hidden="true"></span>{server}</span>
    </div>
    <nav aria-label="Bearbeiten">
      <button class="symbol leise" aria-label="Rückgängig" title="Rückgängig (Strg+Z)" disabled={!z.kannZurueck} onclick={sitzung.zurueck}><Symbol name="zurueck" /></button>
      <button class="symbol leise" aria-label="Wiederholen" title="Wiederholen (Strg+Y)" disabled={!z.kannVor} onclick={sitzung.vor}><Symbol name="vor" /></button>
      <button class="leise" onclick={() => (verwaltung = true)} aria-label="Vorlagen und Bögen" title="Vorlagen und Bögen"><Symbol name="anordnen" /><span class="text">Vorlagen</span></button>
      <button class="leise" onclick={sitzung.neu} disabled={start}><Symbol name="neu" /><span class="text">Neu</span></button>
      <button class="primaer" onclick={sitzung.exportOeffnen} disabled={exportGesperrt}
        aria-describedby={ueberzaehlig ? 'ueberlauf-text' : undefined}><Symbol name="export" />Exportieren</button>
    </nav>
  </header>

  {#if ladefehler}
    <p class="ladefehler" role="alert">{ladefehler} Ist der Server erreichbar?</p>
  {/if}

  {#if start}
    <main class="startseite">
      <div class="einladung">
        <Hochladen hochladen={sitzung.hochladen} gross />
        {#each z.uploads as u (u.id)}
          <p class="upload-zeile" class:fehler={u.fehler}>
            <span>{u.name}</span>
            {#if u.fehler}
              <span role="alert">{u.fehler}</span>
              <button class="leise" onclick={() => sitzung.uploadVerwerfen(u.id)}>Schließen</button>
            {:else}
              <progress max="1" value={u.fortschritt} aria-label="Upload {u.name}"></progress>
            {/if}
          </p>
        {/each}
        <p class="hinweis">Bogen {z.bogen?.name ?? '10×15'} hochkant · Rand und Abstand 3 mm · alles lässt sich danach ändern</p>
      </div>
    </main>
  {:else}
    <main class="arbeitsbereich">
      <div class="buehne">
        {#if ueberzaehlig || abstaendeKnapp}
          <div class="meldungen">
          {#if ueberzaehlig}
            <div class="ueberlauf" role="alert">
              <p id="ueberlauf-text">
                <strong>{ueberzaehlig === 1 ? '1 Kopie passt' : `${ueberzaehlig} Kopien passen`} nicht auf den Bogen.</strong>
                Export ist gesperrt, bis das gelöst ist.
              </p>
              <div class="loesungen">
                <button onclick={sitzung.ueberlaufVerringern}>Anzahl verringern</button>
                <button onclick={sitzung.groessererBogen} disabled={!groessererBogenMoeglich}>Größerer Bogen</button>
                <button onclick={sitzung.drehen}><Symbol name="drehen" />Bogen drehen</button>
                {#if z.rand_mm > 0 || z.abstand_mm > 0}
                  <button onclick={() => sitzung.abstaende(0, 0)}>Ohne Rand und Abstand</button>
                {/if}
              </div>
            </div>
          {/if}
          {#if abstaendeKnapp}
            <div class="knapp" role="status">
              <p>
                <strong>Rand oder Abstand unter {EMPFOHLEN_MM} mm.</strong>
                Der Drucker schneidet am Rand womöglich etwas ab, eng liegende Kopien lassen sich schwerer ausschneiden.
              </p>
              <button onclick={() => sitzung.abstaende(EMPFOHLEN_MM, EMPFOHLEN_MM)}>Wieder {EMPFOHLEN_MM} mm</button>
            </div>
          {/if}
          </div>
        {/if}
        {#if z.bogen}
          <div class="vorschau">
            <BogenVorschau {sitzung} {z} />
          </div>
        {/if}
      </div>
      <aside aria-label="Fotos, Motive und Bogen">
        <MotivListe {sitzung} {z} />
        <BogenEinstellungen {sitzung} {z} />
        <FotoListe {sitzung} {z} />
      </aside>
    </main>
  {/if}

  <!-- Overlays aus Ticket 09 (Editor: $editorMotiv) und Ticket 10 (Export-Dialog: $exportDialog) werden hier eingehängt. -->
  {#if $editorMotiv && z.motive.some((m) => m.id === $editorMotiv)}
    {#key $editorMotiv}<Editor {sitzung} {api} {z} motivId={$editorMotiv} />{/key}
  {/if}
  {#if $exportDialog}<ExportDialog {api} {sitzung} />{/if}
  {#if verwaltung}<Verwaltung {api} {sitzung} {z} schliessen={() => (verwaltung = false)} />{/if}
</div>

<style>
  .app {
    min-height: 100dvh;
    display: flex;
    flex-direction: column;
  }
  main { flex: 1; min-height: 0; }
  header {
    position: sticky;
    top: 0;
    z-index: 10;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px clamp(12px, 3vw, 24px);
    background: rgb(245 243 238 / 88%);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--linie);
  }
  .marke { display: flex; align-items: baseline; gap: 14px; min-width: 0; }
  h1 { font-size: 1.1rem; font-weight: 700; letter-spacing: -0.02em; }
  .server { font-size: 0.8rem; color: var(--text-leise); display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
  .punkt { width: 7px; height: 7px; border-radius: 50%; background: var(--linie-stark); }
  .server.ok .punkt { background: var(--ok); }
  nav { display: flex; align-items: center; gap: 4px; }
  nav .primaer { margin-left: 8px; }

  .ladefehler { margin: 12px clamp(12px, 3vw, 24px) 0; padding: 12px 16px; border-radius: var(--radius-klein); background: var(--warn-hell); color: var(--warn); }

  .startseite { display: grid; place-items: center; padding: 24px clamp(12px, 4vw, 48px) 48px; }
  .einladung { width: min(560px, 100%); display: grid; gap: 14px; }
  .hinweis { text-align: center; font-size: 0.85rem; color: var(--text-leise); }
  .upload-zeile { display: flex; align-items: center; gap: 12px; padding: 8px 12px; border-radius: var(--radius-klein); background: var(--karte); border: 1px solid var(--linie); }
  .upload-zeile progress { flex: 1; accent-color: var(--akzent); }
  .upload-zeile.fehler { color: var(--warn); background: var(--warn-hell); border-color: #f1c9c5; }

  .arbeitsbereich {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 380px;
    min-height: 0;
  }
  /* Am Desktop füllt der Arbeitsbereich genau das Fenster, nur die Seitenleiste scrollt. */
  @media (min-width: 861px) {
    .app:not(.start) { height: 100dvh; }
  }
  .buehne {
    display: grid;
    grid-template-rows: auto 1fr;
    gap: 12px;
    padding: clamp(12px, 3vw, 32px);
    min-height: 0;
  }
  .vorschau {
    grid-row: 2;
    min-height: 0;
    position: relative;
  }
  aside {
    display: grid;
    align-content: start;
    gap: 28px;
    padding: 20px;
    border-left: 1px solid var(--linie);
    background: var(--flaeche);
    overflow-y: auto;
    min-height: 0;
  }
  .meldungen { grid-row: 1; display: grid; gap: 8px; }
  .ueberlauf {
    display: grid;
    gap: 10px;
    padding: 12px 14px;
    border-radius: var(--radius);
    background: var(--warn-hell);
    border: 1px solid #f1c9c5;
    color: var(--warn);
  }
  .ueberlauf p { color: var(--text); }
  .ueberlauf strong { color: var(--warn); }
  .knapp {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 14px;
    padding: 10px 14px;
    border-radius: var(--radius);
    border: 1px solid var(--linie);
    background: var(--flaeche);
  }
  .knapp p { flex: 1 1 280px; }
  .loesungen { display: flex; flex-wrap: wrap; gap: 8px; }

  @media (max-width: 860px) {
    .arbeitsbereich { grid-template-columns: 1fr; }
    .vorschau { height: min(58dvh, 560px); }
    aside { border-left: 0; border-top: 1px solid var(--linie); overflow: visible; padding: 16px 12px 32px; }
    .server, .text { display: none; }
  }
</style>
