"""Ledger acumulado e diferença entre execuções.

Instrutor que sumiu da fonte não é apagado: vira `sumiu_da_fonte`. Pode ser credencial
cassada — e nesse caso o que importa é justamente não abordá-lo.
"""

from __future__ import annotations

import json
from datetime import datetime

from . import paths
from .identity import chave
from .models import Diff, Instrutor, LedgerEntry

CAMPOS_COMPARADOS = (
    "nome",
    "municipio",
    "municipio_ibge",
    "telefone_e164",
    "email",
    "cfc_vinculado",
)


def carregar_ledger(uf: str) -> dict[str, LedgerEntry]:
    caminho = paths.ledger(uf)
    if not caminho.is_file():
        return {}
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    entradas = [LedgerEntry.model_validate(d) for d in dados]
    return {chave(e): e for e in entradas}


def gravar_ledger(uf: str, ledger: dict[str, LedgerEntry]) -> None:
    caminho = paths.ledger(uf)
    paths.garantir(caminho.parent)
    ordenado = sorted(ledger.values(), key=lambda e: (e.municipio, e.nome))
    dados = [json.loads(e.model_dump_json()) for e in ordenado]
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def _mudou(anterior: LedgerEntry, atual: Instrutor) -> bool:
    return any(getattr(anterior, c) != getattr(atual, c) for c in CAMPOS_COMPARADOS)


def aplicar(
    ledger: dict[str, LedgerEntry], instrutores: list[Instrutor], visto_em: datetime
) -> Diff:
    resultado = Diff()
    vistos: set[str] = set()

    for instrutor in instrutores:
        k = chave(instrutor)
        vistos.add(k)
        anterior = ledger.get(k)

        if anterior is None:
            ledger[k] = LedgerEntry(
                **instrutor.model_dump(), primeira_vez_visto=visto_em, ultima_vez_visto=visto_em
            )
            resultado.novos.append(k)
            continue

        mudou = _mudou(anterior, instrutor) or anterior.status != "ativo"
        ledger[k] = LedgerEntry(
            **instrutor.model_dump(),
            primeira_vez_visto=anterior.primeira_vez_visto,
            ultima_vez_visto=visto_em,
            status="ativo",
        )
        (resultado.alterados if mudou else resultado.inalterados).append(k)

    for k, entrada in ledger.items():
        if k not in vistos and entrada.status == "ativo":
            entrada.status = "sumiu_da_fonte"
            resultado.removidos.append(k)

    return resultado
