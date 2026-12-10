import { expect, test } from 'vitest';
import { formPfad } from './form';

test('Kontur eines Kreises als SVG-Pfad in mm', () => {
  expect(formPfad({ form: 'kreis', breite_mm: 70, hoehe_mm: 70, eckenradius_mm: 0 }))
    .toBe('M0 35A35 35 0 1 1 70 35A35 35 0 1 1 0 35Z');
});

test('Kontur eines Rechtecks mit Eckenradius, skaliert (k Pixel pro mm) und verschoben', () => {
  expect(formPfad({ form: 'rechteck', breite_mm: 35, hoehe_mm: 45, eckenradius_mm: 2 }, 2, 10, 20))
    .toBe('M14 20H76A4 4 0 0 1 80 24V106A4 4 0 0 1 76 110H14A4 4 0 0 1 10 106V24A4 4 0 0 1 14 20Z');
});
