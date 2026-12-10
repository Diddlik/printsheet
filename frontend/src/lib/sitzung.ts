import { writable, type Readable } from 'svelte/store';
import type { Api, Ausschnitt, Bogen, Foto, Kopie, Layout, Motiv, Vorlage } from './api';

/** Der Teil der Sitzung, der mit Rückgängig/Wiederholen zurückgesetzt wird. */
export interface Zustand {
  motive: Motiv[];
  bogen: Bogen | null;
  quer: boolean;
  rand_mm: number;
  abstand_mm: number;
  kopien: Kopie[];
  ueberlauf: Layout['ueberlauf'];
}

export interface Upload {
  id: string;
  name: string;
  fortschritt: number;
  fehler?: string;
}

export interface Ansicht extends Zustand {
  fotos: Foto[];
  uploads: Upload[];
  vorlagen: Vorlage[];
  boegen: Bogen[];
  kannZurueck: boolean;
  kannVor: boolean;
}

const SCHLUESSEL = { id: 'printsheet.sitzung.id', stand: 'printsheet.sitzung', vorlage: 'printsheet.letzteVorlage' };
/** Empfohlener Mindestwert für Rand und Abstand; darunter zeigt die App eine Warnung, erlaubt es aber. */
export const EMPFOHLEN_MM = 3;
const FUELLEN = 99;
const ABFRAGE_MS = 2000;

const leer = (bogen: Bogen | null): Zustand => ({
  motive: [], bogen, quer: false, rand_mm: EMPFOHLEN_MM, abstand_mm: EMPFOHLEN_MM, kopien: [], ueberlauf: [],
});

/** Der Bogen in der aktuellen Ausrichtung (quer = Breite und Höhe vertauscht). */
export function ausgerichtet(bogen: Bogen, quer: boolean): Bogen {
  return quer ? { ...bogen, breite_mm: bogen.hoehe_mm, hoehe_mm: bogen.breite_mm } : bogen;
}

/** Startausschnitt, falls /api/ausrichtung nicht antwortet: zentriert und so groß wie möglich. */
function mittig(foto: Foto, v: Vorlage): Ausschnitt {
  return {
    cx: foto.breite_px / 2, cy: foto.hoehe_px / 2, winkel: 0,
    skala: Math.min(foto.breite_px / v.breite_mm, foto.hoehe_px / v.hoehe_mm),
  };
}

