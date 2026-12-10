import pytest
from fastapi.testclient import TestClient

from app.domain import BOEGEN, VORLAGEN, LayoutMotiv
from app.layout import anordnen
from app.main import create_app

BOGEN_10X15 = next(b for b in BOEGEN if b.id == "10x15")
KREIS_70 = next(v for v in VORLAGEN if v.id == "kreis_70")


def test_zwei_kreise_auf_10x15_zentriert_und_vertikal_gleich_verteilt():
    ergebnis = anordnen(BOGEN_10X15, [LayoutMotiv(id="m1", vorlage=KREIS_70, anzahl=2)], 3, 3).model_dump()

    assert ergebnis["ueberlauf"] == []
    kopien = ergebnis["kopien"]
    assert [k["motiv_id"] for k in kopien] == ["m1", "m1"]
    assert [k["x_mm"] for k in kopien] == [15, 15]
    # 150 - 2*70 = 10 mm frei, gleich auf oben, zwischen, unten verteilt
    assert [k["y_mm"] for k in kopien] == pytest.approx([10 / 3, 10 / 3 + 70 + 10 / 3])


PASS_DE = next(v for v in VORLAGEN if v.id == "pass_de")
BEWERBUNG_40X60 = next(v for v in VORLAGEN if v.id == "bewerbung_40x60")
A4 = next(b for b in BOEGEN if b.id == "a4")


def test_was_nicht_passt_kommt_in_den_ueberlauf():
    ergebnis = anordnen(BOGEN_10X15, [LayoutMotiv(id="m1", vorlage=KREIS_70, anzahl=3)], 3, 3).model_dump()

    assert len(ergebnis["kopien"]) == 2
    assert ergebnis["ueberlauf"] == [{"motiv_id": "m1", "anzahl": 1}]


def test_gemischte_vorlagen_in_regalen_nach_hoehe_teilweise_passend():
    motive = [
        LayoutMotiv(id="pass", vorlage=PASS_DE, anzahl=4),
        LayoutMotiv(id="kreis", vorlage=KREIS_70, anzahl=1),
    ]

    ergebnis = anordnen(BOGEN_10X15, motive, 3, 3).model_dump()

    # Zeile 1: Kreis (70 hoch), Zeile 2: zwei Pässe; 2 Pässe passen nicht mehr
    assert [(k["motiv_id"], k["x_mm"], k["y_mm"]) for k in ergebnis["kopien"]] == [
        ("kreis", 15, pytest.approx(3 + 26 / 3)),
        ("pass", 10, pytest.approx(3 + 26 / 3 + 70 + 3 + 26 / 3)),
        ("pass", 55, pytest.approx(3 + 26 / 3 + 70 + 3 + 26 / 3)),
    ]
    assert ergebnis["ueberlauf"] == [{"motiv_id": "pass", "anzahl": 2}]


def test_niedrigere_kopie_liegt_vertikal_mittig_in_der_zeile():
    motive = [
        LayoutMotiv(id="pass", vorlage=PASS_DE, anzahl=1),
        LayoutMotiv(id="bew", vorlage=BEWERBUNG_40X60, anzahl=1),
    ]

    ergebnis = anordnen(A4, motive, 3, 3).model_dump()

    assert ergebnis["kopien"] == [
        {"motiv_id": "bew", "x_mm": 45, "y_mm": 118.5},
        {"motiv_id": "pass", "x_mm": 130, "y_mm": 126},
    ]
    assert ergebnis["ueberlauf"] == []


def test_groesserer_rand_und_abstand_werden_eingehalten():
    ergebnis = anordnen(BOGEN_10X15, [LayoutMotiv(id="m1", vorlage=KREIS_70, anzahl=2)], 10, 5).model_dump()

    # 150 - 20 - 140 - 5 < 0: nur noch ein Kreis passt
    assert ergebnis["ueberlauf"] == [{"motiv_id": "m1", "anzahl": 1}]
    assert ergebnis["kopien"] == [{"motiv_id": "m1", "x_mm": 15, "y_mm": 40}]


def test_api_layout_mit_standard_rand_und_abstand(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = TestClient(create_app())

    antwort = client.post(
        "/api/layout",
        json={
            "bogen": BOGEN_10X15.model_dump(),
            "motive": [{"id": "m1", "vorlage": KREIS_70.model_dump(), "anzahl": 3}],
        },
    )

    assert antwort.status_code == 200
    daten = antwort.json()
    assert [(k["motiv_id"], k["x_mm"]) for k in daten["kopien"]] == [("m1", 15), ("m1", 15)]
    assert [k["y_mm"] for k in daten["kopien"]] == pytest.approx([10 / 3, 10 / 3 + 70 + 10 / 3])
    assert daten["ueberlauf"] == [{"motiv_id": "m1", "anzahl": 1}]


def test_api_layout_lehnt_negative_anzahl_ab(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = TestClient(create_app())

    antwort = client.post(
        "/api/layout",
        json={
            "bogen": BOGEN_10X15.model_dump(),
            "motive": [{"id": "m1", "vorlage": KREIS_70.model_dump(), "anzahl": -1}],
        },
    )

    assert antwort.status_code == 422


def test_zwei_kreise_75_passen_auf_10x15_nur_ohne_rand_und_abstand():
    kreis_75 = KREIS_70.model_copy(update={"id": "kreis_75", "breite_mm": 75, "hoehe_mm": 75})
    motive = [LayoutMotiv(id="m1", vorlage=kreis_75, anzahl=2)]

    assert anordnen(BOGEN_10X15, motive, 3, 3).model_dump()["ueberlauf"] == [{"motiv_id": "m1", "anzahl": 1}]
    ohne = anordnen(BOGEN_10X15, motive, 0, 0).model_dump()
    assert ohne["ueberlauf"] == []
    assert [(k["x_mm"], k["y_mm"]) for k in ohne["kopien"]] == [(12.5, 0), (12.5, 75)]
