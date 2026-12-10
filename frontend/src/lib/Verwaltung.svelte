<script lang="ts">
  import type { Api, Bogen, Form, Regel, Vorlage } from './api';
  import Dialog from './Dialog.svelte';
  import type { Ansicht, Sitzung } from './sitzung';
  import Symbol from './Symbol.svelte';

  let { api, sitzung, z, schliessen }: { api: Api; sitzung: Sitzung; z: Ansicht; schliessen: () => void } = $props();

  const formen: { wert: Form; text: string }[] = [
    { wert: 'rechteck', text: 'Rechteck' }, { wert: 'kreis', text: 'Kreis' }, { wert: 'oval', text: 'Oval' },
  ];
  const regeln: { wert: Regel; text: string }[] = [
    { wert: 'mittig', text: 'Gesicht mittig' },
    { wert: 'pass_de', text: 'Pass DE (biometrisch)' },
    { wert: 'bewerbung', text: 'Bewerbung (Kopf und Schultern)' },
  ];

  type Eintrag = Vorlage | Bogen;
  let art = $state<'vorlagen' | 'boegen'>('vorlagen');
  const leer = () => ({ id: '', name: '', form: 'rechteck' as Form, breite_mm: 0, hoehe_mm: 0, eckenradius_mm: 0, regel: 'mittig' as Regel, eingebaut: false });
  let entwurf = $state<ReturnType<typeof leer> | null>(null);
  let fragen = $state(false);
  let fehler = $state('');
  let laeuft = $state(false);

  const liste: Eintrag[] = $derived(art === 'vorlagen' ? z.vorlagen : z.boegen);
  const vorlage = $derived(art === 'vorlagen');
  const kreis = $derived(vorlage && entwurf?.form === 'kreis');
  const hoehe = $derived(kreis ? entwurf!.breite_mm : entwurf?.hoehe_mm ?? 0);
  const eckenradius = $derived(vorlage && entwurf?.form === 'rechteck' ? entwurf.eckenradius_mm || 0 : 0);
  const gueltig = $derived(!!entwurf && entwurf.name.trim() !== '' && entwurf.breite_mm > 0 && hoehe > 0
    && eckenradius >= 0 && eckenradius <= Math.min(entwurf.breite_mm, hoehe) / 2);

  function waehlen(e: Eintrag | null) {
    entwurf = { ...leer(), ...e };
    fragen = false;
    fehler = '';
  }
  function wechseln(neu: typeof art) {
    art = neu;
    entwurf = null;
  }

  async function ausfuehren(aktion: () => Promise<Eintrag | null>) {
    laeuft = true;
    fehler = '';
    try {
      const ergebnis = await aktion();
      await sitzung.laden();
      if (ergebnis) waehlen(ergebnis); else entwurf = null;
    } catch (e) {
      fehler = e instanceof Error ? e.message : 'Speichern fehlgeschlagen';
    } finally {
      laeuft = false;
      fragen = false;
    }
  }

  function speichern() {
    const e = entwurf!;
    const name = e.name.trim();
    if (vorlage) {
      const v = { name, form: e.form, breite_mm: e.breite_mm, hoehe_mm: hoehe, eckenradius_mm: eckenradius, regel: e.regel };
      return ausfuehren(() => (e.id ? api.vorlageAendern({ ...v, id: e.id, eingebaut: false }) : api.vorlageAnlegen(v)));
    }
    const b = { name, breite_mm: e.breite_mm, hoehe_mm: e.hoehe_mm };
    return ausfuehren(() => (e.id ? api.bogenAendern({ ...b, id: e.id, eingebaut: false }) : api.bogenAnlegen(b)));
  }
  const loeschen = () => {
    const id = entwurf!.id;
    return ausfuehren(async () => { await (vorlage ? api.vorlageLoeschen(id) : api.bogenLoeschen(id)); return null; });
  };

  // Vorschau: Maße in mm mit etwas Rand, damit die Linie nicht abgeschnitten wird.
  const vorschauText = $derived(entwurf
    ? `Vorschau: ${vorlage ? `${entwurf.form}, ` : ''}${entwurf.breite_mm} × ${hoehe} mm` : '');
</script>

