// Vorgaben für den Hintergrund eines Motivs, an einer Stelle für Seitenleiste, Editor und Vorschau.
import type { Ausschnitt, Hintergrund } from './api';

/** Farbvorgaben für „farbe“ (Hellgrau für Pässe). */
export const FARBVORGABEN = [
  { text: 'Weiß', farbe: '#ffffff' },
  { text: 'Hellgrau', farbe: '#e6e6e6' },
] as const;

/** Startfarbe, wenn man „eigene Farbe“ wählt. */
export const EIGENE_FARBE = '#cfe0f0';

/** Standard für `staerke` bei „unscharf“: mm auf dem Motiv (Spec). */
export const STAERKE_MM = 1;

/** Radius der Unschärfe in Original-Pixeln (wie im Export: staerke · skala). */
export const unschaerfePx = (h: Hintergrund, a: Ausschnitt) => (h.staerke ?? STAERKE_MM) * a.skala;

/** Standard für `kante_mm`, den weichen Rand der Freistellung: mm auf dem Motiv (Spec). */
export const KANTE_MM = 0.3;

/** Weicher Rand der Freistellung in Original-Pixeln (wie im Export: kante_mm · skala). */
export const kantePx = (h: Hintergrund, a: Ausschnitt) => (h.kante_mm ?? KANTE_MM) * a.skala;
