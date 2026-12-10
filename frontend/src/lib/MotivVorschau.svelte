<svelte:options namespace="svg" />

<script lang="ts">
  // Ein Motiv in mm-Koordinaten (0,0 bis Vorlagenbreite/-höhe): Vorschau des Fotos mit Ausschnitt,
  // beschnitten auf die Form, mit Hintergrund und Anpassung. Wird im Bogen, in der Seitenleiste und im Editor genutzt.
  import type { Foto, Motiv } from './api';
  import type { Sitzung } from './sitzung';
  import { svgTransform } from './ausschnitt';
  import { FARBVORGABEN, kantePx, unschaerfePx } from './hintergrund';
  import { formPfad } from './form';
  import { farbmatrixSvg, neutral, schaerfe, tonkurve, voll } from './anpassung';

  let { motiv, foto, sitzung, uid, kontur = '#d6d2c8' }: {
    motiv: Motiv; foto: Foto | undefined; sitzung: Sitzung; uid: string; kontur?: string;
  } = $props();

  const v = $derived(motiv.vorlage);
  const a = $derived(motiv.ausschnitt);
  const h = $derived(motiv.hintergrund);
  const freigestellt = $derived(foto?.freistellung === 'fertig' && h.art !== 'original');
  const konturPfad = $derived(formPfad(v));
  const bildTransform = $derived(svgTransform(a, { x: v.breite_mm / 2, y: v.hoehe_mm / 2 }));
  // Anpassung als SVG-Filter auf dem Foto (Koordinaten in Foto-Pixeln), wie im Export vor dem Hintergrund.
  const p = $derived(voll(motiv.anpassung));
  const angepasst = $derived(!neutral(p));
  const kurve = $derived(tonkurve(p).map((x) => +x.toFixed(4)).join(' '));
  const scharf = $derived(schaerfe(p, a.skala));
</script>

<defs>
  <clipPath id="form-{uid}"><path d={konturPfad} /></clipPath>
  {#if h.art === 'transparent'}
    <pattern id="karo-{uid}" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="4" fill="#fff" /><rect width="2" height="2" fill="#e5e5e5" /><rect x="2" y="2" width="2" height="2" fill="#e5e5e5" />
    </pattern>
  {/if}
</defs>

<g clip-path="url(#form-{uid})">
  <rect width={v.breite_mm} height={v.hoehe_mm} fill="#ebe8e1" />
  {#if freigestellt && h.art === 'farbe'}
    <rect width={v.breite_mm} height={v.hoehe_mm} fill={h.farbe ?? FARBVORGABEN[0].farbe} />
  {:else if freigestellt && h.art === 'transparent'}
    <rect width={v.breite_mm} height={v.hoehe_mm} fill="url(#karo-{uid})" />
  {/if}
  {#if foto}
    {#await sitzung.bild(foto.id, 'vorschau') then url}
      {#if angepasst}
        <filter id="anpassung-{uid}" color-interpolation-filters="sRGB">
          <feComponentTransfer>
            <feFuncR type="table" tableValues={kurve} />
            <feFuncG type="table" tableValues={kurve} />
            <feFuncB type="table" tableValues={kurve} />
          </feComponentTransfer>
          <feColorMatrix type="matrix" values={farbmatrixSvg(p)} result="farbe" />
          {#if scharf.staerke > 0}
            <feGaussianBlur in="farbe" stdDeviation={scharf.radius} result="weich" />
            <feComposite in="farbe" in2="weich" operator="arithmetic" k1="0" k2={1 + scharf.staerke} k3={-scharf.staerke} k4="0" />
          {/if}
        </filter>
      {/if}
      <g transform={bildTransform} filter={angepasst ? `url(#anpassung-${uid})` : undefined}>
        {#if freigestellt}
          {#if h.art === 'unscharf'}
            <filter id="unscharf-{uid}" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation={unschaerfePx(h, a)} /></filter>
            <image href={url} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" filter="url(#unscharf-{uid})" />
          {/if}
          {#await sitzung.bild(foto.id, 'freistellung') then freistellung}
            <!-- Kanten nachbessern: angenähert wie im Export (Gaußscher Weichzeichner auf der Freistellung) -->
            <filter id="kante-{uid}"><feGaussianBlur stdDeviation={kantePx(h, a)} /></filter>
            <mask id="freistellung-{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width={foto.breite_px} height={foto.hoehe_px}>
              <image href={freistellung} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" filter="url(#kante-{uid})" />
            </mask>
            <image href={url} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" mask="url(#freistellung-{uid})" />
          {:catch}
            <image href={url} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" />
          {/await}
        {:else}
          <image href={url} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" />
        {/if}
      </g>
    {/await}
  {/if}
</g>
<path d={konturPfad} fill="none" stroke={kontur} stroke-width="0.25" />
