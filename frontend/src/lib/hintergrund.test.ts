import { expect, test } from 'vitest';
import { kantePx, unschaerfePx } from './hintergrund';

test('Unschärfe: staerke ist mm auf dem Motiv (Standard 1), in Original-Pixeln staerke · skala', () => {
  const a = { cx: 0, cy: 0, skala: 40, winkel: 0 };
  expect(unschaerfePx({ art: 'unscharf' }, a)).toBe(40);
  expect(unschaerfePx({ art: 'unscharf', staerke: 2.5 }, a)).toBe(100);
});

test('Kante: kante_mm ist mm auf dem Motiv (Standard 0,3), in Original-Pixeln kante_mm · skala', () => {
  const a = { cx: 0, cy: 0, skala: 40, winkel: 0 };
  expect(kantePx({ art: 'farbe' }, a)).toBeCloseTo(12);
  expect(kantePx({ art: 'farbe', kante_mm: 1 }, a)).toBe(40);
});
