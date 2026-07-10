"""Lista de supressão (opt-out).

Guardada como hash salgado: quem pediu para sair não fica com o e-mail em claro num
arquivo de controle. Sair uma vez é sair para sempre — mesmo que a pessoa reapareça
na fonte em execuções futuras.
"""

from __future__ import annotations

import hashlib
import json
import secrets

from . import paths
from .models import Instrutor


def _sal() -> bytes:
    caminho = paths.sal()
    if not caminho.is_file():
        paths.garantir(caminho.parent)
        caminho.write_text(secrets.token_hex(32), encoding="utf-8")
    return caminho.read_text(encoding="utf-8").strip().encode("utf-8")


def digerir(valor: str) -> str:
    return hashlib.sha256(_sal() + valor.strip().lower().encode("utf-8")).hexdigest()


def _carregar() -> set[str]:
    caminho = paths.supressao()
    if not caminho.is_file():
        return set()
    return set(json.loads(caminho.read_text(encoding="utf-8")))


def suprimir(*valores: str) -> int:
    """Aceita e-mail ou telefone em E.164. Devolve quantos foram adicionados."""
    atual = _carregar()
    antes = len(atual)
    atual |= {digerir(v) for v in valores if v.strip()}
    caminho = paths.supressao()
    paths.garantir(caminho.parent)
    caminho.write_text(json.dumps(sorted(atual), indent=2), encoding="utf-8")
    return len(atual) - antes


def esta_suprimido(instrutor: Instrutor, suprimidos: set[str] | None = None) -> bool:
    alvo = _carregar() if suprimidos is None else suprimidos
    if not alvo:
        return False
    canais = [c for c in (instrutor.email, instrutor.telefone_e164) if c]
    return any(digerir(c) in alvo for c in canais)


def carregar() -> set[str]:
    return _carregar()
