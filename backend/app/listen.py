"""CRUD für Vorlagen und Bögen. Eigene Einträge liegen in DATA_DIR/<name>.json, mitgelieferte nur im Code."""

import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import TypeAdapter

from app.domain import VORLAGEN, Vorlage

router = APIRouter(prefix="/api")
_vorlagen = TypeAdapter(list[Vorlage])


def _datei(request: Request):
    return request.app.state.data_dir / "vorlagen.json"


def _eigene(request: Request) -> list[Vorlage]:
    datei = _datei(request)
    return _vorlagen.validate_json(datei.read_bytes()) if datei.exists() else []


def _speichern(request: Request, eintraege: list[Vorlage]) -> None:
    datei = _datei(request)
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_bytes(_vorlagen.dump_json(eintraege, indent=2))


@router.get("/vorlagen")
def vorlagen_liste(request: Request) -> list[Vorlage]:
    return VORLAGEN + _eigene(request)


@router.post("/vorlagen", status_code=201)
def vorlage_anlegen(request: Request, vorlage: Vorlage) -> Vorlage:
    neu = vorlage.model_copy(update={"id": uuid.uuid4().hex, "eingebaut": False})
    _speichern(request, _eigene(request) + [neu])
    return neu


def _index(request: Request, id_: str, eintraege: list[Vorlage]) -> int:
    if any(e.id == id_ for e in VORLAGEN):
        raise HTTPException(409, "Mitgelieferte Einträge sind geschützt")
    for i, e in enumerate(eintraege):
        if e.id == id_:
            return i
    raise HTTPException(404, "Nicht gefunden")


@router.put("/vorlagen/{id_}")
def vorlage_aendern(request: Request, id_: str, vorlage: Vorlage) -> Vorlage:
    eintraege = _eigene(request)
    i = _index(request, id_, eintraege)
    eintraege[i] = vorlage.model_copy(update={"id": id_, "eingebaut": False})
    _speichern(request, eintraege)
    return eintraege[i]


@router.delete("/vorlagen/{id_}", status_code=204)
def vorlage_loeschen(request: Request, id_: str) -> None:
    eintraege = _eigene(request)
    del eintraege[_index(request, id_, eintraege)]
    _speichern(request, eintraege)
