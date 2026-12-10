import type { Vorlage } from './api';

/**
 * Kontur der Form einer Vorlage als SVG-Pfad: k Einheiten pro mm, linke obere Ecke bei (x, y).
 * Für SVG (clipPath, Rahmen) und Canvas (new Path2D) gleich.
 */
export function formPfad(v: Pick<Vorlage, 'form' | 'breite_mm' | 'hoehe_mm' | 'eckenradius_mm'>, k = 1, x = 0, y = 0): string {
  const w = v.breite_mm * k, h = v.hoehe_mm * k;
  if (v.form !== 'rechteck') {
    const rx = w / 2, ry = h / 2;
    return `M${x} ${y + ry}A${rx} ${ry} 0 1 1 ${x + w} ${y + ry}A${rx} ${ry} 0 1 1 ${x} ${y + ry}Z`;
  }
  const r = v.eckenradius_mm * k;
  return `M${x + r} ${y}H${x + w - r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h - r}A${r} ${r} 0 0 1 ${x + w - r} ${y + h}`
    + `H${x + r}A${r} ${r} 0 0 1 ${x} ${y + h - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z`;
}
