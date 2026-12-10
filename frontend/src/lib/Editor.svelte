<script lang="ts">
  // Zuschnitt-Editor (Ticket 09): Die Form der Vorlage steht fest in der Mitte, das Foto bewegt sich darunter.
  // Konva zeichnet Foto und Abdunklung, die Gesten rechnen über die reinen Funktionen in ausschnitt.ts.
  // Innerhalb der Form zeigt MotivVorschau Hintergrund und Anpassung genau wie im Bogen.
  import Konva from 'konva';
  import { onMount, untrack } from 'svelte';
  import type { Anpassung, Api, Ausschnitt, Hintergrund, Motiv } from './api';
  import type { Ansicht, Sitzung } from './sitzung';
  import { formPfad } from './form';
  import { bewegen, bildAttribute, dpi, normalisieren, passHilfslinien, zoomen, type Punkt } from './ausschnitt';
  import { EIGENE_FARBE, FARBVORGABEN, KANTE_MM, STAERKE_MM } from './hintergrund';
  import { auto, histogrammVon, neutral, NEUTRAL, voll } from './anpassung';
  import MotivVorschau from './MotivVorschau.svelte';
  import Symbol from './Symbol.svelte';

  let { sitzung, api, z, motivId }: {
    sitzung: Sitzung; api: Pick<Api, 'ausrichtung'>; z: Ansicht; motivId: string;
  } = $props();

  const MIN_DPI = 300;
  const FEIN = 15; // ± Grad am Regler
  const statusText = { wartet: 'Freistellung wartet …', laeuft: 'Freistellung läuft …', fehler: 'Freistellung fehlgeschlagen. Nur der Original-Hintergrund ist möglich.', fertig: '' };

  // Das Motiv ist beim Öffnen vorhanden (App prüft das); Änderungen von außen übernimmt der Editor nicht.
  const motiv = untrack(() => z.motive.find((m) => m.id === motivId)!);
  const v = motiv.vorlage;
  const foto = $derived(z.fotos.find((f) => f.id === motiv.foto_id));
  const fertig = $derived(foto?.freistellung === 'fertig');

  let a = $state<Ausschnitt>(structuredClone(motiv.ausschnitt));
  let h = $state<Hintergrund>(structuredClone(motiv.hintergrund));
  let p = $state<Anpassung>(voll(motiv.anpassung));
  let verlauf = $state<{ a: Ausschnitt; h: Hintergrund; p: Anpassung }[]>([]);
  let zuletzt = 0;
  let vorher = $state(false);
  let hilfslinien = $state(true);
  let ausrichten = $state<'' | 'laeuft' | 'fehler'>('');

  /** Rückgängig-Punkt. `gedrosselt` fasst fortlaufende Eingaben (Regler, Mausrad) zu einem Schritt zusammen. */
  function merken(gedrosselt = false) {
    const jetzt = Date.now();
    if (!gedrosselt || jetzt - zuletzt > 600) verlauf.push({ a: $state.snapshot(a), h: $state.snapshot(h), p: $state.snapshot(p) });
    zuletzt = jetzt;
  }
  function zurueck() {
    const s = verlauf.pop();
    if (s) ({ a, h, p } = s);
  }

  // Bühne: Größe, Bildschirm-Pixel pro mm (k) und Mitte der Form.
  let buehne: HTMLDivElement;
  let leinwand: HTMLDivElement;
  let breite = $state(0), hoehe = $state(0);
  const rand = $derived(breite < 600 ? 20 : 48);
  const k = $derived(Math.max(0.01, Math.min((breite - 2 * rand) / v.breite_mm, (hoehe - 2 * rand) / v.hoehe_mm)));
  const mitte = $derived({ x: breite / 2, y: hoehe / 2 });
  const form = $derived({ x: mitte.x - (v.breite_mm * k) / 2, y: mitte.y - (v.hoehe_mm * k) / 2, w: v.breite_mm * k, h: v.hoehe_mm * k });

  const winkelBasis = $derived(Math.round(a.winkel / 90) * 90);
  const fein = $derived(+(a.winkel - winkelBasis).toFixed(1));
  const aufloesung = $derived(Math.round(dpi(a)));
  const hilfe = $derived(v.regel === 'pass_de' ? passHilfslinien(v) : null);
  const hintergrundAktiv = $derived(fertig && h.art !== 'original');
  const vergleichbar = $derived(hintergrundAktiv || !neutral(p));
  const zeigeVorschau = $derived(vergleichbar && !vorher);
  const geaendert = $derived(
    JSON.stringify(a) !== JSON.stringify(motiv.ausschnitt) || JSON.stringify(h) !== JSON.stringify(motiv.hintergrund)
      || JSON.stringify(p) !== JSON.stringify(voll(motiv.anpassung)),
  );

  let stage: Konva.Stage, schicht: Konva.Layer, bild: Konva.Image;
  let vorschauBild = $state<HTMLImageElement | null>(null);


  onMount(() => {
    const vorherFokus = document.activeElement as HTMLElement | null;
    stage = new Konva.Stage({ container: leinwand, width: breite, height: hoehe });
    schicht = new Konva.Layer({ listening: false });
    bild = new Konva.Image({ image: undefined });
    const abdunkeln = new Konva.Shape({
      sceneFunc(kontext) {
        const c = kontext._context;
        const kontur = new Path2D(formPfad(v, k, form.x, form.y)); // Form in Bühnen-Pixeln
        const flaeche = new Path2D();
        flaeche.rect(0, 0, stage.width(), stage.height());
        flaeche.addPath(kontur);
        c.fillStyle = 'rgb(20 19 17 / 62%)';
        c.fill(flaeche, 'evenodd');
        c.strokeStyle = 'rgb(255 255 255 / 90%)';
        c.lineWidth = 1.5;
        c.stroke(kontur);
      },
    });
    schicht.add(bild, abdunkeln);
    stage.add(schicht);
    if (foto) {
      sitzung.bild(foto.id, 'vorschau').then((url) => {
        const img = new Image();
        img.onload = () => { bild.image(img); schicht.batchDraw(); vorschauBild = img; };
        img.src = url;
      });
    }
    // Mausrad nicht passiv, damit die Seite nicht mitscrollt.
    const rad = (e: WheelEvent) => {
      e.preventDefault();
      merken(true);
      a = zoomen(a, Math.exp(-e.deltaY * 0.0015), relativ(e), k);
    };
    buehne.addEventListener('wheel', rad, { passive: false });
    buehne.focus();
    return () => {
      buehne.removeEventListener('wheel', rad);
      stage.destroy();
      vorherFokus?.focus();
    };
  });

  $effect(() => {
    if (!foto || !stage) return;
    stage.size({ width: breite, height: hoehe });
    (bild as Konva.Node).setAttrs(bildAttribute(a, foto.vorschau_skala, k, mitte));
    schicht.batchDraw();
  });

  // Gesten mit Pointer Events: ein Finger/Maus zieht, zwei Finger zoomen und drehen.
  const zeiger = new Map<number, Punkt>();
  function relativ(e: { clientX: number; clientY: number }): Punkt {
    const r = buehne.getBoundingClientRect();
    return { x: e.clientX - r.left - mitte.x, y: e.clientY - r.top - mitte.y };
  }
  function runter(e: PointerEvent) {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    buehne.setPointerCapture(e.pointerId);
    if (!zeiger.size) merken();
    zeiger.set(e.pointerId, relativ(e));
  }
  function ziehen(e: PointerEvent) {
    if (!zeiger.has(e.pointerId)) return;
    const alt = [...zeiger.values()];
    zeiger.set(e.pointerId, relativ(e));
    a = bewegen(a, alt, [...zeiger.values()], k);
  }
  const loslassen = (e: PointerEvent) => zeiger.delete(e.pointerId);

  function buehneTaste(e: KeyboardEvent) {
    const schritt = (e.shiftKey ? 5 : 1) * k; // 1 mm bzw. 5 mm
    const richtung: Record<string, Punkt> = {
      ArrowLeft: { x: -schritt, y: 0 }, ArrowRight: { x: schritt, y: 0 },
      ArrowUp: { x: 0, y: -schritt }, ArrowDown: { x: 0, y: schritt },
    };
    if (richtung[e.key]) {
      merken(true);
      a = bewegen(a, [{ x: 0, y: 0 }], [richtung[e.key]], k);
    } else if (e.key === '+' || e.key === '-') {
      merken(true);
      a = zoomen(a, e.key === '+' ? 1.1 : 1 / 1.1, { x: 0, y: 0 }, k);
    } else return;
    e.preventDefault();
  }

  function drehen(winkel: number) {
    a = { ...a, winkel: normalisieren(winkel) };
  }

  /** Neuer Hintergrund; der weiche Rand bleibt beim Wechsel der Art erhalten. */
  function hintergrund(neu: Hintergrund) {
    merken(true);
    h = { kante_mm: h.kante_mm, ...neu };
  }

  async function automatisch() {
    if (!foto) return;
    ausrichten = 'laeuft';
    try {
      const neu = await api.ausrichtung(foto.id, v);
      merken();
      a = neu;
      ausrichten = '';
    } catch {
      ausrichten = 'fehler';
    }
  }

  const REGLER: { feld: keyof Anpassung; text: string; min: number }[] = [
    { feld: 'helligkeit', text: 'Helligkeit', min: -100 },
    { feld: 'kontrast', text: 'Kontrast', min: -100 },
    { feld: 'schatten', text: 'Schatten', min: -100 },
    { feld: 'lichter', text: 'Lichter', min: -100 },
    { feld: 'saettigung', text: 'Sättigung', min: -100 },
    { feld: 'waerme', text: 'Wärme', min: -100 },
    { feld: 'schaerfe', text: 'Schärfe', min: 0 },
  ];
  function anpassen(neu: Partial<Anpassung>, gedrosselt = true) {
    merken(gedrosselt);
    p = { ...p, ...neu };
  }
  function autoAnpassen() {
    if (vorschauBild) anpassen(auto(histogrammVon(vorschauBild), p), false);
  }

  const schliessen = () => sitzung.editorMotiv.set(null);
  function uebernehmen() {
    if (geaendert) {
      sitzung.motivAendern(motivId, {
        ausschnitt: $state.snapshot(a), hintergrund: $state.snapshot(h), anpassung: neutral(p) ? undefined : $state.snapshot(p),
      });
    }
    schliessen();
  }

  // Tasten im Editor vor der App abfangen (Capture), damit Strg+Z hier und nicht im Bogen wirkt.
  function tasten(e: KeyboardEvent) {
    if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); schliessen(); return; }
    const ziel = e.target as HTMLElement;
    if (!(e.ctrlKey || e.metaKey) || ziel.matches('input[type="number"], input[type="text"], textarea')) return;
    const taste = e.key.toLowerCase();
    if (taste === 'z' && !e.shiftKey) { e.preventDefault(); e.stopImmediatePropagation(); zurueck(); }
    else if (taste === 'y' || taste === 'z') { e.preventDefault(); e.stopImmediatePropagation(); }
    else if (taste === 'enter') { e.preventDefault(); e.stopImmediatePropagation(); uebernehmen(); }
  }
  $effect(() => {
    window.addEventListener('keydown', tasten, true);
    return () => window.removeEventListener('keydown', tasten, true);
  });

  const fmt = (x: number) => x.toLocaleString('de-DE', { maximumFractionDigits: 1 });
  const hgWahl = $derived(
    h.art === 'farbe' ? (FARBVORGABEN.find((p) => p.farbe === h.farbe)?.farbe ?? 'eigen') : h.art,
  );
