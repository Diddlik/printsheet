"""CRUD für Vorlagen und Bögen. Eigene Einträge liegen in DATA_DIR/<name>.json, mitgelieferte nur im Code."""

import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, TypeAdapter

from app.domain import BOEGEN, VORLAGEN, Bogen, Vorlage

router = APIRouter(prefix="/api")


def _liste(name: str, modell: type[BaseModel], mitgeliefert: list[BaseModel]) -> None:
    adapter = TypeAdapter(list[modell])

    def eigene(request: Request) -> list:
        datei = request.app.state.data_dir / f"{name}.json"
        return adapter.validate_json(datei.read_bytes()) if datei.exists() else []

    def speichern(request: Request, eintraege: list) -> None:
        datei = request.app.state.data_dir / f"{name}.json"
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_bytes(adapter.dump_json(eintraege, indent=2))

    def index(id_: str, eintraege: list) -> int:
        if any(e.id == id_ for e in mitgeliefert):
            raise HTTPException(409, "Mitgelieferte Einträge sind geschützt")
        for i, e in enumerate(eintraege):
            if e.id == id_:
                return i
        raise HTTPException(404, "Nicht gefunden")

    @router.get(f"/{name}", response_model=list[modell])
    def liste(request: Request):
        return mitgeliefert + eigene(request)

    @router.post(f"/{name}", status_code=201, response_model=modell)
    def anlegen(request: Request, eintrag: modell):
        neu = eintrag.model_copy(update={"id": uuid.uuid4().hex, "eingebaut": False})
        speichern(request, eigene(request) + [neu])
        return neu

    @router.put(f"/{name}/{{id_}}", response_model=modell)
    def aendern(request: Request, id_: str, eintrag: modell):
        eintraege = eigene(request)
        i = index(id_, eintraege)
        eintraege[i] = eintrag.model_copy(update={"id": id_, "eingebaut": False})
        speichern(request, eintraege)
        return eintraege[i]

    @router.delete(f"/{name}/{{id_}}", status_code=204)
    def loeschen(request: Request, id_: str) -> None:
        eintraege = eigene(request)
        del eintraege[index(id_, eintraege)]
        speichern(request, eintraege)


_liste("vorlagen", Vorlage, VORLAGEN)
_liste("boegen", Bogen, BOEGEN)
