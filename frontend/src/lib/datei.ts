import { ApiFehler } from './api';

/** Startet den Download einer Datei im Browser. */
export function herunterladen(datei: Blob, name: string) {
  const url = URL.createObjectURL(datei);
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Web Share mit Datei (am Handy), sonst null. */
export function teilbar(datei: Blob, name: string): File | null {
  const f = new File([datei], name, { type: datei.type });
  return navigator.canShare?.({ files: [f] }) ? f : null;
}

/** Fehlermeldung für einen fehlgeschlagenen Export in Alltagssprache. */
export function exportFehler(e: unknown): string {
  if (e instanceof ApiFehler && e.status === 409) {
    return 'Die Freistellung ist noch nicht fertig. Warte, bis beim Motiv „Freistellung läuft …“ verschwindet, '
      + 'oder stelle den Hintergrund auf „Original“.';
  }
  return e instanceof Error ? e.message : 'Export fehlgeschlagen';
}
