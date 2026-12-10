"""CRUD für Vorlagen und Bögen. Eigene Einträge liegen in DATA_DIR/<name>.json, mitgelieferte nur im Code."""

import uuid

from fastapi import APIRouter, Request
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
