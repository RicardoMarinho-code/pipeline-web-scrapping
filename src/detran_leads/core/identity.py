"""Identidade estável de um instrutor entre execuções."""

from __future__ import annotations

import hashlib
from collections import defaultdict

from .models import Instrutor
from .normalize import dobrar


class ColisaoDeCredencial(Exception):
    pass


def chave(instrutor: Instrutor) -> str:
    """Chave estável. O nº de ordem da página não serve — ele repete e pula."""
    if instrutor.credencial_id:
        return f"{instrutor.uf}:{instrutor.credencial_id}"
    partes = (instrutor.nome, instrutor.municipio, instrutor.telefone_e164 or instrutor.email or "")
    digest = hashlib.sha256("|".join(dobrar(p) for p in partes).encode("utf-8")).hexdigest()[:16]
    return f"{instrutor.uf}:h:{digest}"


def _comparavel(instrutor: Instrutor) -> tuple[str, ...]:
    return (dobrar(instrutor.nome), instrutor.email or "", instrutor.telefone_e164 or "")


def deduplicar(instrutores: list[Instrutor]) -> list[Instrutor]:
    """Repetição idêntica é colapsada. Credencial repetida com pessoa diferente é erro.

    O run falha em vez de escolher um dos dois em silêncio: significa que a fonte mudou
    de formato, ou que a credencial deixou de ser identificador único.
    """
    por_chave: dict[str, list[Instrutor]] = defaultdict(list)
    for instrutor in instrutores:
        por_chave[chave(instrutor)].append(instrutor)

    conflitos = {
        k: v for k, v in por_chave.items() if len({_comparavel(i) for i in v}) > 1
    }
    if conflitos:
        detalhe = "; ".join(f"{k} -> {[i.nome for i in v]}" for k, v in conflitos.items())
        raise ColisaoDeCredencial(f"mesma credencial, pessoas diferentes: {detalhe}")

    return [v[0] for v in por_chave.values()]
