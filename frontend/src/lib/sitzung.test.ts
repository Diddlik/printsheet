import { get } from 'svelte/store';
import { beforeEach, expect, test, vi } from 'vitest';
import type { Api, Bogen, Foto, LayoutAnfrage, Vorlage } from './api';
import { createSitzung } from './sitzung';

const kreis: Vorlage = { id: 'kreis', name: 'Kreis Ø70', form: 'kreis', breite_mm: 70, hoehe_mm: 70, eckenradius_mm: 0, regel: 'mittig', eingebaut: true };
const pass: Vorlage = { id: 'pass', name: 'Pass DE', form: 'rechteck', breite_mm: 35, hoehe_mm: 45, eckenradius_mm: 0, regel: 'pass_de', eingebaut: true };
const b10x15: Bogen = { id: '10x15', name: '10×15', breite_mm: 100, hoehe_mm: 150, eingebaut: true };
const b13x18: Bogen = { id: '13x18', name: '13×18', breite_mm: 130, hoehe_mm: 180, eingebaut: true };
const a4: Bogen = { id: 'a4', name: 'A4', breite_mm: 210, hoehe_mm: 297, eingebaut: true };

const foto = (id: string): Foto => ({ id, breite_px: 4000, hoehe_px: 3000, vorschau_skala: 0.4, gesicht: null, freistellung: 'fertig' });
const original = (name = 'a.jpg') => new File(['x'], name, { type: 'image/jpeg' });

/** Fake-Layout: legt alle Kopien in eine Reihe, ab `platz` Kopien gibt es Überlauf. */
let platz = 99;
function fakeLayout(a: LayoutAnfrage) {
  const kopien = [];
  const ueberlauf = [];
  let n = 0;
  for (const m of a.motive) {
    let rest = 0;
    for (let i = 0; i < m.anzahl; i++) {
      if (n < platz) kopien.push({ motiv_id: m.id, x_mm: n * 10, y_mm: 0 }), n++;
      else rest++;
    }
    if (rest) ueberlauf.push({ motiv_id: m.id, anzahl: rest });
  }
  return Promise.resolve({ kopien, ueberlauf });
}

let api: Api;
let speicher: Storage;
let fotoNr = 0;
beforeEach(() => {
  platz = 99;
  fotoNr = 0;
  localStorage.clear();
  speicher = localStorage;
  api = {
    vorlagen: vi.fn(async () => [pass, kreis]),
    boegen: vi.fn(async () => [a4, b13x18, b10x15]),
    fotoHochladen: vi.fn(async (_d: File, fortschritt?: (p: number) => void) => {
      fortschritt?.(0.5);
      return foto(`f${++fotoNr}`);
    }),
    foto: vi.fn(async (id: string) => foto(id)),
    ausrichtung: vi.fn(async () => ({ cx: 2000, cy: 1500, skala: 40, winkel: 0 })),
    layout: vi.fn(fakeLayout),
  } as unknown as Api;
});

async function bereit() {
  const s = createSitzung(api, speicher);
  await s.laden();
  return s;
}
const letzteLayoutAnfrage = (): LayoutAnfrage => vi.mocked(api.layout).mock.calls.at(-1)![0];

test('„Bogen füllen“ setzt die Anzahl auf so viele Kopien wie passen, rückgängig machbar', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const id = get(s).motive[0].id;
  await s.motivAnzahl(id, 1);
  platz = 6;
  await s.bogenFuellen(id);
  expect(get(s).motive[0].anzahl).toBe(6);
  expect(get(s).kopien).toHaveLength(6);
  expect(get(s).ueberlauf).toEqual([]);
  s.zurueck();
  expect(get(s).motive[0].anzahl).toBe(1);
});

test('startet mit Bogen 10×15 hochkant und Rand/Abstand 3 mm', async () => {
  const s = await bereit();
  const z = get(s);
  expect(z.bogen).toEqual(b10x15);
  expect(z.quer).toBe(false);
  expect(z.rand_mm).toBe(3);
  expect(z.abstand_mm).toBe(3);
  expect(z.vorlagen).toEqual([pass, kreis]);
});

test('nach dem Upload kommt ein Motiv mit Ausschnitt aus /api/ausrichtung und füllt den Bogen', async () => {
  platz = 2;
  const s = await bereit();
  await s.hochladen([original()]);
  const z = get(s);
  expect(z.fotos.map((f) => f.id)).toEqual(['f1']);
  expect(z.motive).toHaveLength(1);
  const m = z.motive[0];
  expect(m.foto_id).toBe('f1');
  expect(m.vorlage).toEqual(kreis); // ohne zuletzt genutzte Vorlage: Kreis Ø70 wie im ursprünglichen Skript
  expect(m.ausschnitt).toEqual({ cx: 2000, cy: 1500, skala: 40, winkel: 0 });
  expect(m.hintergrund).toEqual({ art: 'original' });
  expect(api.ausrichtung).toHaveBeenCalledWith('f1', kreis);
  // erstes Motiv füllt den Bogen: so viele Kopien wie passen
  expect(m.anzahl).toBe(2);
  expect(z.kopien).toHaveLength(2);
  expect(z.ueberlauf).toEqual([]);
});

