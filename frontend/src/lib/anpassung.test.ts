import { expect, test } from 'vitest';
import { auto, farbmatrix, neutral, NEUTRAL, ton, tonkurve, voll } from './anpassung';

// Dieselben Testwerte stehen in backend/tests/test_anpassung.py: Vorschau und Export rechnen gleich.
const TON: [object, number[]][] = [
  [{ helligkeit: 0.5 }, [0.196288, 0.375214, 0.612547, 0.815934, 0.928206]],
  [{ kontrast: 0.5 }, [0.0, 0.146447, 0.5, 0.853553, 1.0]],
  [{ schatten: 1 }, [0.181, 0.390625, 0.625, 0.796875, 0.909]],
  [{ lichter: -1 }, [0.091, 0.203125, 0.375, 0.609375, 0.819]],
  [{ helligkeit: -0.3, kontrast: 0.4, schatten: 0.5, lichter: -0.5 }, [0.0, 0.130556, 0.413101, 0.712745, 0.948324]],
];

test.each(TON)('Tonkurve %o wie im Export', (werte, erwartet) => {
  const a = voll(werte);
  [0.1, 0.25, 0.5, 0.75, 0.9].forEach((v, i) => expect(ton(a, v)).toBeCloseTo(erwartet[i], 6));
});

test('Farbmatrix wie im Export', () => {
  const erwartet = [[0.642678, 0.379056, 0.038266], [0.1063, 0.8576, 0.0361], [0.099922, 0.336144, 0.503934]];
  farbmatrix(voll({ saettigung: -0.5, waerme: 0.5 })).forEach((z, i) => z.forEach((x, j) => expect(x).toBeCloseTo(erwartet[i][j], 6)));
});

test('neutrale Tonkurve ist die Identität', () => {
  expect(tonkurve(NEUTRAL).map((x) => Math.round(x * 255))).toEqual(Array.from({ length: 256 }, (_, i) => i));
  expect(neutral(undefined)).toBe(true);
  expect(neutral({ waerme: 0.1 })).toBe(false);
});

test('Auto hellt ein flaues, dunkles Foto auf und spreizt den Kontrast', () => {
  const hist = new Array(256).fill(0);
  for (let i = 40; i <= 120; i++) hist[i] = 10;
  const a = auto(hist, voll({ waerme: 0.3 }));
  expect(a.helligkeit).toBeGreaterThan(0);
  expect(a.kontrast).toBeGreaterThan(0);
  expect(a.waerme).toBe(0.3);
  expect(ton(a, 120 / 255)).toBeGreaterThan(0.55); // vorher 0,47
});

test('Auto lässt ein ausgewogenes Foto nahezu unverändert', () => {
  const hist = new Array(256).fill(1);
  const a = auto(hist, NEUTRAL);
  expect(Math.abs(a.helligkeit)).toBeLessThanOrEqual(0.02);
  expect(a.kontrast).toBeLessThanOrEqual(0.02);
});