/** UUID v4. crypto.randomUUID fehlt ohne HTTPS (Aufruf über http://<server-ip>:8080 im LAN). */
export function uuid(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

const kopieZustand = (z: Zustand): Zustand => structuredClone(z);

export function createSitzung(api: Api, speicher: Storage) {
  const gespeichert = (() => {
    try { return JSON.parse(speicher.getItem(SCHLUESSEL.stand) ?? 'null'); } catch { return null; }
  })() as { zustand: Zustand; fotos: Foto[] } | null;

  let id = speicher.getItem(SCHLUESSEL.id) ?? uuid();
  speicher.setItem(SCHLUESSEL.id, id);

  let zustand: Zustand = gespeichert?.zustand ?? leer(null);
  let fotos: Foto[] = gespeichert?.fotos ?? [];
  let uploads: Upload[] = [];
  let vorlagen: Vorlage[] = [];
  let boegen: Bogen[] = [];
  let vergangenheit: Zustand[] = [];
  let zukunft: Zustand[] = [];
  let version = 0; // verwirft veraltete Antworten von /api/layout
  const abfragen = new Set<string>();
  const bilder = new Map<string, Promise<string>>();

  const ansicht = writable<Ansicht>();
  function zeigen() {
    speicher.setItem(SCHLUESSEL.stand, JSON.stringify({ zustand, fotos }));
    ansicht.set({
      ...zustand, fotos, uploads, vorlagen, boegen,
      kannZurueck: vergangenheit.length > 0, kannVor: zukunft.length > 0,
    });
  }
  zeigen();

  /** Ein Schritt, der sich rückgängig machen lässt. */
  function schritt(aendern: (z: Zustand) => Zustand) {
    vergangenheit.push(kopieZustand(zustand));
    zukunft = [];
    zustand = aendern(zustand);
    version++;
    zeigen();
  }

  const layoutAnfrage = (z: Zustand, motive = z.motive) => ({
    bogen: ausgerichtet(z.bogen!, z.quer),
    motive: motive.map(({ id, vorlage, anzahl }) => ({ id, vorlage, anzahl })),
    rand_mm: z.rand_mm,
    abstand_mm: z.abstand_mm,
  });

  /** Automatisches Layout über /api/layout. Ergebnis gehört zum selben Schritt. */
  async function anordnen() {
    if (!zustand.bogen) return;
    const v = version;
    if (!zustand.motive.length) {
      zustand = { ...zustand, kopien: [], ueberlauf: [] };
      return zeigen();
    }
    const l = await api.layout(layoutAnfrage(zustand));
    if (v !== version) return;
    zustand = { ...zustand, kopien: l.kopien, ueberlauf: l.ueberlauf };
    zeigen();
  }

  /** Setzt die Anzahl eines Motivs auf so viele Kopien, wie auf den Bogen passen. */
  async function fuellen(motivId: string) {
    const v = version;
    const motive = zustand.motive.map((m) => (m.id === motivId ? { ...m, anzahl: FUELLEN } : m));
    const l = await api.layout(layoutAnfrage(zustand, motive));
    if (v !== version) return;
    const rest = l.ueberlauf.find((u) => u.motiv_id === motivId)?.anzahl ?? 0;
    const anzahl = Math.max(1, FUELLEN - rest);
    zustand = { ...zustand, motive: zustand.motive.map((m) => (m.id === motivId ? { ...m, anzahl } : m)) };
    await anordnen();
  }

  function letzteVorlage(): Vorlage | undefined {
    const gemerkt = speicher.getItem(SCHLUESSEL.vorlage);
    return vorlagen.find((v) => v.id === gemerkt)
      ?? vorlagen.find((v) => v.form === 'kreis' && v.breite_mm === 70)
      ?? vorlagen[0];
  }

  async function ausschnittFuer(foto: Foto, v: Vorlage): Promise<Ausschnitt> {
    try { return await api.ausrichtung(foto.id, v); } catch { return mittig(foto, v); }
  }

  function freistellungAbfragen(fotoId: string) {
    if (abfragen.has(fotoId)) return;
    abfragen.add(fotoId);
    const weiter = async () => {
      if (!fotos.some((f) => f.id === fotoId)) return abfragen.delete(fotoId);
      try {
        const neu = await api.foto(fotoId);
        fotos = fotos.map((f) => (f.id === fotoId ? neu : f));
        zeigen();
        if (neu.freistellung === 'wartet' || neu.freistellung === 'laeuft') setTimeout(weiter, ABFRAGE_MS);
        else abfragen.delete(fotoId);
      } catch {
        abfragen.delete(fotoId);
      }
    };
    setTimeout(weiter, ABFRAGE_MS);
  }
  const abfrageNoetig = (f: Foto) => f.freistellung === 'wartet' || f.freistellung === 'laeuft';

  async function einHochladen(original: File) {
    const upload: Upload = { id: uuid(), name: original.name, fortschritt: 0 };
    const setzen = (u: Partial<Upload>) => {
      uploads = uploads.map((x) => (x.id === upload.id ? { ...x, ...u } : x));
      zeigen();
    };
    uploads = [...uploads, upload];
    zeigen();
    let foto: Foto;
    try {
      foto = await api.fotoHochladen(original, (fortschritt) => setzen({ fortschritt }));
    } catch (e) {
      return setzen({ fehler: e instanceof Error ? e.message : 'Upload fehlgeschlagen' });
    }
    uploads = uploads.filter((x) => x.id !== upload.id);
    fotos = [...fotos, foto];
    if (abfrageNoetig(foto)) freistellungAbfragen(foto.id);
    zeigen();
    await motivAnlegen(foto);
  }

  async function motivAnlegen(foto: Foto) {
    const vorlage = letzteVorlage();
    if (!vorlage) return;
    const motiv: Motiv = {
      id: uuid(), foto_id: foto.id, vorlage,
      ausschnitt: await ausschnittFuer(foto, vorlage),
      hintergrund: { art: 'original' }, anzahl: 1,
    };
    schritt((z) => ({ ...z, motive: [...z.motive, motiv] }));
    if (zustand.motive.length === 1) await fuellen(motiv.id);
    else await anordnen();
  }

  function motiveAendern(f: (m: Motiv[]) => Motiv[]) {
    schritt((z) => ({ ...z, motive: f(z.motive) }));
    return anordnen();
  }

  const startBogen = () => boegen.find((b) => b.breite_mm === 100 && b.hoehe_mm === 150) ?? boegen[0] ?? null;

  function bogenWaehlen(bogen: Bogen) {
    schritt((z) => ({ ...z, bogen }));
    return anordnen();
  }

  const editorMotiv = writable<string | null>(null);
  const exportDialog = writable(false);

  return {
    subscribe: ansicht.subscribe as Readable<Ansicht>['subscribe'],
    sitzungId: () => id,

    /**
     * Lädt Vorlagen und Bögen. Der gewählte Bogen kommt mit seinen aktuellen Maßen aus der Liste; fehlt er
     * (erster Start oder gelöscht), gilt 10×15. Die Ausrichtung bleibt.
     */
    async laden() {
      [vorlagen, boegen] = await Promise.all([api.vorlagen(), api.boegen()]);
      const alt = zustand.bogen;
      const bogen = boegen.find((b) => b.id === alt?.id) ?? startBogen();
      zustand = { ...zustand, bogen };
      fotos.filter(abfrageNoetig).forEach((f) => freistellungAbfragen(f.id));
      zeigen();
      if (alt && bogen && (alt.breite_mm !== bogen.breite_mm || alt.hoehe_mm !== bogen.hoehe_mm)) await anordnen();
    },

    async hochladen(originale: Iterable<File>) {
      await Promise.all([...originale].map(einHochladen));
    },
    uploadVerwerfen(uploadId: string) {
      uploads = uploads.filter((u) => u.id !== uploadId);
      zeigen();
    },
    /** Objekt-URL der Vorschau bzw. Freistellung (mit Sitzungs-Header geladen, zwischengespeichert). */
    bild(fotoId: string, art: 'vorschau' | 'freistellung') {
      const k = `${fotoId}/${art}`;
      if (!bilder.has(k)) bilder.set(k, api.bild(fotoId, art));
      return bilder.get(k)!;
    },

    /** Weiteres Motiv aus einem schon hochgeladenen Foto (zuletzt genutzte Vorlage). */
    async motivAusFoto(fotoId: string) {
      const foto = fotos.find((f) => f.id === fotoId);
      if (foto) await motivAnlegen(foto);
    },
    motivAnzahl: (motivId: string, anzahl: number) =>
      motiveAendern((ms) => ms.map((m) => (m.id === motivId ? { ...m, anzahl: Math.max(1, Math.round(anzahl)) } : m))),
    async motivVorlage(motivId: string, vorlage: Vorlage) {
      const m = zustand.motive.find((x) => x.id === motivId);
      const foto = fotos.find((f) => f.id === m?.foto_id);
      if (!m || !foto) return;
      speicher.setItem(SCHLUESSEL.vorlage, vorlage.id);
      const ausschnitt = await ausschnittFuer(foto, vorlage);
      await motiveAendern((ms) => ms.map((x) => (x.id === motivId ? { ...x, vorlage, ausschnitt } : x)));
    },
    /** Für den Editor (Ticket 09): Ausschnitt und Hintergrund übernehmen. */
    motivAendern(motivId: string, aenderung: Partial<Pick<Motiv, 'ausschnitt' | 'hintergrund' | 'anpassung'>>) {
      schritt((z) => ({ ...z, motive: z.motive.map((m) => (m.id === motivId ? { ...m, ...aenderung } : m)) }));
    },
    /** „Bogen füllen“: dieselbe Logik wie beim ersten Motiv, als eigener Schritt. */
    bogenFuellen(motivId: string) {
      schritt((z) => z);
      return fuellen(motivId);
    },
    /** „Motiv einzeln exportieren“: eine Kopie als PNG. */
    motivPng: (motivId: string) => api.exportMotiv(zustand.motive.find((m) => m.id === motivId)!),
    duplizieren: (motivId: string) =>
      motiveAendern((ms) => ms.flatMap((m) => (m.id === motivId ? [m, { ...structuredClone(m), id: uuid() }] : [m]))),
    loeschen: (motivId: string) => motiveAendern((ms) => ms.filter((m) => m.id !== motivId)),

    bogenWaehlen,
    drehen() {
      schritt((z) => ({ ...z, quer: !z.quer }));
      return anordnen();
    },
    abstaende(rand_mm: number, abstand_mm: number) {
      schritt((z) => ({ ...z, rand_mm: Math.max(0, rand_mm), abstand_mm: Math.max(0, abstand_mm) }));
      return anordnen();
    },
    /** Neu automatisch anordnen (verwirft Handverschiebungen). */
    anordnen() {
      schritt((z) => z);
      return anordnen();
    },
    kopieVerschieben(index: number, x_mm: number, y_mm: number) {
      schritt((z) => ({ ...z, kopien: z.kopien.map((k, i) => (i === index ? { ...k, x_mm, y_mm } : k)) }));
    },

    /** Überlauf lösen: Anzahl der betroffenen Motive um die überzähligen Kopien verringern. */
    ueberlaufVerringern() {
      const rest = new Map(zustand.ueberlauf.map((u) => [u.motiv_id, u.anzahl]));
      return motiveAendern((ms) => ms.map((m) => ({ ...m, anzahl: Math.max(1, m.anzahl - (rest.get(m.id) ?? 0)) })));
    },
    /** Überlauf lösen: nächstgrößerer Bogen (nach Fläche). */
    groessererBogen() {
      const flaeche = (b: Bogen) => b.breite_mm * b.hoehe_mm;
      const jetzt = zustand.bogen ? flaeche(zustand.bogen) : 0;
      const naechster = [...boegen].sort((a, b) => flaeche(a) - flaeche(b)).find((b) => flaeche(b) > jetzt);
      return naechster ? bogenWaehlen(naechster) : Promise.resolve();
    },

    zurueck() {
      const z = vergangenheit.pop();
      if (!z) return;
      zukunft.push(kopieZustand(zustand));
      zustand = z;
      version++;
      zeigen();
    },
    vor() {
      const z = zukunft.pop();
      if (!z) return;
      vergangenheit.push(kopieZustand(zustand));
      zustand = z;
      version++;
      zeigen();
    },
    /** „Neu“: neue Sitzung, alles leer, Bogen wieder 10×15 hochkant. Die zuletzt genutzte Vorlage bleibt. */
    neu() {
      id = uuid();
      speicher.setItem(SCHLUESSEL.id, id);
      zustand = leer(startBogen());
      fotos = [];
      uploads = [];
      vergangenheit = [];
      zukunft = [];
      version++;
      bilder.clear();
      editorMotiv.set(null);
      exportDialog.set(false);
      zeigen();
    },

    /** Einstiegspunkt für den Editor (Ticket 09). */
    editorMotiv,
    motivBearbeiten: (motivId: string) => editorMotiv.set(motivId),
    /** Einstiegspunkt für den Export-Dialog (Ticket 10). */
    exportDialog,
    exportOeffnen: () => exportDialog.set(true),
    /** Bogen (ausgerichtet), Motive und Kopien für POST /api/export. */
    exportDaten() {
      return { bogen: ausgerichtet(zustand.bogen!, zustand.quer), motive: zustand.motive, kopien: zustand.kopien };
    },
  };
}

export type Sitzung = ReturnType<typeof createSitzung>;
