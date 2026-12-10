import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from './App.svelte';

const kreis = { id: 'kreis', name: 'Kreis Ø70', form: 'kreis', breite_mm: 70, hoehe_mm: 70, eckenradius_mm: 0, regel: 'mittig', eingebaut: true };
const pass = { id: 'pass', name: 'Pass DE', form: 'rechteck', breite_mm: 35, hoehe_mm: 45, eckenradius_mm: 0, regel: 'pass_de', eingebaut: true };
const boegen = [
  { id: '10x15', name: '10×15', breite_mm: 100, hoehe_mm: 150, eingebaut: true },
  { id: 'a4', name: 'A4', breite_mm: 210, hoehe_mm: 297, eingebaut: true },
];
const foto = { id: 'f1', breite_px: 4000, hoehe_px: 3000, vorschau_skala: 0.4, gesicht: null, freistellung: 'laeuft' };

let platz: number;
let layoutAnfragen: any[];
let fetchMock: ReturnType<typeof vi.fn>;

class FakeXhr {
  upload = { onprogress: null as null | ((e: ProgressEvent) => void) };
  onload: null | (() => void) = null;
  onerror: null | (() => void) = null;
  status = 200;
  responseText = JSON.stringify(foto);
  open() {}
  setRequestHeader() {}
  send() { setTimeout(() => this.onload?.()); }
}

beforeEach(() => {
  localStorage.clear();
  platz = 99;
  layoutAnfragen = [];
  URL.createObjectURL = vi.fn(() => 'blob:x');
  vi.stubGlobal('XMLHttpRequest', FakeXhr);
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/health') return Response.json({ ok: true, gpu: 'GPU' });
    if (url === '/api/vorlagen') return Response.json([kreis, pass]);
    if (url === '/api/boegen') return Response.json(boegen);
    if (url === '/api/ausrichtung') return Response.json({ cx: 2000, cy: 1500, skala: 40, winkel: 0 });
    if (url === '/api/fotos/f1') return Response.json(foto);
    if (url.startsWith('/api/fotos/')) return new Response('bild');
    if (url === '/api/layout') {
      const a = JSON.parse(init!.body as string);
      layoutAnfragen.push(a);
      const kopien: any[] = [];
      const ueberlauf: any[] = [];
      for (const m of a.motive) {
        const passt = Math.min(m.anzahl, platz - kopien.length);
        for (let i = 0; i < passt; i++) kopien.push({ motiv_id: m.id, x_mm: 3, y_mm: 3 + i * 75 });
        if (m.anzahl > passt) ueberlauf.push({ motiv_id: m.id, anzahl: m.anzahl - passt });
      }
      return Response.json({ kopien, ueberlauf });
    }
    return new Response(null, { status: 404 });
  });
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

async function hochladen() {
  const eingabe = screen.getByLabelText('Foto auswählen') as HTMLInputElement;
  await fireEvent.change(eingabe, { target: { files: [new File(['x'], 'oma.jpg', { type: 'image/jpeg' })] } });
  return screen.findByRole('region', { name: 'Motive' });
}

test('zeigt Titel und Serverstatus aus /api/health', async () => {
  render(App);
  expect(screen.getByRole('heading', { name: 'printsheet' })).toBeTruthy();
  expect(await screen.findByText('Server bereit (GPU)')).toBeTruthy();
});

test('meldet, wenn der Server nicht erreichbar ist', async () => {
  fetchMock.mockImplementation(async () => { throw new TypeError('offline'); });
  render(App);
  expect(await screen.findByText('Server nicht erreichbar')).toBeTruthy();
});

test('Start: große Upload-Fläche mit Dateiauswahl und Kamera, Export sichtbar aber gesperrt', async () => {
  render(App);
  const datei = screen.getByLabelText('Foto auswählen') as HTMLInputElement;
  expect(datei.type).toBe('file');
  expect(datei.multiple).toBe(true);
  const kamera = screen.getByLabelText('Mit der Kamera aufnehmen') as HTMLInputElement;
  expect(kamera.getAttribute('capture')).toBe('environment');
  const exportKnopf = screen.getByRole('button', { name: 'Exportieren' }) as HTMLButtonElement;
  expect(exportKnopf.disabled).toBe(true);
});

test('nach dem Upload liegt das Motiv mit der Vorlage auf dem Bogen', async () => {
  platz = 2;
  render(App);
  const motive = await hochladen();
  const vorlage = (await within(motive).findByLabelText('Vorlage')) as HTMLSelectElement;
  expect(vorlage.value).toBe('kreis');
  expect(await screen.findAllByRole('button', { name: /^Kopie \d von Kreis Ø70/ })).toHaveLength(2);
  expect(screen.getByRole('group', { name: /Bogen 10×15, hochkant/ })).toBeTruthy();
  expect(await screen.findByText('Freistellung läuft …')).toBeTruthy();
  expect((screen.getByRole('button', { name: 'Exportieren' }) as HTMLButtonElement).disabled).toBe(false);
});

