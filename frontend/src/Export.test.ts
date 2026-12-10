// Ticket 10: Vorlagen- und Bogen-Verwaltung, Export-Dialog, „Bogen füllen“, Motiv als PNG.
import { cleanup, fireEvent, render, screen, within } from '@testing-library/svelte';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import App from './App.svelte';

const kreis = { id: 'kreis', name: 'Kreis Ø70', form: 'kreis', breite_mm: 70, hoehe_mm: 70, eckenradius_mm: 0, regel: 'mittig', eingebaut: true };
const boegen = [{ id: '10x15', name: '10×15', breite_mm: 100, hoehe_mm: 150, eingebaut: true }];
const foto = { id: 'f1', breite_px: 4000, hoehe_px: 3000, vorschau_skala: 0.4, gesicht: null, freistellung: 'fertig' };

let platz: number;
let vorlagen: any[];
let anfragen: { url: string; methode: string; daten: any }[];
let antworten: Record<string, () => Response>;

class FakeXhr {
  upload = { onprogress: null };
  onload: null | (() => void) = null;
  status = 200;
  responseText = JSON.stringify(foto);
  open() {}
  setRequestHeader() {}
  send() { setTimeout(() => this.onload?.()); }
}

beforeEach(() => {
  localStorage.clear();
  platz = 4;
  vorlagen = [kreis];
  anfragen = [];
  antworten = {};
  URL.createObjectURL = vi.fn(() => 'blob:x');
  URL.revokeObjectURL = vi.fn();
  HTMLAnchorElement.prototype.click = vi.fn();
  vi.stubGlobal('XMLHttpRequest', FakeXhr);
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const methode = init?.method ?? 'GET';
    const daten = typeof init?.body === 'string' ? JSON.parse(init.body) : undefined;
    anfragen.push({ url, methode, daten });
    if (antworten[`${methode} ${url}`]) return antworten[`${methode} ${url}`]();
    if (url === '/api/health') return Response.json({ ok: true, gpu: 'GPU' });
    if (url === '/api/vorlagen' && methode === 'GET') return Response.json(vorlagen);
    if (url === '/api/boegen' && methode === 'GET') return Response.json(boegen);
    if (url === '/api/ausrichtung') return Response.json({ cx: 2000, cy: 1500, skala: 40, winkel: 0 });
    if (url === '/api/fotos/f1') return Response.json(foto);
    if (url.startsWith('/api/fotos/')) return new Response('bild');
    if (url === '/api/layout') {
      const kopien: any[] = [];
      const ueberlauf: any[] = [];
      for (const m of daten.motive) {
        const passt = Math.min(m.anzahl, platz - kopien.length);
        for (let i = 0; i < passt; i++) kopien.push({ motiv_id: m.id, x_mm: 3, y_mm: 3 });
        if (m.anzahl > passt) ueberlauf.push({ motiv_id: m.id, anzahl: m.anzahl - passt });
      }
      return Response.json({ kopien, ueberlauf });
    }
    return new Response(null, { status: 404 });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

async function mitMotiv() {
  render(App);
  const eingabe = screen.getByLabelText('Foto auswählen') as HTMLInputElement;
  await fireEvent.change(eingabe, { target: { files: [new File(['x'], 'oma.jpg', { type: 'image/jpeg' })] } });
  const motive = await screen.findByRole('region', { name: 'Motive' });
  await within(motive).findByLabelText('Vorlage');
  await vi.waitFor(() => expect(screen.getAllByRole('button', { name: /^Kopie \d von/ })).toHaveLength(platz));
  return motive;
}

test('„Bogen füllen“ am Motiv setzt die Anzahl auf so viele, wie passen', async () => {
  const motive = await mitMotiv();
  await fireEvent.click(within(motive).getByRole('button', { name: 'Anzahl verringern' }));
  await vi.waitFor(() => expect(within(motive).getByText('3×')).toBeTruthy());
  await fireEvent.click(within(motive).getByRole('button', { name: 'Bogen füllen' }));
  await vi.waitFor(() => expect(within(motive).getByText('4×')).toBeTruthy());
});

test('Export-Dialog: Standardwerte, Druckhinweis, dpi und Warnungen, Download', async () => {
  antworten['POST /api/export'] = () => new Response('jpg', {
    headers: { 'X-Dpi': '287', 'X-Warnungen': JSON.stringify(['Motiv Kreis Ø70 hat nur 287 dpi']) },
  });
  await mitMotiv();
  await fireEvent.click(screen.getByRole('button', { name: 'Exportieren' }));
  const dialog = screen.getByRole('dialog', { name: 'Bogen exportieren' });
  expect((within(dialog).getByLabelText('JPG') as HTMLInputElement).checked).toBe(true);
  expect((within(dialog).getByLabelText('Schnittlinie') as HTMLInputElement).checked).toBe(true);
  expect((within(dialog).getByLabelText('Schnittmarken') as HTMLInputElement).checked).toBe(false);
  expect(within(dialog).getByText(/Mit 100 % drucken, nicht an Seite anpassen/)).toBeTruthy();

  await fireEvent.click(within(dialog).getByLabelText('PDF'));
  await fireEvent.click(within(dialog).getByLabelText('Schnittmarken'));
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Bogen exportieren' }));

  expect(await within(dialog).findByText(/^Auflösung:/)).toBeTruthy();
  expect(within(dialog).getByText(/^Auflösung:/).textContent).toContain('287 dpi');
  expect(within(dialog).getByText('Motiv Kreis Ø70 hat nur 287 dpi')).toBeTruthy();
  const a = anfragen.find((x) => x.url === '/api/export')!.daten;
  expect(a.format).toBe('pdf');
  expect(a.schnittlinie).toEqual({ an: true, farbe: '#c8c8c8', staerke_mm: 0.25 });
  expect(a.schnittmarken).toEqual({ an: true });
  expect(a.kopien).toHaveLength(4);
  expect(a.bogen.id).toBe('10x15');
  expect(HTMLAnchorElement.prototype.click).toHaveBeenCalled();

  await fireEvent.click(within(dialog).getByRole('button', { name: 'Schließen' }));
  expect(screen.queryByRole('dialog')).toBeNull();
});

test('Motiv einzeln als PNG exportieren', async () => {
  antworten['POST /api/export/motiv'] = () => new Response('png', { headers: { 'Content-Type': 'image/png' } });
  const motive = await mitMotiv();
  await fireEvent.click(within(motive).getByRole('button', { name: 'Motiv einzeln exportieren (PNG)' }));
  await vi.waitFor(() => expect(HTMLAnchorElement.prototype.click).toHaveBeenCalled());
  const a = anfragen.find((x) => x.url === '/api/export/motiv')!.daten;
  expect(a.motiv.foto_id).toBe('f1');
});

test('Motiv als PNG: Meldung, wenn die Freistellung noch läuft (409)', async () => {
  antworten['POST /api/export/motiv'] = () => Response.json({ detail: 'nicht fertig' }, { status: 409 });
  const motive = await mitMotiv();
  await fireEvent.click(within(motive).getByRole('button', { name: 'Motiv einzeln exportieren (PNG)' }));
  expect((await within(motive).findByRole('alert')).textContent).toContain('Die Freistellung ist noch nicht fertig');
});

async function verwaltungOeffnen() {
  render(App);
  await fireEvent.click(screen.getByRole('button', { name: 'Vorlagen und Bögen' }));
  const dialog = screen.getByRole('dialog', { name: 'Vorlagen und Bögen' });
  await within(dialog).findByRole('button', { name: /Kreis Ø70/ });
  return dialog;
}

test('Verwaltung: mitgelieferte Vorlage nur ansehen', async () => {
  const dialog = await verwaltungOeffnen();
  await fireEvent.click(within(dialog).getByRole('button', { name: /Kreis Ø70/ }));
  expect((within(dialog).getByLabelText('Name') as HTMLInputElement).disabled).toBe(true);
  expect(within(dialog).getByText(/Mitgelieferte Einträge lassen sich nicht ändern/)).toBeTruthy();
  expect(within(dialog).queryByRole('button', { name: 'Löschen' })).toBeNull();
  expect(within(dialog).queryByRole('button', { name: 'Speichern' })).toBeNull();
});

test('Verwaltung: eigene Vorlage anlegen mit Live-Vorschau', async () => {
  antworten['POST /api/vorlagen'] = () => {
    const neu = { ...anfragen.at(-1)!.daten, id: 'v1', eingebaut: false };
    vorlagen = [...vorlagen, neu];
    return Response.json(neu, { status: 201 });
  };
  const dialog = await verwaltungOeffnen();
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Neue Vorlage' }));
  await fireEvent.input(within(dialog).getByLabelText('Name'), { target: { value: 'Oval klein' } });
  await fireEvent.change(within(dialog).getByLabelText('Form'), { target: { value: 'oval' } });
  await fireEvent.input(within(dialog).getByLabelText('Breite'), { target: { value: '40' } });
  await fireEvent.input(within(dialog).getByLabelText('Höhe'), { target: { value: '50' } });
  await fireEvent.change(within(dialog).getByLabelText('Ausrichtungsregel'), { target: { value: 'bewerbung' } });
  expect(within(dialog).getByRole('img', { name: 'Vorschau: oval, 40 × 50 mm' })).toBeTruthy();
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
  await within(dialog).findByRole('button', { name: /Oval klein/ });
  expect(anfragen.find((x) => x.methode === 'POST' && x.url === '/api/vorlagen')!.daten).toEqual({
    name: 'Oval klein', form: 'oval', breite_mm: 40, hoehe_mm: 50, eckenradius_mm: 0, regel: 'bewerbung',
  });
});

test('Verwaltung: eigene Vorlage ändern und mit Rückfrage löschen', async () => {
  vorlagen = [kreis, { id: 'v1', name: 'Mein Pass', form: 'rechteck', breite_mm: 35, hoehe_mm: 45, eckenradius_mm: 2, regel: 'pass_de', eingebaut: false }];
  antworten['PUT /api/vorlagen/v1'] = () => Response.json(anfragen.at(-1)!.daten);
  antworten['DELETE /api/vorlagen/v1'] = () => { vorlagen = [kreis]; return new Response(null, { status: 204 }); };
  const dialog = await verwaltungOeffnen();
  await fireEvent.click(within(dialog).getByRole('button', { name: /Mein Pass/ }));
  await fireEvent.input(within(dialog).getByLabelText('Eckenradius'), { target: { value: '3' } });
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
  await vi.waitFor(() => expect(anfragen.find((x) => x.methode === 'PUT')!.daten.eckenradius_mm).toBe(3));

  await fireEvent.click(within(dialog).getByRole('button', { name: 'Löschen' }));
  expect(anfragen.some((x) => x.methode === 'DELETE')).toBe(false);
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Ja, löschen' }));
  await vi.waitFor(() => expect(within(dialog).queryByRole('button', { name: /Mein Pass/ })).toBeNull());
  expect(anfragen.some((x) => x.methode === 'DELETE' && x.url === '/api/vorlagen/v1')).toBe(true);
});

test('Verwaltung: eigenen Bogen anlegen', async () => {
  antworten['POST /api/boegen'] = () => Response.json({ ...anfragen.at(-1)!.daten, id: 'b1', eingebaut: false }, { status: 201 });
  const dialog = await verwaltungOeffnen();
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Bögen' }));
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Neuer Bogen' }));
  expect(within(dialog).queryByLabelText('Form')).toBeNull();
  await fireEvent.input(within(dialog).getByLabelText('Name'), { target: { value: '9×13' } });
  await fireEvent.input(within(dialog).getByLabelText('Breite'), { target: { value: '90' } });
  await fireEvent.input(within(dialog).getByLabelText('Höhe'), { target: { value: '130' } });
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Speichern' }));
  await vi.waitFor(() => expect(anfragen.find((x) => x.methode === 'POST' && x.url === '/api/boegen')!.daten)
    .toEqual({ name: '9×13', breite_mm: 90, hoehe_mm: 130 }));
});

test('Export: verständliche Meldung, wenn die Freistellung noch läuft (409)', async () => {
  antworten['POST /api/export'] = () => Response.json({ detail: 'Freistellung für Foto f1 ist noch nicht fertig' }, { status: 409 });
  await mitMotiv();
  await fireEvent.click(screen.getByRole('button', { name: 'Exportieren' }));
  const dialog = screen.getByRole('dialog', { name: 'Bogen exportieren' });
  await fireEvent.click(within(dialog).getByRole('button', { name: 'Bogen exportieren' }));
  const meldung = await within(dialog).findByRole('alert');
  expect(meldung.textContent).toContain('Die Freistellung ist noch nicht fertig');
  expect(HTMLAnchorElement.prototype.click).not.toHaveBeenCalled();
});