test('zeigt den Fortschritt des Uploads, solange er läuft', async () => {
  let fertig!: (f: Foto) => void;
  vi.mocked(api.fotoHochladen).mockImplementationOnce((_d, p) => {
    p?.(0.3);
    return new Promise((r) => (fertig = r));
  });
  const s = await bereit();
  const laeuft = s.hochladen([original('urlaub.jpg')]);
  await vi.waitFor(() => expect(get(s).uploads).toEqual([expect.objectContaining({ name: 'urlaub.jpg', fortschritt: 0.3 })]));
  fertig(foto('f9'));
  await laeuft;
  expect(get(s).uploads).toEqual([]);
});

test('ein fehlgeschlagener Upload bleibt mit Meldung stehen', async () => {
  vi.mocked(api.fotoHochladen).mockRejectedValueOnce(new Error('Kein Bild'));
  const s = await bereit();
  await s.hochladen([original('x.txt')]);
  expect(get(s).uploads).toEqual([expect.objectContaining({ name: 'x.txt', fehler: 'Kein Bild' })]);
  expect(get(s).motive).toEqual([]);
});

test('neue Motive nehmen die zuletzt genutzte Vorlage, auch nach „Neu“', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  await s.motivVorlage(get(s).motive[0].id, pass);
  expect(get(s).motive[0].vorlage).toEqual(pass);
  expect(api.ausrichtung).toHaveBeenLastCalledWith('f1', pass);

  s.neu();
  await s.hochladen([original()]);
  expect(get(s).motive[0].vorlage).toEqual(pass);
});

test('Anzahl, Duplizieren und Löschen ordnen neu an', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const id = get(s).motive[0].id;
  await s.motivAnzahl(id, 3);
  expect(letzteLayoutAnfrage().motive).toEqual([{ id, vorlage: kreis, anzahl: 3 }]);
  expect(get(s).kopien).toHaveLength(3);

  await s.duplizieren(id);
  const [a, b] = get(s).motive;
  expect(b.id).not.toBe(a.id);
  expect({ ...b, id: a.id }).toEqual(a);
  expect(get(s).kopien).toHaveLength(6);

  await s.loeschen(a.id);
  expect(get(s).motive.map((m) => m.id)).toEqual([b.id]);
  expect(get(s).kopien.every((k) => k.motiv_id === b.id)).toBe(true);
});

test('die Anzahl bleibt mindestens 1', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const id = get(s).motive[0].id;
  await s.motivAnzahl(id, 0);
  expect(get(s).motive[0].anzahl).toBe(1);
});

test('Bogen drehen, Rand und Abstand gehen in das Layout ein', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  await s.drehen();
  expect(letzteLayoutAnfrage().bogen).toEqual({ ...b10x15, breite_mm: 150, hoehe_mm: 100 });
  await s.abstaende(5, 4);
  expect(letzteLayoutAnfrage()).toMatchObject({ rand_mm: 5, abstand_mm: 4 });
  await s.bogenWaehlen(a4);
  expect(letzteLayoutAnfrage().bogen).toEqual({ ...a4, breite_mm: 297, hoehe_mm: 210 });
});

test('Rückgängig und Wiederholen', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const id = get(s).motive[0].id;
  const vorher = get(s).motive[0].anzahl;
  await s.motivAnzahl(id, vorher + 1);
  expect(get(s).kannZurueck).toBe(true);

  s.zurueck();
  expect(get(s).motive[0].anzahl).toBe(vorher);
  expect(get(s).kopien).toHaveLength(vorher);
  expect(get(s).kannVor).toBe(true);

  s.vor();
  expect(get(s).motive[0].anzahl).toBe(vorher + 1);
  expect(get(s).kannVor).toBe(false);
});

test('Kopien lassen sich von Hand verschieben, ohne neu anzuordnen', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const aufrufe = vi.mocked(api.layout).mock.calls.length;
  s.kopieVerschieben(0, 12, 34);
  expect(get(s).kopien[0]).toMatchObject({ x_mm: 12, y_mm: 34 });
  expect(api.layout).toHaveBeenCalledTimes(aufrufe);
  s.zurueck();
  expect(get(s).kopien[0]).toMatchObject({ x_mm: 0, y_mm: 0 });
});

test('Überlauf lösen: Anzahl verringern oder größerer Bogen', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const id = get(s).motive[0].id;
  platz = 4;
  await s.motivAnzahl(id, 6);
  expect(get(s).ueberlauf).toEqual([{ motiv_id: id, anzahl: 2 }]);

  await s.ueberlaufVerringern();
  expect(get(s).motive[0].anzahl).toBe(4);
  expect(get(s).ueberlauf).toEqual([]);

  await s.motivAnzahl(id, 6);
  await s.groessererBogen();
  expect(get(s).bogen).toEqual(b13x18);
});

