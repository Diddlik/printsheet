"""CRUD für Vorlagen und Bögen. Eigene Einträge liegen in DATA_DIR/<name>.json, mitgelieferte nur im Code."""

from fastapi import APIRouter, Request

from app.domain import VORLAGEN, Vorlage

router = APIRouter(prefix="/api")


@router.get("/vorlagen")
def vorlagen_liste(request: Request) -> list[Vorlage]:
    return VORLAGEN
