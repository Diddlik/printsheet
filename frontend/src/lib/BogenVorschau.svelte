<script lang="ts">
  // Live-Vorschau des Bogens in echten Proportionen (SVG in mm). Kopien lassen sich mit
  // Pointer (Maus, Touch, Stift) oder Pfeiltasten verschieben und rasten an Rand und Nachbarn ein.
  import type { Ansicht, Sitzung } from './sitzung';
  import { ausgerichtet } from './sitzung';
  import { einrasten } from './einrasten';
  import MotivVorschau from './MotivVorschau.svelte';

  let { sitzung, z }: { sitzung: Sitzung; z: Ansicht } = $props();

  const LUECKE = 10; // mm zwischen Bogen und Überlauf
  const bogen = $derived(ausgerichtet(z.bogen!, z.quer));
  const motivVon = (id: string) => z.motive.find((m) => m.id === id)!;
  const fotoVon = (id: string) => z.fotos.find((f) => f.id === id);

  // Überzählige Kopien in Spalten rechts neben dem Bogen.
  const ueberlauf = $derived.by(() => {
    const liste: { motiv_id: string; x: number; y: number }[] = [];
    let x = bogen.breite_mm + LUECKE, y = 0, spalte = 0;
    for (const u of z.ueberlauf) {
      const v = motivVon(u.motiv_id)?.vorlage;
      if (!v) continue;
      for (let i = 0; i < u.anzahl; i++) {
        if (y > 0 && y + v.hoehe_mm > bogen.hoehe_mm) { x += spalte + 4; y = 0; spalte = 0; }
        liste.push({ motiv_id: u.motiv_id, x, y });
        y += v.hoehe_mm + 4;
        spalte = Math.max(spalte, v.breite_mm);
      }
    }
    return liste;
  });
  const breite = $derived(Math.max(bogen.breite_mm, ...ueberlauf.map((k) => k.x + motivVon(k.motiv_id).vorlage.breite_mm)));

  let svg: SVGSVGElement;
  let ziehen = $state<{ index: number; dx: number; dy: number; x: number; y: number; start: { x: number; y: number }; bewegt: boolean } | null>(null);

  function mm(e: PointerEvent) {
    const p = svg.createSVGPoint();
    p.x = e.clientX;
    p.y = e.clientY;
    return p.matrixTransform(svg.getScreenCTM()!.inverse());
  }

  function eingerastet(index: number, x: number, y: number) {
    const v = motivVon(z.kopien[index].motiv_id).vorlage;
    const andere = z.kopien.flatMap((k, i) => {
      if (i === index) return [];
      const w = motivVon(k.motiv_id).vorlage;
      return [{ x: k.x_mm, y: k.y_mm, w: w.breite_mm, h: w.hoehe_mm }];
    });
    return einrasten({ x, y }, { w: v.breite_mm, h: v.hoehe_mm }, andere,
      { w: bogen.breite_mm, h: bogen.hoehe_mm }, { rand: z.rand_mm, abstand: z.abstand_mm, toleranz: 2.5 });
  }

  // Kopien bleiben auf dem Bogen.
  const klemmen = (wert: number, max: number) => Math.min(Math.max(0, wert), Math.max(0, max));

  function runter(e: PointerEvent, index: number) {
    if (e.button !== 0) return;
    const p = mm(e);
    const k = z.kopien[index];
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
    ziehen = { index, dx: p.x - k.x_mm, dy: p.y - k.y_mm, x: k.x_mm, y: k.y_mm, start: p, bewegt: false };
  }
  function bewegen(e: PointerEvent) {
    if (!ziehen) return;
    const p = mm(e);
    if (!ziehen.bewegt && Math.hypot(p.x - ziehen.start.x, p.y - ziehen.start.y) < 1.5) return;
    const v = motivVon(z.kopien[ziehen.index].motiv_id).vorlage;
    const neu = eingerastet(ziehen.index,
      klemmen(p.x - ziehen.dx, bogen.breite_mm - v.breite_mm), klemmen(p.y - ziehen.dy, bogen.hoehe_mm - v.hoehe_mm));
    ziehen = { ...ziehen, ...neu, bewegt: true };
  }
  function hoch() {
    if (!ziehen) return;
    const { index, x, y, bewegt } = ziehen;
    ziehen = null;
    if (bewegt) sitzung.kopieVerschieben(index, x, y);
    else sitzung.motivBearbeiten(z.kopien[index].motiv_id);
  }

  function taste(e: KeyboardEvent, index: number) {
    const k = z.kopien[index];
    const schritt = e.shiftKey ? 5 : 1;
    const d = { ArrowLeft: [-schritt, 0], ArrowRight: [schritt, 0], ArrowUp: [0, -schritt], ArrowDown: [0, schritt] }[e.key];
    if (d) {
      e.preventDefault();
      const v = motivVon(k.motiv_id).vorlage;
      sitzung.kopieVerschieben(index, klemmen(k.x_mm + d[0], bogen.breite_mm - v.breite_mm), klemmen(k.y_mm + d[1], bogen.hoehe_mm - v.hoehe_mm));
    } else if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      sitzung.motivBearbeiten(k.motiv_id);
    }
  }

  const fmt = (n: number) => n.toLocaleString('de-DE', { maximumFractionDigits: 1 });
