// Anpassung eines Motivs: dieselben Formeln wie backend/app/anpassung.py, hier für die SVG-Vorschau.
// Wer hier etwas ändert, ändert es dort mit: Die Testwerte in beiden Testdateien müssen gleich bleiben.
import type { Anpassung } from './api';

export const NEUTRAL: Anpassung = { helligkeit: 0, kontrast: 0, schatten: 0, lichter: 0, saettigung: 0, waerme: 0, schaerfe: 0 };

const LUMA = [0.2126, 0.7152, 0.0722];
const WAERME = 0.12;
const SCHAERFE_RADIUS_MM = 0.15;
const SCHAERFE_MAX = 2;

export const voll = (a: Partial<Anpassung> | undefined): Anpassung => ({ ...NEUTRAL, ...a });
export const neutral = (a: Partial<Anpassung> | undefined) =>
  (Object.keys(NEUTRAL) as (keyof Anpassung)[]).every((k) => (a?.[k] ?? 0) === 0);

/** Tonkurve für einen Wert 0..1: Helligkeit (Gamma), Schatten, Lichter, Kontrast um 0,5, dann begrenzt. */
export function ton(a: Anpassung, v: number): number {
  v = v ** (2 ** -a.helligkeit);
  v += 0.25 * a.schatten * 4 * v * (1 - v) ** 2;
  v += 0.25 * a.lichter * 4 * v * v * (1 - v);
  v = 0.5 + (v - 0.5) * 2 ** a.kontrast;
  return Math.min(1, Math.max(0, v));
}

/** 256 Werte für `feFuncR/G/B type="table"`, wie `Image.point` im Export (dort auf 0..255 gerundet). */
export const tonkurve = (a: Anpassung) =>
  Array.from({ length: 256 }, (_, i) => Math.round(ton(a, i / 255) * 255) / 255);

/** 3×3, Zeilen = Ausgabe R, G, B: erst Sättigung (Luma-erhaltend), dann Wärme. */
export function farbmatrix(a: Anpassung): number[][] {
  const s = 1 + a.saettigung;
  const [lr, lg, lb] = LUMA;
  const sat = [
    [lr + (1 - lr) * s, lg - lg * s, lb - lb * s],
    [lr - lr * s, lg + (1 - lg) * s, lb - lb * s],
    [lr - lr * s, lg - lg * s, lb + (1 - lb) * s],
  ];
  const w = [1 + WAERME * a.waerme, 1, 1 - WAERME * a.waerme];
  return sat.map((zeile, i) => zeile.map((x) => w[i] * x));
}

/** `values` für `feColorMatrix type="matrix"` (4×5, Alpha unverändert). */
export const farbmatrixSvg = (a: Anpassung) =>
  [...farbmatrix(a).flatMap((z) => [...z, 0, 0]), 0, 0, 0, 1, 0].map((x) => +x.toFixed(6)).join(' ');

/** Unscharf-Maskieren wie Pillows UnsharpMask: Radius in Foto-Pixeln, Stärke als Faktor (1 = 100 %). */
export const schaerfe = (a: Anpassung, skala: number) => ({ radius: SCHAERFE_RADIUS_MM * skala, staerke: SCHAERFE_MAX * a.schaerfe });

/**
 * „Auto“: Helligkeit und Kontrast aus dem Helligkeits-Histogramm (256 Klassen) des Fotos.
 * Der Median wandert Richtung Mitte, dann wird gespreizt, bis 0,5 % der Pixel an Schwarz bzw. Weiß stoßen.
 * Behutsam begrenzt, damit gute Fotos fast unverändert bleiben. Die übrigen Werte bleiben.
 */
export function auto(histogramm: number[], a: Anpassung): Anpassung {
  const summe = histogramm.reduce((s, n) => s + n, 0);
  if (!summe) return a;
  const quantil = (q: number) => {
    let s = 0;
    for (let i = 0; i < 256; i++) if ((s += histogramm[i]) >= q * summe) return Math.max(i, 0.5) / 255;
    return 1;
  };
  const [lo, med, hi] = [quantil(0.005), quantil(0.5), quantil(0.995)];
  const runden = (x: number, min: number, max: number) => Math.round(Math.min(max, Math.max(min, x)) * 100) / 100;
  const helligkeit = med > 0 && med < 1 ? runden(-Math.log2(Math.log(0.5) / Math.log(med)), -0.35, 0.35) : 0;
  const g = 2 ** -helligkeit;
  const [l, h] = [lo ** g, hi ** g];
  const k = Math.min(l < 0.5 ? 0.5 / (0.5 - l) : 1, h > 0.5 ? 0.5 / (h - 0.5) : 1);
  return { ...a, helligkeit, kontrast: runden(Math.log2(k), 0, 0.5) };
}

/** Helligkeits-Histogramm eines Bildes (verkleinert auf höchstens 256 px Kante). */
export function histogrammVon(bild: HTMLImageElement): number[] {
  const f = Math.min(1, 256 / Math.max(bild.naturalWidth, bild.naturalHeight));
  const c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(bild.naturalWidth * f));
  c.height = Math.max(1, Math.round(bild.naturalHeight * f));
  const ctx = c.getContext('2d')!;
  ctx.drawImage(bild, 0, 0, c.width, c.height);
  const d = ctx.getImageData(0, 0, c.width, c.height).data;
  const hist = new Array(256).fill(0);
  for (let i = 0; i < d.length; i += 4) hist[Math.round(LUMA[0] * d[i] + LUMA[1] * d[i + 1] + LUMA[2] * d[i + 2])]++;
  return hist;
}
