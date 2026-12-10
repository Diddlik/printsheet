import { expect, test } from 'vitest';
import Konva from 'konva';
import { bewegen, bildAttribute, dpi, passHilfslinien, svgTransform, unschaerfePx, zoomen, zuOriginal } from './ausschnitt';

const nah = (p: { x: number; y: number }) => ({ x: +p.x.toFixed(6), y: +p.y.toFixed(6) });

// Erwartete Werte aus der affinen Abbildung in backend/app/export.py (_ausschnitt):
// quelle = (cos·dx + sin·dy + cx, −sin·dx + cos·dy + cy), dx/dy in Foto-Pixeln ab der Mitte der Vorlage.
test('Punkt in der Vorlage entspricht dem Original-Pixel wie im Export (winkel im Uhrzeigersinn)', () => {
  const a = { cx: 100, cy: 50, skala: 1, winkel: 90 };
  // 1 Bildschirm-Pixel rechts der Mitte, 1 px pro mm
  expect(nah(zuOriginal(a, { x: 1, y: 0 }, 1))).toEqual({ x: 100, y: 49 });
  expect(nah(zuOriginal(a, { x: 0, y: 1 }, 1))).toEqual({ x: 101, y: 50 });
});

test('Bildschirm-Pixel werden über px/mm und skala in Original-Pixel umgerechnet', () => {
  const a = { cx: 2000, cy: 1500, skala: 40, winkel: 0 };
  // 10 Bildschirm-Pixel bei 5 px/mm = 2 mm = 80 Foto-Pixel
  expect(zuOriginal(a, { x: 10, y: -10 }, 5)).toEqual({ x: 2080, y: 1420 });
});

test('Ziehen mit einem Finger verschiebt das Foto mit, der Mittelpunkt wandert entgegen', () => {
  const a = { cx: 2000, cy: 1500, skala: 40, winkel: 0 };
  // 50 px nach rechts bei 5 px/mm = 10 mm = 400 Foto-Pixel
  expect(bewegen(a, [{ x: 0, y: 0 }], [{ x: 50, y: 0 }], 5)).toEqual({ cx: 1600, cy: 1500, skala: 40, winkel: 0 });
});

test('Ziehen bei gedrehtem Foto folgt dem Finger auf dem Bildschirm', () => {
  const a = { cx: 100, cy: 50, skala: 1, winkel: 90 };
  // Foto 90° im Uhrzeigersinn: Bildschirm-rechts ist im Original oben (siehe erster Test)
  const b = bewegen(a, [{ x: 0, y: 0 }], [{ x: 1, y: 0 }], 1);
  expect(nah({ x: b.cx, y: b.cy })).toEqual({ x: 100, y: 51 });
});

test('Zwei Finger auseinander zoomen um ihre Mitte, der Punkt darunter bleibt stehen', () => {
  const a = { cx: 1000, cy: 1000, skala: 10, winkel: 0 };
  const b = bewegen(a, [{ x: 10, y: 0 }, { x: 30, y: 0 }], [{ x: 0, y: 0 }, { x: 40, y: 0 }], 1);
  // Abstand 20 → 40: doppelt so groß, also halbe skala. Mitte (20,0) lag auf Original (1200,1000) und bleibt dort.
  expect(b).toEqual({ cx: 1100, cy: 1000, skala: 5, winkel: 0 });
});

test('Zwei Finger drehen im Uhrzeigersinn, der Winkel wächst', () => {
  const a = { cx: 1000, cy: 1000, skala: 10, winkel: 0 };
  const b = bewegen(a, [{ x: -10, y: 0 }, { x: 10, y: 0 }], [{ x: 0, y: -10 }, { x: 0, y: 10 }], 1);
  expect({ ...b, cx: +b.cx.toFixed(6), cy: +b.cy.toFixed(6) }).toEqual({ cx: 1000, cy: 1000, skala: 10, winkel: 90 });
});

test('Konva-Attribute des Vorschaubilds legen jedes Original-Pixel an seine Bildschirmstelle', () => {
  const a = { cx: 2000, cy: 1500, skala: 40, winkel: 12 };
  const mitteBild = { x: 200, y: 300 };
  // Konva.Image braucht ein Canvas; die Transformation ist für alle Knoten gleich.
  const bild = new Konva.Group(bildAttribute(a, 0.4, 5, mitteBild));
  const p = { x: 37, y: -21 };
  const q = zuOriginal(a, p, 5);
  const auf = bild.getAbsoluteTransform().point({ x: q.x * 0.4, y: q.y * 0.4 });
  expect(nah(auf)).toEqual({ x: 237, y: 279 });
});

test('SVG-Transformation für ein Foto in Original-Pixeln, Vorlage in mm mit Mitte bei `mitte`', () => {
  const a = { cx: 500, cy: 400, skala: 20, winkel: 90 };
  expect(svgTransform(a, { x: 5, y: 4 })).toBe('translate(5 4) rotate(90) scale(0.05) translate(-500 -400)');
});

test('Hilfslinien für Pass DE 35×45: Augenlinie wie die Ausrichtungsregel, Kopfhöhe 32–36 mm', () => {
  expect(passHilfslinien({ breite_mm: 35, hoehe_mm: 45 })).toEqual({
    mitte_x: 17.5, augen_y: 21.6, scheitel: [3.6, 5.6], kinn: [37.6, 39.6],
  });
});

test('Unschärfe: staerke ist mm auf dem Motiv (Standard 1), in Original-Pixeln staerke · skala', () => {
  const a = { cx: 0, cy: 0, skala: 40, winkel: 0 };
  expect(unschaerfePx({ art: 'unscharf' }, a)).toBe(40);
  expect(unschaerfePx({ art: 'unscharf', staerke: 2.5 }, a)).toBe(100);
});

test('dpi eines Ausschnitts', () => {
  expect(dpi({ cx: 0, cy: 0, skala: 10, winkel: 0 })).toBeCloseTo(254);
});

test('Mausrad zoomt um den Zeiger', () => {
  const a = { cx: 1000, cy: 1000, skala: 10, winkel: 0 };
  // Zeiger 10 px links der Mitte liegt auf Original x = 900; nach Zoom ×2 bleibt er dort
  expect(zoomen(a, 2, { x: -10, y: 0 }, 1)).toEqual({ cx: 950, cy: 1000, skala: 5, winkel: 0 });
});
