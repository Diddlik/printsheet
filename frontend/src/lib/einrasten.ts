export interface Rechteck { x: number; y: number; w: number; h: number }

function naechstes(wert: number, ziele: number[], toleranz: number): number {
  let best = wert;
  let abst = toleranz;
  for (const z of ziele) {
    const d = Math.abs(z - wert);
    if (d <= abst) { best = z; abst = d; }
  }
  return best;
}

/**
 * Rastet eine Kopie (linke obere Ecke `pos`, Größe `groesse`, alles in mm) an den Bogenkanten,
 * am Rand und an den Nachbarn (bündig oder im Abstand) ein. Jede Achse für sich.
 */
export function einrasten(
  pos: { x: number; y: number },
  groesse: { w: number; h: number },
  andere: Rechteck[],
  bogen: { w: number; h: number },
  { rand, abstand, toleranz }: { rand: number; abstand: number; toleranz: number },
): { x: number; y: number } {
  const ziele = (laenge: number, gesamt: number, nachbarn: [number, number][]) => [
    0, rand, gesamt - laenge, gesamt - rand - laenge,
    ...nachbarn.flatMap(([a, l]) => [a, a + l - laenge, a + l + abstand, a - abstand - laenge]),
  ];
  return {
    x: naechstes(pos.x, ziele(groesse.w, bogen.w, andere.map((r) => [r.x, r.w])), toleranz),
    y: naechstes(pos.y, ziele(groesse.h, bogen.h, andere.map((r) => [r.y, r.h])), toleranz),
  };
}
