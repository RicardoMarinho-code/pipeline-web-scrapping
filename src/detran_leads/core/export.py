"""Exportação para CSV. Última barreira antes de o dado sair do pipeline."""

from __future__ import annotations

import csv
from datetime import UTC, datetime
from pathlib import Path

from . import paths, pii, suppression
from .models import LedgerEntry

COLUNAS = (
    "uf",
    "credencial_id",
    "nome",
    "municipio",
    "municipio_ibge",
    "telefone_e164",
    "email",
    "cfc_vinculado",
    "status",
    "avisos",
    "primeira_vez_visto",
    "ultima_vez_visto",
    "fonte_url",
)


class ResultadoExport:
    def __init__(self, caminho: Path, escritas: int, suprimidas: int, inativas: int) -> None:
        self.caminho = caminho
        self.escritas = escritas
        self.suprimidas = suprimidas
        self.inativas = inativas


def para_csv(
    uf: str, ledger: dict[str, LedgerEntry], incluir_inativos: bool = False
) -> ResultadoExport:
    suprimidos = suppression.carregar()
    linhas: list[dict[str, object]] = []
    n_suprimidas = n_inativas = 0

    for entrada in sorted(ledger.values(), key=lambda e: (e.municipio, e.nome)):
        if entrada.status != "ativo" and not incluir_inativos:
            n_inativas += 1
            continue
        if suppression.esta_suprimido(entrada, suprimidos):
            n_suprimidas += 1
            continue
        linha = {c: getattr(entrada, c) for c in COLUNAS}
        linha["avisos"] = "; ".join(entrada.avisos)
        linha["primeira_vez_visto"] = entrada.primeira_vez_visto.isoformat()
        linha["ultima_vez_visto"] = entrada.ultima_vez_visto.isoformat()
        linhas.append(linha)

    pii.assert_sem_cpf(linhas)

    destino = paths.garantir(paths.exportacao())
    carimbo = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    caminho = destino / f"leads_{uf.lower()}_{carimbo}.csv"
    with caminho.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=list(COLUNAS))
        escritor.writeheader()
        escritor.writerows(linhas)

    return ResultadoExport(caminho, len(linhas), n_suprimidas, n_inativas)
