// Umrechnung zwischen Editor-Ansicht und Ausschnitt (reine Funktionen).
// Bildschirmpunkte sind relativ zur Mitte der Vorlage, k = Bildschirm-Pixel pro mm der Vorlage.
// Die Abbildung entspricht _ausschnitt in backend/app/export.py: Original = c + R(−winkel)·p·skala/k.
import type { Ausschnitt, Hintergrund } from './api';

export interface Punkt { x: number; y: number; }

const rad = (grad: number) => (grad * Math.PI) / 180;

/** Original-Pixel unter dem Bildschirmpunkt p. */
export function zuOriginal(a: Ausschnitt, p: Punkt, k: number): Punkt {
  const c = Math.cos(rad(a.winkel)), s = Math.sin(rad(a.winkel)), f = a.skala / k;
  return { x: a.cx + (c * p.x + s * p.y) * f, y: a.cy + (-s * p.x + c * p.y) * f };
}

/** Winkel auf (−180, 180]. */
export function normalisieren(winkel: number): number {
  const w = ((winkel % 360) + 360) % 360;
  return w > 180 ? w - 360 : w;
}

/** Neuer Ausschnitt mit skala/winkel, bei dem das Original-Pixel q unter dem Bildschirmpunkt p liegt. */
function festhalten(q: Punkt, p: Punkt, skala: number, winkel: number, k: number): Ausschnitt {
  const d = zuOriginal({ cx: 0, cy: 0, skala, winkel }, p, k);
  return { cx: q.x - d.x, cy: q.y - d.y, skala, winkel: normalisieren(winkel) };
}

const mitte = (ps: Punkt[]): Punkt => ({ x: ps.reduce((s, p) => s + p.x, 0) / ps.length, y: ps.reduce((s, p) => s + p.y, 0) / ps.length });
const abstand = (a: Punkt, b: Punkt) => Math.hypot(b.x - a.x, b.y - a.y);
const richtung = (a: Punkt, b: Punkt) => (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI;

/** Geste mit einem (ziehen) oder zwei Fingern (ziehen, zoomen, drehen): alte → neue Bildschirmpunkte. */
export function bewegen(a: Ausschnitt, alt: Punkt[], neu: Punkt[], k: number): Ausschnitt {
  const q = zuOriginal(a, mitte(alt), k);
  if (alt.length < 2 || neu.length < 2) return festhalten(q, mitte(neu), a.skala, a.winkel, k);
  const skala = (a.skala * abstand(alt[0], alt[1])) / abstand(neu[0], neu[1]);
  const winkel = a.winkel + richtung(neu[0], neu[1]) - richtung(alt[0], alt[1]);
  return festhalten(q, mitte(neu), skala, winkel, k);
}

/** Standard für `staerke` bei „unscharf“: mm auf dem Motiv (Spec). */
export const STAERKE_MM = 1;

/** Radius der Unschärfe in Original-Pixeln (wie im Export: staerke · skala). */
export const unschaerfePx = (h: Hintergrund, a: Ausschnitt) => (h.staerke ?? STAERKE_MM) * a.skala;

/** Echte Auflösung des Motivs. */
export const dpi = (a: Ausschnitt) => a.skala * 25.4;

/** Attribute für Konva.Image mit der Vorschau (vorschauSkala = Vorschau-Pixel pro Original-Pixel), Vorlage mittig bei `mitte`. */
export function bildAttribute(a: Ausschnitt, vorschauSkala: number, k: number, mitte: Punkt) {
  const f = k / (a.skala * vorschauSkala);
  return {
    x: mitte.x, y: mitte.y, rotation: a.winkel, scaleX: f, scaleY: f,
    offsetX: a.cx * vorschauSkala, offsetY: a.cy * vorschauSkala,
  };
}

/** Dieselbe Abbildung als SVG-Transformation für ein Bild in Original-Pixeln, Vorlage in mm (k = 1) mittig bei `mitte`. */
export function svgTransform(a: Ausschnitt, mitte: Punkt) {
  const t = bildAttribute(a, 1, 1, mitte);
  return `translate(${t.x} ${t.y}) rotate(${t.rotation}) scale(${t.scaleX}) translate(${-t.offsetX} ${-t.offsetY})`;
}

/**
 * Hilfslinien für Pass DE in mm der Vorlage (skaliert von 35×45): Augenlinie wie die Ausrichtungsregel
 * (48 % von oben), Bereiche für Scheitel und Kinn bei Kopfhöhe 32–36 mm, Augen in der Kopfmitte.
 */
export function passHilfslinien(v: { breite_mm: number; hoehe_mm: number }) {
  const f = v.hoehe_mm / 45, r = (x: number) => +x.toFixed(6);
  const augen_y = 0.48 * v.hoehe_mm;
  return {
    mitte_x: v.breite_mm / 2,
    augen_y: r(augen_y),
    scheitel: [r(augen_y - 18 * f), r(augen_y - 16 * f)],
    kinn: [r(augen_y + 16 * f), r(augen_y + 18 * f)],
  };
}

/** Zoom um den Bildschirmpunkt `um`; faktor > 1 vergrößert das Foto. */
export function zoomen(a: Ausschnitt, faktor: number, um: Punkt, k: number): Ausschnitt {
  return festhalten(zuOriginal(a, um, k), um, a.skala / faktor, a.winkel, k);
}
