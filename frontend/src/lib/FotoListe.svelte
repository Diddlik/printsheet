<script lang="ts">
  import type { Ansicht, Sitzung } from './sitzung';
  import Hochladen from './Hochladen.svelte';
  import Symbol from './Symbol.svelte';

  let { sitzung, z }: { sitzung: Sitzung; z: Ansicht } = $props();

  const status = {
    wartet: 'Freistellung wartet',
    laeuft: 'Freistellung läuft',
    fertig: 'Freigestellt',
    fehler: 'Freistellung fehlgeschlagen',
  };
</script>

<section aria-labelledby="fotos-titel">
  <h2 id="fotos-titel">Fotos</h2>
  <ul>
    {#each z.uploads as u (u.id)}
      <li class="upload" class:fehler={u.fehler}>
        <div class="text">
          <span class="name">{u.name}</span>
          {#if u.fehler}
            <span class="meldung" role="alert">{u.fehler}</span>
          {:else}
            <div class="balken" role="progressbar" aria-label="Upload {u.name}" aria-valuemin="0" aria-valuemax="100"
              aria-valuenow={Math.round(u.fortschritt * 100)}>
              <div style="width: {u.fortschritt * 100}%"></div>
            </div>
          {/if}
        </div>
        {#if u.fehler}
          <button class="symbol leise" aria-label="Meldung schließen" onclick={() => sitzung.uploadVerwerfen(u.id)}><Symbol name="schliessen" /></button>
        {/if}
      </li>
    {/each}
    {#each z.fotos as f, i (f.id)}
      <li class="foto">
        {#await sitzung.bild(f.id, 'vorschau') then url}
          <img src={url} alt="" />
        {:catch}
          <span class="platzhalter"></span>
        {/await}
        <div class="text">
          <span class="name">Foto {i + 1}</span>
          <span class="status {f.freistellung}">{status[f.freistellung]}</span>
        </div>
        <button class="leise" onclick={() => sitzung.motivAusFoto(f.id)} aria-label="Weiteres Motiv aus Foto {i + 1}">
          <Symbol name="plus" /> Motiv
        </button>
      </li>
    {/each}
  </ul>
  <Hochladen hochladen={sitzung.hochladen} />
</section>

<style>
  h2 { font-size: 0.8rem; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-leise); margin-bottom: 10px; }
  ul { list-style: none; margin: 0 0 10px; padding: 0; display: grid; gap: 6px; }
  li { display: flex; align-items: center; gap: 12px; padding: 6px 6px 6px 8px; border-radius: var(--radius-klein); background: var(--karte); border: 1px solid var(--linie); }
  img, .platzhalter { width: 44px; height: 44px; object-fit: cover; border-radius: 6px; background: var(--linie); flex: none; }
  .text { display: grid; flex: 1; min-width: 0; gap: 4px; }
  .name { font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .status { font-size: 0.85rem; color: var(--text-leise); }
  .status.fertig { color: var(--ok); }
  .status.fehler, .meldung { color: var(--warn); font-size: 0.85rem; }
  .status.laeuft::after { content: ' …'; }
  .upload.fehler { border-color: #f1c9c5; background: var(--warn-hell); }
  .balken { height: 6px; border-radius: 3px; background: var(--linie); overflow: hidden; }
  .balken div { height: 100%; background: var(--akzent); transition: width 200ms; }
</style>
