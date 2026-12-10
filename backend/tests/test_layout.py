import pytest

from app.domain import BOEGEN, VORLAGEN
from app.layout import LayoutMotiv, anordnen

BOGEN_10X15 = next(b for b in BOEGEN if b.id == "10x15")
KREIS_70 = next(v for v in VORLAGEN if v.id == "kreis_70")


def test_zwei_kreise_auf_10x15_zentriert_und_vertikal_gleich_verteilt():
    ergebnis = anordnen(BOGEN_10X15, [LayoutMotiv(id="m1", vorlage=KREIS_70, anzahl=2)], 3, 3)

    assert ergebnis["ueberlauf"] == []
    kopien = ergebnis["kopien"]
    assert [k["motiv_id"] for k in kopien] == ["m1", "m1"]
    assert [k["x_mm"] for k in kopien] == [15, 15]
    # 150 - 2*70 = 10 mm frei, gleich auf oben, zwischen, unten verteilt
    assert [k["y_mm"] for k in kopien] == pytest.approx([10 / 3, 10 / 3 + 70 + 10 / 3])
