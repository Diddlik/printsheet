// Typisierter Client für die API aus .scratch/foto-druckbogen/spec.md. Alle Maße in mm.

export type Form = 'rechteck' | 'kreis' | 'oval';
export type Regel = 'pass_de' | 'bewerbung' | 'mittig';

export interface Vorlage {
  id: string;
  name: string;
  form: Form;
  breite_mm: number;
  hoehe_mm: number;
  eckenradius_mm: number;
  regel: Regel;
  eingebaut: boolean;
}

export interface Bogen {
  id: string;
  name: string;
  breite_mm: number;
  hoehe_mm: number;
  eingebaut: boolean;
}

/** cx/cy in Pixeln des EXIF-gedrehten Originals, skala = Foto-Pixel pro mm, winkel in Grad im Uhrzeigersinn. */
export interface Ausschnitt {
  cx: number;
  cy: number;
  skala: number;
  winkel: number;
}

export interface Hintergrund {
  art: 'original' | 'farbe' | 'transparent' | 'unscharf';
  farbe?: string;
  /** Nur „unscharf“: Radius in mm auf dem Motiv, nicht Pixel. */
  staerke?: number;
  /** Weicher Rand der Freistellung („Kanten nachbessern“) in mm auf dem Motiv. */
  kante_mm?: number;
}

/** Bildkorrektur, je -1..1 (schaerfe 0..1), 0 = unverändert. Formeln in anpassung.ts. */
export interface Anpassung {
  helligkeit: number;
  kontrast: number;
  schatten: number;
  lichter: number;
  saettigung: number;
  waerme: number;
  schaerfe: number;
}

export interface Motiv {
  id: string;
  foto_id: string;
  vorlage: Vorlage;
  ausschnitt: Ausschnitt;
  hintergrund: Hintergrund;
  /** Fehlt bei Motiven aus älteren Sitzungen: dann unverändert. */
  anpassung?: Anpassung;
  anzahl: number;
}

export type Freistellung = 'wartet' | 'laeuft' | 'fertig' | 'fehler';

export interface Foto {
  id: string;
  breite_px: number;
  hoehe_px: number;
  vorschau_skala: number;
  gesicht: { x: number; y: number; w: number; h: number; augen: [number, number][] } | null;
  freistellung: Freistellung;
}

export interface Kopie {
  motiv_id: string;
  x_mm: number;
  y_mm: number;
}

export interface Layout {
  kopien: Kopie[];
  ueberlauf: { motiv_id: string; anzahl: number }[];
}

export interface LayoutAnfrage {
  bogen: Bogen;
  motive: { id: string; vorlage: Vorlage; anzahl: number }[];
  rand_mm: number;
  abstand_mm: number;
}

export interface ExportAnfrage {
  format: 'jpg' | 'pdf';
  bogen: Bogen;
  motive: Motiv[];
  kopien: Kopie[];
  schnittlinie: { an: boolean; farbe: string; staerke_mm: number };
  schnittmarken: { an: boolean };
}

export interface ExportErgebnis {
  datei: Blob;
  dpi: number;
  warnungen: string[];
}

export class ApiFehler extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function meldung(r: Response): Promise<string> {
  try {
    const j = await r.json();
    if (typeof j?.detail === 'string') return j.detail;
  } catch { /* kein JSON */ }
  return `Fehler ${r.status}`;
}

export function createApi(sitzung: () => string) {
  async function anfrage(pfad: string, init: RequestInit = {}): Promise<Response> {
    const headers = new Headers(init.headers);
    headers.set('X-Sitzung', sitzung());
    if (typeof init.body === 'string') headers.set('Content-Type', 'application/json');
    const r = await fetch(pfad, { ...init, headers });
    if (!r.ok) throw new ApiFehler(r.status, await meldung(r));
    return r;
  }
  const json = async <T>(pfad: string, init?: RequestInit): Promise<T> => (await anfrage(pfad, init)).json();
  const senden = <T>(methode: string, pfad: string, daten: unknown) =>
    json<T>(pfad, { method: methode, body: JSON.stringify(daten) });

  return {
    health: () => json<{ ok: boolean; gpu: 'GPU' | 'CPU' }>('/api/health'),

    vorlagen: () => json<Vorlage[]>('/api/vorlagen'),
    vorlageAnlegen: (v: Omit<Vorlage, 'id' | 'eingebaut'>) => senden<Vorlage>('POST', '/api/vorlagen', v),
    vorlageAendern: (v: Vorlage) => senden<Vorlage>('PUT', `/api/vorlagen/${v.id}`, v),
    vorlageLoeschen: async (id: string) => { await anfrage(`/api/vorlagen/${id}`, { method: 'DELETE' }); },

    boegen: () => json<Bogen[]>('/api/boegen'),
    bogenAnlegen: (b: Omit<Bogen, 'id' | 'eingebaut'>) => senden<Bogen>('POST', '/api/boegen', b),
    bogenAendern: (b: Bogen) => senden<Bogen>('PUT', `/api/boegen/${b.id}`, b),
    bogenLoeschen: async (id: string) => { await anfrage(`/api/boegen/${id}`, { method: 'DELETE' }); },

    /** Upload per XHR, damit der Fortschritt (0…1) sichtbar ist. */
    fotoHochladen: (foto: File, fortschritt?: (anteil: number) => void) =>
      new Promise<Foto>((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open('POST', '/api/fotos');
        xhr.setRequestHeader('X-Sitzung', sitzung());
        xhr.upload.onprogress = (e) => { if (e.lengthComputable) fortschritt?.(e.loaded / e.total); };
        xhr.onload = () => {
          let daten: any = null;
          try { daten = JSON.parse(xhr.responseText); } catch { /* leer */ }
          if (xhr.status >= 200 && xhr.status < 300) resolve(daten);
          else reject(new ApiFehler(xhr.status, typeof daten?.detail === 'string' ? daten.detail : `Fehler ${xhr.status}`));
        };
        xhr.onerror = () => reject(new ApiFehler(0, 'Server nicht erreichbar'));
        const form = new FormData();
        form.append('datei', foto); // Feldname `datei` ist Teil der API
        xhr.send(form);
      }),
    foto: (id: string) => json<Foto>(`/api/fotos/${id}`),
    /** Lädt Vorschau oder Freistellung mit Sitzungs-Header und liefert eine Objekt-URL. */
    bild: async (id: string, art: 'vorschau' | 'freistellung') =>
      URL.createObjectURL(await (await anfrage(`/api/fotos/${id}/${art}`)).blob()),

    ausrichtung: (foto_id: string, vorlage: Vorlage) =>
      senden<Ausschnitt>('POST', '/api/ausrichtung', { foto_id, vorlage }),
    layout: (a: LayoutAnfrage) => senden<Layout>('POST', '/api/layout', a),

    exportBogen: async (a: ExportAnfrage): Promise<ExportErgebnis> => {
      const r = await anfrage('/api/export', { method: 'POST', body: JSON.stringify(a) });
      return {
        datei: await r.blob(),
        dpi: Number(r.headers.get('X-Dpi')),
        warnungen: JSON.parse(r.headers.get('X-Warnungen') ?? '[]'),
      };
    },
    exportMotiv: async (motiv: Motiv) =>
      (await anfrage('/api/export/motiv', { method: 'POST', body: JSON.stringify({ motiv }) })).blob(),
  };
}

export type Api = ReturnType<typeof createApi>;
