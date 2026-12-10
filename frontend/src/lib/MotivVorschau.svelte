<svelte:options namespace="svg" />

<script lang="ts">
  // Ein Motiv in mm-Koordinaten (0,0 bis Vorlagenbreite/-höhe): Vorschau des Fotos mit Ausschnitt,
  // beschnitten auf die Form, und Hintergrund. Wird im Bogen, in der Seitenleiste und im Editor genutzt.
  import type { Foto, Motiv } from './api';
  import type { Sitzung } from './sitzung';
  import { unschaerfePx } from './ausschnitt';

  let { motiv, foto, sitzung, uid, kontur = '#d6d2c8' }: {
    motiv: Motiv; foto: Foto | undefined; sitzung: Sitzung; uid: string; kontur?: string;
  } = $props();

  const v = $derived(motiv.vorlage);
  const a = $derived(motiv.ausschnitt);
  const h = $derived(motiv.hintergrund);
  const freigestellt = $derived(foto?.freistellung === 'fertig' && h.art !== 'original');
  const bildTransform = $derived(
    `translate(${v.breite_mm / 2} ${v.hoehe_mm / 2}) rotate(${a.winkel}) scale(${1 / a.skala}) translate(${-a.cx} ${-a.cy})`,
  );
</script>

<defs>
  <clipPath id="form-{uid}">
    {#if v.form === 'rechteck'}
      <rect width={v.breite_mm} height={v.hoehe_mm} rx={v.eckenradius_mm} />
    {:else}
      <ellipse cx={v.breite_mm / 2} cy={v.hoehe_mm / 2} rx={v.breite_mm / 2} ry={v.hoehe_mm / 2} />
    {/if}
  </clipPath>
  {#if h.art === 'transparent'}
    <pattern id="karo-{uid}" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="4" fill="#fff" /><rect width="2" height="2" fill="#e5e5e5" /><rect x="2" y="2" width="2" height="2" fill="#e5e5e5" />
    </pattern>
  {/if}
</defs>

<g clip-path="url(#form-{uid})">
  <rect width={v.breite_mm} height={v.hoehe_mm} fill="#ebe8e1" />
  {#if freigestellt && h.art === 'farbe'}
    <rect width={v.breite_mm} height={v.hoehe_mm} fill={h.farbe ?? '#ffffff'} />
  {:else if freigestellt && h.art === 'transparent'}
    <rect width={v.breite_mm} height={v.hoehe_mm} fill="url(#karo-{uid})" />
  {/if}
  {#if foto}
    {#await sitzung.bild(foto.id, 'vorschau') then url}
      <g transform={bildTransform}>
        {#if freigestellt}
          {#if h.art === 'unscharf'}
            <filter id="unscharf-{uid}" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation={unschaerfePx(h, a)} /></filter>
            <image href={url} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" filter="url(#unscharf-{uid})" />
          {/if}
          {#await sitzung.bild(foto.id, 'freistellung') then freistellung}
            <mask id="freistellung-{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width={foto.breite_px} height={foto.hoehe_px}>
              <image href={freistellung} width={foto.breite_px} height={foto.hoehe_px} preserveAspectRatio="none" />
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
{#if v.form === 'rechteck'}
  <rect width={v.breite_mm} height={v.hoehe_mm} rx={v.eckenradius_mm} fill="none" stroke={kontur} stroke-width="0.25" />
{:else}
  <ellipse cx={v.breite_mm / 2} cy={v.hoehe_mm / 2} rx={v.breite_mm / 2} ry={v.hoehe_mm / 2} fill="none" stroke={kontur} stroke-width="0.25" />
{/if}
