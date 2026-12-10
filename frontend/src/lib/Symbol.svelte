<script lang="ts">
  // Schlichte Strich-Symbole (24er Raster), immer dekorativ: das Label steht am Knopf.
  const pfade = {
    zurueck: 'M9 14 4 9l5-5M4 9h10.5a5.5 5.5 0 0 1 0 11H11',
    vor: 'm15 14 5-5-5-5M20 9H9.5a5.5 5.5 0 0 0 0 11H13',
    plus: 'M12 5v14M5 12h14',
    minus: 'M5 12h14',
    kopieren: 'M8 8h11v11H8zM5 16V5h11',
    loeschen: 'M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3',
    bearbeiten: 'M4 20h4L19 9l-4-4L4 16v4zM13.5 6.5l4 4',
    drehen: 'M20 12a8 8 0 1 1-2.34-5.66M20 4v5h-5',
    drehenLinks: 'M4 12a8 8 0 1 0 2.34-5.66M4 4v5h5',
    ausrichten: 'M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M12 9v6M9 12h6',
    hochladen: 'M12 16V4m0 0L7 9m5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3',
    kamera: 'M4 8h3l2-3h6l2 3h3v11H4zM12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z',
    export: 'M12 4v12m0 0-5-5m5 5 5-5M5 20h14',
    neu: 'M14 3H6v18h12V7zM14 3v4h4M12 11v6M9 14h6',
    anordnen: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
    schliessen: 'M6 6l12 12M18 6 6 18',
  };
  let { name, groesse = 20 }: { name: keyof typeof pfade; groesse?: number } = $props();
</script>

<svg width={groesse} height={groesse} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">
  <path d={pfade[name]} />
</svg>
