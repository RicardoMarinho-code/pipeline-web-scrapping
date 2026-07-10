"""Ciclo de vida entre execuções: novo, alterado, sumido — e idempotência."""

from __future__ import annotations

import pytest

from detran_leads.core import diff
from detran_leads.core.identity import ColisaoDeCredencial, deduplicar
from detran_leads.core.models import Instrutor


def instrutor(credencial: str = "1001", **campos) -> Instrutor:
    base = dict(
        uf="ac",
        credencial_id=credencial,
        nome="Ana Paula Ribeiro",
        municipio="Rio Branco",
        municipio_ibge=1200401,
        telefone_e164="+5568999110001",
        email="ana.ribeiro@example.com",
        fonte_url="https://exemplo.invalid/lista",
    )
    return Instrutor(**{**base, **campos})


def test_primeira_execucao_e_tudo_novo(visto_em):
    ledger: dict = {}
    resultado = diff.aplicar(ledger, [instrutor()], visto_em)
    assert resultado.novos == ["ac:1001"]
    assert ledger["ac:1001"].status == "ativo"
    assert ledger["ac:1001"].primeira_vez_visto == visto_em


def test_rodar_de_novo_com_os_mesmos_dados_nao_muda_nada(visto_em):
    ledger: dict = {}
    diff.aplicar(ledger, [instrutor()], visto_em)
    resultado = diff.aplicar(ledger, [instrutor()], visto_em)
    assert resultado.vazio
    assert resultado.inalterados == ["ac:1001"]


def test_troca_de_email_conta_como_alteracao(visto_em):
    ledger: dict = {}
    diff.aplicar(ledger, [instrutor()], visto_em)
    resultado = diff.aplicar(ledger, [instrutor(email="outro@example.com")], visto_em)
    assert resultado.alterados == ["ac:1001"]
    assert ledger["ac:1001"].primeira_vez_visto == visto_em


def test_sumir_da_fonte_marca_status_mas_nao_apaga(visto_em):
    """Credencial cassada some da lista. O registro fica, para não ser abordado."""
    ledger: dict = {}
    diff.aplicar(ledger, [instrutor()], visto_em)
    resultado = diff.aplicar(ledger, [], visto_em)
    assert resultado.removidos == ["ac:1001"]
    assert ledger["ac:1001"].status == "sumiu_da_fonte"


def test_reaparecer_volta_a_ficar_ativo_e_conta_como_alteracao(visto_em):
    ledger: dict = {}
    diff.aplicar(ledger, [instrutor()], visto_em)
    diff.aplicar(ledger, [], visto_em)
    resultado = diff.aplicar(ledger, [instrutor()], visto_em)
    assert resultado.alterados == ["ac:1001"]
    assert ledger["ac:1001"].status == "ativo"


def test_repeticao_identica_e_colapsada():
    assert len(deduplicar([instrutor(), instrutor()])) == 1


def test_mesma_credencial_com_pessoa_diferente_falha_alto():
    with pytest.raises(ColisaoDeCredencial):
        deduplicar([instrutor(), instrutor(nome="Outra Pessoa", email="outra@example.com")])
