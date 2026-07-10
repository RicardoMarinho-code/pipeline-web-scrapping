"""Export: supressão aplicada antes de o dado sair, e CPF barrado na porta."""

from __future__ import annotations

import csv
from datetime import datetime

import pytest

from detran_leads.core import export, suppression
from detran_leads.core.models import LedgerEntry


def entrada(credencial: str, visto_em: datetime, **campos) -> LedgerEntry:
    base = dict(
        uf="ac",
        credencial_id=credencial,
        nome=f"Pessoa {credencial}",
        municipio="Rio Branco",
        municipio_ibge=1200401,
        telefone_e164=f"+55689991100{credencial[-2:]}",
        email=f"pessoa{credencial}@example.com",
        fonte_url="https://exemplo.invalid/lista",
        primeira_vez_visto=visto_em,
        ultima_vez_visto=visto_em,
    )
    return LedgerEntry(**{**base, **campos})


def ler(caminho):
    with caminho.open(encoding="utf-8-sig") as arquivo:
        return list(csv.DictReader(arquivo))


def test_export_escreve_todos_os_ativos(dados_tmp, visto_em):
    ledger = {"ac:1001": entrada("1001", visto_em), "ac:1002": entrada("1002", visto_em)}
    resultado = export.para_csv("ac", ledger)
    assert resultado.escritas == 2
    assert len(ler(resultado.caminho)) == 2


def test_quem_sumiu_da_fonte_fica_de_fora(dados_tmp, visto_em):
    ledger = {
        "ac:1001": entrada("1001", visto_em),
        "ac:1002": entrada("1002", visto_em, status="sumiu_da_fonte"),
    }
    resultado = export.para_csv("ac", ledger)
    assert (resultado.escritas, resultado.inativas) == (1, 1)


def test_opt_out_por_email_remove_a_linha(dados_tmp, visto_em):
    ledger = {"ac:1001": entrada("1001", visto_em), "ac:1002": entrada("1002", visto_em)}
    suppression.suprimir("pessoa1001@example.com")
    resultado = export.para_csv("ac", ledger)
    assert (resultado.escritas, resultado.suprimidas) == (1, 1)
    assert ler(resultado.caminho)[0]["credencial_id"] == "1002"


def test_opt_out_por_telefone_tambem_remove(dados_tmp, visto_em):
    ledger = {"ac:1001": entrada("1001", visto_em)}
    suppression.suprimir("+5568999110001")
    assert export.para_csv("ac", ledger).escritas == 0


def test_lista_de_supressao_guarda_hash_e_nao_o_endereco(dados_tmp):
    suppression.suprimir("pessoa1001@example.com")
    conteudo = (dados_tmp / "suppression.json").read_text(encoding="utf-8")
    assert "pessoa1001@example.com" not in conteudo


def test_export_aborta_se_um_cpf_escapar_ate_aqui(dados_tmp, visto_em):
    ledger = {"ac:1001": entrada("1001", visto_em, nome="Pessoa 529.982.247-25")}
    with pytest.raises(ValueError, match="CPF detectado"):
        export.para_csv("ac", ledger)