test('Anzahl erhöhen ordnet neu an', async () => {
  platz = 2;
  render(App);
  const motive = await hochladen();
  await within(motive).findByLabelText('Vorlage');
  await screen.findAllByRole('button', { name: /^Kopie/ });
  platz = 99;
  await fireEvent.click(within(motive).getByRole('button', { name: 'Anzahl erhöhen' }));
  await vi.waitFor(() => expect(layoutAnfragen.at(-1).motive[0].anzahl).toBe(3));
  await vi.waitFor(() => expect(screen.getAllByRole('button', { name: /^Kopie \d von/ })).toHaveLength(3));
});

test('Überlauf: rote Kopien neben dem Bogen, Export gesperrt, Knöpfe zum Lösen', async () => {
  platz = 2;
  render(App);
  const motive = await hochladen();
  await screen.findAllByRole('button', { name: /^Kopie/ });
  await fireEvent.click(within(motive).getByRole('button', { name: 'Anzahl erhöhen' }));
  const hinweis = await screen.findByRole('alert');
  expect(hinweis.textContent).toContain('1 Kopie passt nicht auf den Bogen');
  expect(screen.getAllByLabelText(/passt nicht/)).toHaveLength(1);
  expect((screen.getByRole('button', { name: 'Exportieren' }) as HTMLButtonElement).disabled).toBe(true);

  await fireEvent.click(within(hinweis).getByRole('button', { name: 'Größerer Bogen' }));
  await vi.waitFor(() => expect(layoutAnfragen.at(-1).bogen.id).toBe('a4'));
  expect(within(hinweis).getByRole('button', { name: 'Anzahl verringern' })).toBeTruthy();
  expect(within(hinweis).getByRole('button', { name: 'Bogen drehen' })).toBeTruthy();
});

test('Überlauf: ohne Rand und Abstand platzieren, mit Warnung und Weg zurück zu 3 mm', async () => {
  platz = 1;
  render(App);
  const motive = await hochladen();
  await screen.findAllByRole('button', { name: /^Kopie/ });
  await fireEvent.click(within(motive).getByRole('button', { name: 'Anzahl erhöhen' }));
  expect(screen.queryByText(/Rand oder Abstand unter 3 mm/)).toBeNull();

  await fireEvent.click(within(await screen.findByRole('alert')).getByRole('button', { name: 'Ohne Rand und Abstand' }));
  await vi.waitFor(() => expect(layoutAnfragen.at(-1)).toMatchObject({ rand_mm: 0, abstand_mm: 0 }));
  const warnung = (await screen.findByText('Rand oder Abstand unter 3 mm.')).closest('[role="status"]') as HTMLElement;

  await fireEvent.click(within(warnung).getByRole('button', { name: 'Wieder 3 mm' }));
  await vi.waitFor(() => expect(layoutAnfragen.at(-1)).toMatchObject({ rand_mm: 3, abstand_mm: 3 }));
  await vi.waitFor(() => expect(screen.queryByText(/Rand oder Abstand unter 3 mm/)).toBeNull());
});

test('Ablegen auf der Upload-Fläche lädt jede Datei nur einmal hoch', async () => {
  const gesendet = vi.spyOn(FakeXhr.prototype, 'send');
  render(App);
  const flaeche = screen.getByRole('group', { name: 'Fotos hochladen' });
  const datei = new File(['x'], 'oma.jpg', { type: 'image/jpeg' });
  await fireEvent.drop(flaeche, { dataTransfer: { files: [datei] } });
  await screen.findAllByRole('button', { name: /^Kopie/ });
  expect(gesendet).toHaveBeenCalledTimes(1);
});

test('„Neu“ führt zurück zum Start', async () => {
  render(App);
  await hochladen();
  await screen.findAllByRole('button', { name: /^Kopie/ });
  await fireEvent.click(screen.getByRole('button', { name: 'Neu' }));
  expect(await screen.findByLabelText('Foto auswählen')).toBeTruthy();
  expect(screen.queryByRole('region', { name: 'Motive' })).toBeNull();
});

test('Rückgängig und Wiederholen über die Kopfzeile', async () => {
  platz = 2;
  render(App);
  const motive = await hochladen();
  await screen.findAllByRole('button', { name: /^Kopie/ });
  platz = 99;
  await fireEvent.click(within(motive).getByRole('button', { name: 'Anzahl erhöhen' }));
  await vi.waitFor(() => expect(screen.getAllByRole('button', { name: /^Kopie \d von/ })).toHaveLength(3));
  await fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }));
  expect(screen.getAllByRole('button', { name: /^Kopie \d von/ })).toHaveLength(2);
  await fireEvent.click(screen.getByRole('button', { name: 'Wiederholen' }));
  expect(screen.getAllByRole('button', { name: /^Kopie \d von/ })).toHaveLength(3);
});
