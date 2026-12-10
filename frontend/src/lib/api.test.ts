import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { createApi, ApiFehler, type Vorlage } from './api';

const pass: Vorlage = {
  id: 'pass', name: 'Pass DE', form: 'rechteck', breite_mm: 35, hoehe_mm: 45,
  eckenradius_mm: 0, regel: 'pass_de', eingebaut: true,
};

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  fetchMock = vi.fn(async () => Response.json([]));
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

function letzterAufruf() {
  const [url, init] = fetchMock.mock.calls.at(-1)!;
  return { url, init: init as RequestInit, headers: new Headers((init as RequestInit).headers) };
}

test('schickt bei jedem Request den Header X-Sitzung', async () => {
  const api = createApi(() => 'abc-123');
  await api.vorlagen();
  const { url, headers } = letzterAufruf();
  expect(url).toBe('/api/vorlagen');
  expect(headers.get('X-Sitzung')).toBe('abc-123');
});

test('POST /api/ausrichtung sendet foto_id und vorlage als JSON', async () => {
  fetchMock.mockResolvedValueOnce(Response.json({ cx: 1, cy: 2, skala: 3, winkel: 0 }));
  const api = createApi(() => 's');
  const a = await api.ausrichtung('f1', pass);
  const { url, init, headers } = letzterAufruf();
  expect(url).toBe('/api/ausrichtung');
  expect(init.method).toBe('POST');
  expect(headers.get('Content-Type')).toBe('application/json');
  expect(JSON.parse(init.body as string)).toEqual({ foto_id: 'f1', vorlage: pass });
  expect(a).toEqual({ cx: 1, cy: 2, skala: 3, winkel: 0 });
});

test('POST /api/layout sendet den Bogen, die Motive und die Abstände', async () => {
  fetchMock.mockResolvedValueOnce(Response.json({ kopien: [], ueberlauf: [] }));
  const api = createApi(() => 's');
  const bogen = { id: 'b', name: '10×15', breite_mm: 100, hoehe_mm: 150, eingebaut: true };
  await api.layout({ bogen, motive: [{ id: 'm1', vorlage: pass, anzahl: 2 }], rand_mm: 3, abstand_mm: 3 });
  const { url, init } = letzterAufruf();
  expect(url).toBe('/api/layout');
  expect(JSON.parse(init.body as string)).toEqual({
    bogen, motive: [{ id: 'm1', vorlage: pass, anzahl: 2 }], rand_mm: 3, abstand_mm: 3,
  });
});

test('Fehler des Servers werden mit Status und Meldung geworfen', async () => {
  fetchMock.mockResolvedValueOnce(Response.json({ detail: 'eingebaut' }, { status: 409 }));
  const api = createApi(() => 's');
  const fehler = await api.vorlageLoeschen('pass').catch((e) => e);
  expect(fehler).toBeInstanceOf(ApiFehler);
  expect(fehler.status).toBe(409);
  expect(fehler.message).toBe('eingebaut');
  expect(letzterAufruf().init.method).toBe('DELETE');
});

test('export liefert die Datei samt dpi und Warnungen aus den Headern', async () => {
  fetchMock.mockResolvedValueOnce(new Response('x', {
    headers: { 'X-Dpi': '600', 'X-Warnungen': '["Motiv unter 300 dpi"]' },
  }));
  const api = createApi(() => 's');
  const r = await api.exportBogen({
    format: 'pdf', bogen: { id: 'b', name: 'b', breite_mm: 1, hoehe_mm: 1, eingebaut: true },
    motive: [], kopien: [], schnittlinie: { an: true, farbe: '#cccccc', staerke_mm: 0.25 },
    schnittmarken: { an: false },
  });
  expect(letzterAufruf().url).toBe('/api/export');
  expect(r.dpi).toBe(600);
  expect(r.warnungen).toEqual(['Motiv unter 300 dpi']);
  expect(await r.datei.text()).toBe('x');
});

test('bild lädt Vorschau mit Sitzungs-Header und gibt eine Objekt-URL zurück', async () => {
  fetchMock.mockResolvedValueOnce(new Response('jpg'));
  URL.createObjectURL = vi.fn(() => 'blob:1');
  const api = createApi(() => 's');
  expect(await api.bild('f1', 'vorschau')).toBe('blob:1');
  const { url, headers } = letzterAufruf();
  expect(url).toBe('/api/fotos/f1/vorschau');
  expect(headers.get('X-Sitzung')).toBe('s');
});

test('fotoHochladen meldet den Fortschritt und liefert das Foto', async () => {
  const foto = { id: 'f1', breite_px: 4000, hoehe_px: 3000, vorschau_skala: 0.4, gesicht: null, freistellung: 'wartet' };
  class FakeXhr {
    static letztes: FakeXhr;
    upload = { onprogress: null as null | ((e: ProgressEvent) => void) };
    onload: null | (() => void) = null;
    onerror: null | (() => void) = null;
    status = 0; responseText = '';
    kopfzeilen: Record<string, string> = {};
    methode = ''; url = ''; body: unknown;
    constructor() { FakeXhr.letztes = this; }
    open(m: string, u: string) { this.methode = m; this.url = u; }
    setRequestHeader(k: string, v: string) { this.kopfzeilen[k] = v; }
    send(b: unknown) {
      this.body = b;
      this.upload.onprogress?.({ lengthComputable: true, loaded: 50, total: 100 } as ProgressEvent);
      this.status = 200; this.responseText = JSON.stringify(foto); this.onload?.();
    }
  }
  vi.stubGlobal('XMLHttpRequest', FakeXhr);
  const fortschritt: number[] = [];
  const api = createApi(() => 's');
  const original = new File(['x'], 'a.jpg', { type: 'image/jpeg' });
  expect(await api.fotoHochladen(original, (p) => fortschritt.push(p))).toEqual(foto);
  expect(FakeXhr.letztes.methode).toBe('POST');
  expect(FakeXhr.letztes.url).toBe('/api/fotos');
  expect(FakeXhr.letztes.kopfzeilen['X-Sitzung']).toBe('s');
  expect((FakeXhr.letztes.body as FormData).get('datei')).toBeInstanceOf(File);
  expect(fortschritt).toEqual([0.5]);
});
