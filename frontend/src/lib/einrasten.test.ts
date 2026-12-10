import { expect, test } from 'vitest';
import { einrasten } from './einrasten';

const bogen = { w: 100, h: 150 };
const opts = { rand: 3, abstand: 3, toleranz: 2 };

test('rastet am Rand des Bogens ein', () => {
  expect(einrasten({ x: 4.5, y: 146 - 45 }, { w: 35, h: 45 }, [], bogen, opts)).toEqual({ x: 3, y: 102 });
});

test('bleibt frei, wenn kein Ziel in der Nähe ist', () => {
  expect(einrasten({ x: 20, y: 30 }, { w: 35, h: 45 }, [], bogen, opts)).toEqual({ x: 20, y: 30 });
});

test('rastet mit Abstand neben dem Nachbarn und bündig zu ihm ein', () => {
  const nachbar = { x: 3, y: 3, w: 35, h: 45 };
  // rechts neben dem Nachbarn: 3 + 35 + 3 = 41, oben bündig: 3
  expect(einrasten({ x: 42, y: 4 }, { w: 35, h: 45 }, [nachbar], bogen, opts)).toEqual({ x: 41, y: 3 });
  // unter dem Nachbarn: 3 + 45 + 3 = 51, links bündig
  expect(einrasten({ x: 2, y: 50 }, { w: 35, h: 45 }, [nachbar], bogen, opts)).toEqual({ x: 3, y: 51 });
});

test('wählt das nächste Ziel', () => {
  const nachbar = { x: 50, y: 0, w: 10, h: 10 };
  // Ziele für x bei Breite 10: 50 (bündig), 63 (rechts mit Abstand); 62 liegt näher an 63
  expect(einrasten({ x: 62, y: 70 }, { w: 10, h: 10 }, [nachbar], bogen, { ...opts, toleranz: 20 }).x).toBe(63);
});