</script>

<div class="overlay" role="presentation">
  <div class="editor" role="dialog" aria-modal="true" aria-labelledby="editor-titel">
    <header>
      <button class="leise" onclick={schliessen}>Abbrechen</button>
      <h2 id="editor-titel">{v.name}</h2>
      <div class="kopf-aktionen">
        <button class="symbol leise" aria-label="Rückgängig" title="Rückgängig (Strg+Z)" disabled={!verlauf.length} onclick={zurueck}><Symbol name="zurueck" /></button>
        <button class="primaer" onclick={uebernehmen}>Übernehmen</button>
      </div>
    </header>

    <!-- Die Bühne ist ein eigenes Bedienelement (Gesten und Pfeiltasten), deshalb role="application". -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <div
      class="buehne"
      bind:this={buehne}
      bind:clientWidth={breite}
      bind:clientHeight={hoehe}
      role="application"
      aria-label="Ausschnitt. Ziehen zum Verschieben, Mausrad oder zwei Finger zum Zoomen und Drehen. Pfeiltasten verschieben, Plus und Minus zoomen."
      aria-describedby="dpi-anzeige"
      tabindex="0"
      onpointerdown={runter}
      onpointermove={ziehen}
      onpointerup={loslassen}
      onpointercancel={loslassen}
      onkeydown={buehneTaste}
    >
      <div class="leinwand" bind:this={leinwand}></div>
      {#if foto && breite > 0}
        <svg class="ueber-form" style="left: {form.x}px; top: {form.y}px; width: {form.w}px; height: {form.h}px"
          viewBox="0 0 {v.breite_mm} {v.hoehe_mm}" aria-hidden="true">
          {#if zeigeVorschau}
            <MotivVorschau motiv={{ ...motiv, ausschnitt: a, hintergrund: hintergrundAktiv ? h : { art: 'original' }, anpassung: p } satisfies Motiv}
              {foto} {sitzung} uid="editor" kontur="transparent" />
          {/if}
          {#if hilfe && hilfslinien}
            <g class="hilfe">
              <rect class="band" x="0" y={hilfe.scheitel[0]} width={v.breite_mm} height={hilfe.scheitel[1] - hilfe.scheitel[0]} />
              <rect class="band" x="0" y={hilfe.kinn[0]} width={v.breite_mm} height={hilfe.kinn[1] - hilfe.kinn[0]} />
              <line class="augen" x1="0" x2={v.breite_mm} y1={hilfe.augen_y} y2={hilfe.augen_y} />
              <line class="mitte" x1={hilfe.mitte_x} x2={hilfe.mitte_x} y1="0" y2={v.hoehe_mm} />
            </g>
          {/if}
        </svg>
      {/if}
      {#if vergleichbar}
        <button class="vergleich" aria-pressed={vorher} onpointerdown={(e) => e.stopPropagation()} onclick={() => (vorher = !vorher)}>
          Vorher
        </button>
      {/if}
      <p class="dpi" class:warn={aufloesung < MIN_DPI} id="dpi-anzeige" aria-live="polite">
        {aufloesung} dpi{#if aufloesung < MIN_DPI}<span> · unter {MIN_DPI} dpi, im Druck unscharf. Weniger zoomen.</span>{/if}
      </p>
    </div>

    <div class="panel">
      <section aria-labelledby="ausschnitt-titel">
        <h3 id="ausschnitt-titel">Ausschnitt</h3>
        <button class="breit" onclick={automatisch} disabled={ausrichten === 'laeuft' || !foto}>
          <Symbol name="ausrichten" />{ausrichten === 'laeuft' ? 'Richte aus …' : 'Automatisch ausrichten'}
        </button>
        {#if ausrichten === 'fehler'}
          <p class="fehler" role="alert">Ausrichten hat nicht geklappt. Bitte von Hand anpassen.</p>
        {:else if foto && !foto.gesicht}
          <p class="leise-text">Kein Gesicht erkannt: Automatisch setzt den Ausschnitt mittig.</p>
        {/if}

        <div class="drehen">
          <span class="klein" id="drehen-titel">Drehen</span>
          <div class="zeile">
            <button class="symbol" aria-label="90° gegen den Uhrzeigersinn" title="90° nach links"
              onclick={() => { merken(); drehen(a.winkel - 90); }}><Symbol name="drehenLinks" /></button>
            <input type="range" min={-FEIN} max={FEIN} step="0.1" value={fein} aria-labelledby="drehen-titel"
              aria-valuetext="{fmt(fein)} Grad"
              oninput={(e) => { merken(true); drehen(winkelBasis + +e.currentTarget.value); }}
              ondblclick={() => { merken(); drehen(winkelBasis); }} />
            <button class="symbol" aria-label="90° im Uhrzeigersinn" title="90° nach rechts"
              onclick={() => { merken(); drehen(a.winkel + 90); }}><Symbol name="drehen" /></button>
          </div>
          <div class="zeile zwischen">
            <output class="klein">{fein > 0 ? '+' : ''}{fmt(fein)}°{#if winkelBasis} · gesamt {fmt(a.winkel)}°{/if}</output>
            <button class="leise klein-knopf" disabled={fein === 0} onclick={() => { merken(); drehen(winkelBasis); }}>Gerade</button>
          </div>
        </div>

        {#if hilfe}
          <label class="schalter">
            <input type="checkbox" bind:checked={hilfslinien} />
            Hilfslinien: Scheitel und Kinn in den Bändern (Kopfhöhe 32–36 mm), Augen auf der Linie
          </label>
        {/if}
      </section>

      <section aria-labelledby="bild-titel">
        <h3 id="bild-titel">Bild</h3>
        <div class="zeile schnell">
          <button class="klein-knopf" onclick={autoAnpassen} disabled={!vorschauBild}><Symbol name="ausrichten" />Auto</button>
          <button class="klein-knopf" aria-pressed={p.saettigung === -1} onclick={() => anpassen({ saettigung: p.saettigung === -1 ? 0 : -1 }, false)}>Schwarzweiß</button>
          <button class="leise klein-knopf" disabled={neutral(p)} onclick={() => anpassen(NEUTRAL, false)}>Zurücksetzen</button>
        </div>
        {#each REGLER as r (r.feld)}
          <label class="regler">
            <span class="zeile zwischen klein"><span>{r.text}</span><output>{Math.round(p[r.feld] * 100)}</output></span>
            <input type="range" min={r.min} max="100" step="1" value={Math.round(p[r.feld] * 100)}
              aria-valuetext="{r.text} {Math.round(p[r.feld] * 100)}"
              oninput={(e) => anpassen({ [r.feld]: +e.currentTarget.value / 100 })}
              ondblclick={() => anpassen({ [r.feld]: 0 }, false)} />
          </label>
        {/each}
      </section>

      <section aria-labelledby="hg-titel">
        <h3 id="hg-titel">Hintergrund</h3>
        <fieldset disabled={!fertig} aria-describedby={fertig ? undefined : 'hg-status'}>
          <legend class="unsichtbar">Hintergrund wählen</legend>
          <div class="wahl">
            <label class:aktiv={hgWahl === 'original'}>
              <input type="radio" name="hg" checked={hgWahl === 'original'} onchange={() => hintergrund({ art: 'original' })} />
              <span class="muster original"></span>Original
            </label>
            {#each FARBVORGABEN as p (p.farbe)}
              <label class:aktiv={hgWahl === p.farbe}>
                <input type="radio" name="hg" checked={hgWahl === p.farbe} onchange={() => hintergrund({ art: 'farbe', farbe: p.farbe })} />
                <span class="muster" style="background: {p.farbe}"></span>{p.text}
              </label>
            {/each}
            <label class:aktiv={hgWahl === 'eigen'}>
              <input type="radio" name="hg" checked={hgWahl === 'eigen'}
                onchange={() => hintergrund({ art: 'farbe', farbe: hgWahl === 'eigen' ? h.farbe : EIGENE_FARBE })} />
              <span class="muster" style="background: {hgWahl === 'eigen' ? h.farbe : EIGENE_FARBE}"></span>Farbe
            </label>
            <label class:aktiv={hgWahl === 'unscharf'}>
              <input type="radio" name="hg" checked={hgWahl === 'unscharf'}
                onchange={() => hintergrund({ art: 'unscharf', staerke: STAERKE_MM })} />
              <span class="muster unscharf"></span>Unscharf
            </label>
          </div>
          {#if hgWahl === 'eigen'}
            <label class="zeile">
              <input type="color" value={h.farbe} oninput={(e) => hintergrund({ art: 'farbe', farbe: e.currentTarget.value })} />
              <span class="klein">Eigene Farbe {h.farbe}</span>
            </label>
          {:else if h.art === 'unscharf'}
            <label class="regler">
              <span class="klein">Stärke {fmt(h.staerke ?? STAERKE_MM)} mm</span>
              <input type="range" min="0.2" max="4" step="0.1" value={h.staerke ?? STAERKE_MM}
                oninput={(e) => hintergrund({ art: 'unscharf', staerke: +e.currentTarget.value })} />
            </label>
          {/if}
          {#if h.art !== 'original'}
            <label class="regler">
              <span class="klein">Kante weich {fmt(h.kante_mm ?? KANTE_MM)} mm</span>
              <input type="range" min="0" max="2" step="0.1" value={h.kante_mm ?? KANTE_MM}
                oninput={(e) => hintergrund({ ...h, kante_mm: +e.currentTarget.value })} />
            </label>
          {/if}
        </fieldset>
        {#if !fertig}
          <p class="status" class:fehler={foto?.freistellung === 'fehler'} id="hg-status">{statusText[foto?.freistellung ?? 'wartet']}</p>
        {/if}
      </section>
    </div>
  </div>
</div>

<style>
  .overlay {
    position: fixed;
    inset: 0;
    z-index: 50;
    display: grid;
    place-items: center;
    background: rgb(20 19 17 / 55%);
  }
  .editor {
    width: min(1180px, calc(100vw - 48px));
    height: min(840px, calc(100dvh - 48px));
    display: grid;
    grid-template-columns: minmax(0, 1fr) 340px;
    grid-template-rows: auto minmax(0, 1fr);
    background: var(--karte);
    border-radius: var(--radius);
    overflow: hidden;
    box-shadow: 0 24px 64px rgb(20 19 17 / 35%);
  }
  header {
    grid-column: 1 / -1;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 8px 12px;
    border-bottom: 1px solid var(--linie);
  }
  h2 { font-size: 1rem; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .kopf-aktionen { display: flex; gap: 4px; align-items: center; }

  .buehne {
    position: relative;
    background: #2a2824;
    overflow: hidden;
    touch-action: none;
    user-select: none;
    cursor: grab;
    min-height: 0;
  }
  .buehne:active { cursor: grabbing; }
  .buehne:focus-visible { box-shadow: inset var(--fokus); }
  .leinwand { position: absolute; inset: 0; }
  .ueber-form { position: absolute; pointer-events: none; overflow: visible; }
  .hilfe .band { fill: rgb(120 200 190 / 22%); stroke: rgb(160 230 220 / 85%); stroke-width: 1; stroke-dasharray: 4 3; vector-effect: non-scaling-stroke; }
  .hilfe line { stroke-width: 1; vector-effect: non-scaling-stroke; }
  .hilfe .augen { stroke: rgb(255 214 102 / 95%); }
  .hilfe .mitte { stroke: rgb(255 255 255 / 60%); stroke-dasharray: 3 4; }
  .dpi {
    position: absolute;
    left: 12px;
    bottom: 12px;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgb(20 19 17 / 70%);
    color: #fff;
    font-size: 0.85rem;
    font-weight: 600;
    pointer-events: none;
  }
  .dpi.warn { background: var(--warn); }
  .vergleich {
    position: absolute;
    right: 12px;
    top: 12px;
    min-height: 36px;
    padding: 0 14px;
    border: 0;
    border-radius: 999px;
    background: rgb(20 19 17 / 70%);
    color: #fff;
    font-size: 0.85rem;
    font-weight: 600;
  }
  .vergleich[aria-pressed='true'] { background: #fff; color: #1e1c19; }
  .schnell { flex-wrap: wrap; }
  .regler output { font-variant-numeric: tabular-nums; color: var(--text); }
  .dpi span { font-weight: 400; }

  .panel {
    display: grid;
    align-content: start;
    gap: 28px;
    padding: 20px;
    overflow-y: auto;
    background: var(--flaeche);
    border-left: 1px solid var(--linie);
  }
  section { display: grid; gap: 12px; }
  h3 { font-size: 0.8rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-leise); }
  .breit { width: 100%; }
  .zeile { display: flex; align-items: center; gap: 8px; }
  .zwischen { justify-content: space-between; }
  .drehen { display: grid; gap: 6px; }
  .drehen input[type='range'] { flex: 1; }
  input[type='range'] { accent-color: var(--akzent); min-height: var(--ziel); }
  .klein { font-size: 0.85rem; color: var(--text-leise); }
  .klein-knopf { min-height: 36px; padding: 0 10px; font-size: 0.85rem; }
  .leise-text { font-size: 0.85rem; color: var(--text-leise); }
  .fehler { color: var(--warn); font-size: 0.85rem; }
  .schalter { display: flex; gap: 10px; align-items: flex-start; font-size: 0.85rem; color: var(--text-leise); cursor: pointer; }
  .schalter input { width: 18px; height: 18px; margin-top: 2px; accent-color: var(--akzent); }

  fieldset { border: 0; margin: 0; padding: 0; display: grid; gap: 12px; min-width: 0; }
  fieldset:disabled .wahl { opacity: 0.5; }
  .wahl { display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 8px; }
  .wahl label {
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: var(--ziel);
    padding: 0 10px;
    border: 1px solid var(--linie-stark);
    border-radius: var(--radius-klein);
    background: var(--karte);
    font-size: 0.9rem;
    cursor: pointer;
  }
  .wahl label.aktiv { border-color: var(--akzent); box-shadow: inset 0 0 0 1px var(--akzent); background: var(--akzent-hell); }
  .wahl label:has(input:focus-visible) { box-shadow: var(--fokus); }
  fieldset:disabled label { cursor: not-allowed; }
  .wahl input { position: absolute; opacity: 0; pointer-events: none; }
  .muster { width: 18px; height: 18px; border-radius: 50%; border: 1px solid var(--linie-stark); flex: none; }
  .muster.original { background: linear-gradient(135deg, #c9b79c, #7d8f9c); }
  .muster.unscharf { background: radial-gradient(circle, #7d8f9c, #c9b79c); filter: blur(1.5px); }
  .regler { display: grid; gap: 2px; }
  input[type='color'] { width: 52px; height: var(--ziel); padding: 2px; border: 1px solid var(--linie-stark); border-radius: var(--radius-klein); background: var(--karte); }
  .status { font-size: 0.85rem; color: var(--text-leise); }
  .status.fehler { color: var(--warn); }

  @media (max-width: 860px) {
    .editor {
      width: 100vw;
      height: 100dvh;
      border-radius: 0;
      grid-template-columns: 1fr;
      grid-template-rows: auto minmax(0, 1fr) auto;
    }
    .panel { max-height: 42dvh; border-left: 0; border-top: 1px solid var(--linie); padding: 14px 12px 20px; gap: 20px; }
  }
</style>
