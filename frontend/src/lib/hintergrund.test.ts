import { expect, test } from 'vitest';
import { unschaerfePx } from './hintergrund';

test('Unschärfe: staerke ist mm auf dem Motiv (Standard 1), in Original-Pixeln staerke · skala', () => {
  const a = { cx: 0, cy: 0, skala: 40, winkel: 0 };
  expect(unschaerfePx({ art: 'unscharf' }, a)).toBe(40);
  expect(unschaerfePx({ art: 'unscharf', staerke: 2.5 }, a)).toBe(100);
});