test('der Stand bleibt beim Neuladen erhalten, „Neu“ beginnt eine neue Sitzung', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const id = s.sitzungId();
  const vorher = get(s);

  const nachLaden = await bereit();
  expect(nachLaden.sitzungId()).toBe(id);
  expect(get(nachLaden).motive).toEqual(vorher.motive);
  expect(get(nachLaden).fotos).toEqual(vorher.fotos);
  expect(get(nachLaden).kopien).toEqual(vorher.kopien);

  nachLaden.neu();
  expect(nachLaden.sitzungId()).not.toBe(id);
  expect(get(nachLaden).motive).toEqual([]);
  expect(get(nachLaden).fotos).toEqual([]);
  expect(get(nachLaden).bogen).toEqual(b10x15);
  expect(get(nachLaden).kannZurueck).toBe(false);
});

test('beim Neuladen gelten geänderte Maße des gewählten Bogens, die Ausrichtung bleibt', async () => {
  const eigener: Bogen = { id: 'eigen', name: 'Eigen', breite_mm: 90, hoehe_mm: 130, eingebaut: false };
  vi.mocked(api.boegen).mockResolvedValue([b10x15, eigener]);
  const s = await bereit();
  await s.bogenWaehlen(eigener);
  await s.drehen();

  const geaendert = { ...eigener, breite_mm: 89, hoehe_mm: 127 };
  vi.mocked(api.boegen).mockResolvedValue([b10x15, geaendert]);
  const nachLaden = await bereit();

  expect(get(nachLaden).bogen).toEqual(geaendert);
  expect(get(nachLaden).quer).toBe(true);
});

test('beim Neuladen fällt ein gelöschter Bogen auf 10×15 zurück, die Ausrichtung bleibt', async () => {
  const eigener: Bogen = { id: 'eigen', name: 'Eigen', breite_mm: 90, hoehe_mm: 130, eingebaut: false };
  vi.mocked(api.boegen).mockResolvedValue([b10x15, eigener]);
  const s = await bereit();
  await s.bogenWaehlen(eigener);
  await s.drehen();

  vi.mocked(api.boegen).mockResolvedValue([a4, b10x15]);
  const nachLaden = await bereit();

  expect(get(nachLaden).bogen).toEqual(b10x15);
  expect(get(nachLaden).quer).toBe(true);
});

test('fragt den Stand der Freistellung ab, bis sie fertig ist', async () => {
  vi.useFakeTimers();
  try {
    vi.mocked(api.fotoHochladen).mockResolvedValueOnce({ ...foto('f1'), freistellung: 'laeuft' });
    vi.mocked(api.foto).mockResolvedValueOnce({ ...foto('f1'), freistellung: 'laeuft' });
    const s = await bereit();
    await s.hochladen([original()]);
    expect(get(s).fotos[0].freistellung).toBe('laeuft');
    await vi.advanceTimersByTimeAsync(2000);
    expect(get(s).fotos[0].freistellung).toBe('laeuft');
    await vi.advanceTimersByTimeAsync(2000);
    expect(get(s).fotos[0].freistellung).toBe('fertig');
    await vi.advanceTimersByTimeAsync(10000);
    expect(api.foto).toHaveBeenCalledTimes(2);
  } finally {
    vi.useRealTimers();
  }
});

test('Einstiegspunkte für Editor und Export', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  const m = get(s).motive[0];
  s.motivBearbeiten(m.id);
  expect(get(s.editorMotiv)).toBe(m.id);

  s.motivAendern(m.id, { ausschnitt: { cx: 1, cy: 2, skala: 3, winkel: 4 }, hintergrund: { art: 'farbe', farbe: '#ffffff' } });
  expect(get(s).motive[0]).toMatchObject({ ausschnitt: { cx: 1, cy: 2, skala: 3, winkel: 4 }, hintergrund: { art: 'farbe', farbe: '#ffffff' } });

  s.exportOeffnen();
  expect(get(s.exportDialog)).toBe(true);
  expect(s.exportDaten()).toEqual({ bogen: b10x15, motive: get(s).motive, kopien: get(s).kopien });
});

test('aus einem vorhandenen Foto entsteht ein weiteres Motiv', async () => {
  const s = await bereit();
  await s.hochladen([original()]);
  await s.motivAusFoto('f1');
  const z = get(s);
  expect(z.motive.map((m) => m.foto_id)).toEqual(['f1', 'f1']);
  expect(z.motive[1].anzahl).toBe(1);
  // das erste Motiv hat den Bogen gefüllt, also läuft das neue über
  expect(z.ueberlauf).toEqual([{ motiv_id: z.motive[1].id, anzahl: 1 }]);
});

test('die Sitzungs-ID ist eine UUID, auch ohne crypto.randomUUID (HTTP im LAN)', () => {
  const s = createSitzung(api, speicher);
  expect(s.sitzungId()).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
});