</script>

<svg
  bind:this={svg}
  class="bogen"
  viewBox="-2 -2 {breite + 4} {bogen.hoehe_mm + 6}"
  preserveAspectRatio="xMidYMid meet"
  role="group"
  aria-label="Bogen {z.bogen?.name}, {z.quer ? 'quer' : 'hochkant'}, {fmt(bogen.breite_mm)} × {fmt(bogen.hoehe_mm)} mm, {z.kopien.length} Kopien"
  onpointermove={bewegen}
  onpointerup={hoch}
  onpointercancel={() => (ziehen = null)}
>
  <defs>
    <filter id="papier-schatten" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="0.8" stdDeviation="1.4" flood-color="#1e1c19" flood-opacity="0.14" />
    </filter>
  </defs>
  <rect width={bogen.breite_mm} height={bogen.hoehe_mm} fill="#fff" filter="url(#papier-schatten)" />
  {#if z.rand_mm > 0}
    <rect class="randlinie" x={z.rand_mm} y={z.rand_mm} width={Math.max(0, bogen.breite_mm - 2 * z.rand_mm)}
      height={Math.max(0, bogen.hoehe_mm - 2 * z.rand_mm)} />
  {/if}

  {#each z.kopien as k, i (i)}
    {@const m = motivVon(k.motiv_id)}
    {#if m}
      {@const nr = z.kopien.slice(0, i + 1).filter((x) => x.motiv_id === k.motiv_id).length}
      {@const pos = ziehen?.index === i ? ziehen : { x: k.x_mm, y: k.y_mm }}
      <g
        class="kopie"
        class:zieht={ziehen?.index === i && ziehen.bewegt}
        transform="translate({pos.x} {pos.y})"
        role="button"
        tabindex="0"
        aria-label="Kopie {nr} von {m.vorlage.name}. Ziehen oder Pfeiltasten zum Verschieben, Eingabe zum Bearbeiten"
        onpointerdown={(e) => runter(e, i)}
        onkeydown={(e) => taste(e, i)}
      >
        <MotivVorschau motiv={m} foto={fotoVon(m.foto_id)} {sitzung} uid="k{i}" />
        <rect class="fokusrahmen" x="-1" y="-1" width={m.vorlage.breite_mm + 2} height={m.vorlage.hoehe_mm + 2} rx="1.5" />
      </g>
    {/if}
  {/each}

  {#if ueberlauf.length}
    <text class="ueberlauf-titel" x={bogen.breite_mm + LUECKE} y={bogen.hoehe_mm + 3.5}>passt nicht</text>
  {/if}
  {#each ueberlauf as k, i (i)}
    {@const m = motivVon(k.motiv_id)}
    <g class="ueberzaehlig" transform="translate({k.x} {k.y})" role="img" aria-label="{m.vorlage.name}: Kopie passt nicht auf den Bogen">
      <MotivVorschau motiv={m} foto={fotoVon(m.foto_id)} {sitzung} uid="u{i}" kontur="#b3261e" />
      <rect width={m.vorlage.breite_mm} height={m.vorlage.hoehe_mm} clip-path="url(#form-u{i})"
        fill="#b3261e" fill-opacity="0.3" stroke="#b3261e" stroke-width="1.2" />
    </g>
  {/each}
</svg>

<style>
  .bogen {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    display: block;
    touch-action: none;
    user-select: none;
    overflow: visible;
  }
  .randlinie {
    fill: none;
    stroke: #c9d8d6;
    stroke-width: 1;
    stroke-dasharray: 4 4;
    vector-effect: non-scaling-stroke;
  }
  .kopie {
    cursor: grab;
    outline: none;
  }
  .kopie.zieht {
    cursor: grabbing;
    filter: drop-shadow(0 1.5px 2px rgb(30 28 25 / 25%));
  }
  .fokusrahmen {
    fill: none;
    stroke: var(--akzent);
    stroke-width: 0.8;
    opacity: 0;
  }
  .kopie:focus-visible .fokusrahmen {
    opacity: 1;
  }
  .ueberlauf-titel {
    font-size: 3.2px;
    fill: var(--warn);
    font-weight: 600;
    letter-spacing: 0.02em;
  }
</style>
