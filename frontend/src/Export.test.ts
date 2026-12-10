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