<Dialog titel="Vorlagen und Bögen" {schliessen}>
  <div class="tabs" role="group" aria-label="Liste">
    <button aria-pressed={vorlage} onclick={() => wechseln('vorlagen')}>Vorlagen</button>
    <button aria-pressed={!vorlage} onclick={() => wechseln('boegen')}>Bögen</button>
  </div>

  <ul class="liste">
    {#each liste as e (e.id)}
      <li>
        <button class:aktiv={entwurf?.id === e.id} onclick={() => waehlen(e)}>
          {e.name}{#if e.eingebaut}<span class="marke">mitgeliefert</span>{/if}
        </button>
      </li>
    {/each}
    <li>
      <button class="leise neu" onclick={() => waehlen(null)}><Symbol name="plus" />{vorlage ? 'Neue Vorlage' : 'Neuer Bogen'}</button>
    </li>
  </ul>

  {#if entwurf}
    {@const gesperrt = entwurf.eingebaut}
    <form class="formular" onsubmit={(ev) => { ev.preventDefault(); speichern(); }}>
      <div class="felder">
        {#if gesperrt}
          <p class="hinweis">Mitgelieferte Einträge lassen sich nicht ändern. Für eigene Maße lege einen neuen Eintrag an.</p>
        {/if}
        <label><span>Name</span><input type="text" bind:value={entwurf.name} disabled={gesperrt} required /></label>
        {#if vorlage}
          <label><span>Form</span>
            <select bind:value={entwurf.form} disabled={gesperrt} aria-label="Form">
              {#each formen as f (f.wert)}<option value={f.wert}>{f.text}</option>{/each}
            </select>
          </label>
        {/if}
        <div class="paar">
          <label><span>{kreis ? 'Durchmesser' : 'Breite'}</span>
            <span class="einheit"><input type="number" min="1" step="0.5" inputmode="decimal" bind:value={entwurf.breite_mm} disabled={gesperrt} aria-label={kreis ? 'Durchmesser' : 'Breite'} /> mm</span>
          </label>
          {#if !kreis}
            <label><span>Höhe</span>
              <span class="einheit"><input type="number" min="1" step="0.5" inputmode="decimal" bind:value={entwurf.hoehe_mm} disabled={gesperrt} aria-label="Höhe" /> mm</span>
            </label>
          {/if}
        </div>
        {#if vorlage && entwurf.form === 'rechteck'}
          <label><span>Eckenradius</span>
            <span class="einheit"><input type="number" min="0" step="0.5" inputmode="decimal" bind:value={entwurf.eckenradius_mm} disabled={gesperrt} aria-label="Eckenradius" /> mm</span>
          </label>
        {/if}
        {#if vorlage}
          <label><span>Ausrichtungsregel</span>
            <select bind:value={entwurf.regel} disabled={gesperrt} aria-label="Ausrichtungsregel">
              {#each regeln as r (r.wert)}<option value={r.wert}>{r.text}</option>{/each}
            </select>
          </label>
        {/if}
      </div>

      <div class="vorschau">
        {#if entwurf.breite_mm > 0 && hoehe > 0}
          {@const w = entwurf.breite_mm}
          <svg viewBox="-1 -1 {w + 2} {hoehe + 2}" role="img" aria-label={vorschauText}>
            {#if vorlage && entwurf.form !== 'rechteck'}
              <ellipse cx={w / 2} cy={hoehe / 2} rx={w / 2} ry={hoehe / 2} />
            {:else}
              <rect width={w} height={hoehe} rx={Math.min(eckenradius, w / 2, hoehe / 2)} />
            {/if}
          </svg>
          <p>{w} × {hoehe} mm</p>
        {/if}
      </div>

      {#if fehler}<p class="fehler" role="alert">{fehler}</p>{/if}

      {#if !gesperrt}
        <div class="knoepfe">
          {#if fragen}
            <span class="frage">„{entwurf.name}“ wirklich löschen?</span>
            <button type="button" class="gefahr" onclick={loeschen} disabled={laeuft}>Ja, löschen</button>
            <button type="button" onclick={() => (fragen = false)}>Abbrechen</button>
          {:else}
            {#if entwurf.id}
              <button type="button" class="leise" onclick={() => (fragen = true)}><Symbol name="loeschen" />Löschen</button>
            {/if}
            <button type="submit" class="primaer" disabled={!gueltig || laeuft}>Speichern</button>
          {/if}
        </div>
      {/if}
    </form>
  {/if}
</Dialog>

<style>
  .tabs { display: grid; grid-template-columns: 1fr 1fr; padding: 3px; gap: 3px; background: var(--linie); border-radius: var(--radius-klein); }
  .tabs button { border: 0; min-height: 38px; background: transparent; }
  .tabs button[aria-pressed='true'] { background: var(--karte); box-shadow: 0 1px 2px rgb(30 28 25 / 12%); font-weight: 600; }
  .liste { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px; }
  .liste button { min-height: 38px; padding: 0 12px; }
  .liste button.aktiv { border-color: var(--akzent); background: var(--akzent-hell); }
  .marke { font-size: 0.75rem; color: var(--text-leise); }
  .formular { display: grid; grid-template-columns: 1fr 140px; gap: 16px; padding-top: 12px; border-top: 1px solid var(--linie); }
  .felder { display: grid; gap: 10px; align-content: start; }
  label { display: grid; gap: 2px; }
  label > span:first-child { font-size: 0.8rem; color: var(--text-leise); }
  input[type='text'] { min-height: var(--ziel); padding: 0 10px; border: 1px solid var(--linie-stark); border-radius: var(--radius-klein); }
  input:disabled, select:disabled { background: var(--flaeche); }
  .paar { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .einheit { display: flex; align-items: center; gap: 6px; color: var(--text-leise); }
  .einheit input { width: 100%; color: var(--text); }
  .vorschau { display: grid; gap: 6px; align-content: start; justify-items: center; text-align: center; font-size: 0.85rem; color: var(--text-leise); }
  .vorschau svg { width: 100%; max-height: 180px; }
  .vorschau :is(rect, ellipse) { fill: var(--akzent-hell); stroke: var(--akzent); stroke-width: 0.6; }
  .hinweis { font-size: 0.85rem; color: var(--text-leise); }
  .fehler { grid-column: 1 / -1; padding: 10px 12px; border-radius: var(--radius-klein); background: var(--warn-hell); color: var(--warn); }
  .knoepfe { grid-column: 1 / -1; display: flex; flex-wrap: wrap; align-items: center; justify-content: end; gap: 8px; }
  .frage { margin-right: auto; font-weight: 600; }
  .gefahr { background: var(--warn); border-color: var(--warn); color: #fff; }
  @media (max-width: 600px) {
    .formular { grid-template-columns: 1fr; }
    .vorschau { order: -1; }
  }
</style>
