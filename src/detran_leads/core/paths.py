"""Onde os dados vivem. Tudo sob data/, que está no .gitignore."""

from __future__ import annotations

import os
from pathlib import Path


def raiz() -> Path:
    return Path(os.getenv("LEADS_DATA_DIR", "data")).resolve()


def bruto(uf: str) -> Path:
    return raiz() / "raw" / uf.lower()


def parseado(uf: str) -> Path:
    return raiz() / "parsed" / uf.lower()


def rejeitado(uf: str) -> Path:
    return raiz() / "rejected" / uf.lower()


def ledger(uf: str) -> Path:
    return raiz() / "state" / f"{uf.lower()}.json"


def exportacao() -> Path:
    return raiz() / "exports"


def supressao() -> Path:
    return raiz() / "suppression.json"


def sal() -> Path:
    return raiz() / ".salt"


def garantir(caminho: Path) -> Path:
    caminho.mkdir(parents=True, exist_ok=True)
    return caminho
