"""A guarda de CPF precisa distinguir CPF de telefone celular: ambos têm 11 dígitos."""

from __future__ import annotations

import pytest

from detran_leads.core import pii

CPF_VALIDO = "529.982.247-25"
CPF_VALIDO_NU = "52998224725"
CELULAR_REAL = "68999994075"


def test_detecta_cpf_formatado():
    assert pii.contem_cpf(f"Fulano, CPF {CPF_VALIDO}, Rio Branco")


def test_detecta_cpf_sem_pontuacao():
    assert pii.contem_cpf(CPF_VALIDO_NU)


def test_celular_com_ddd_nao_e_confundido_com_cpf():
    assert not pii.contem_cpf(CELULAR_REAL)
    assert not pii.contem_cpf("Contato: (68) 99999-4075")


def test_sequencia_repetida_nao_e_cpf():
    assert not pii.contem_cpf("11111111111")


def test_remover_cpf_preserva_o_telefone():
    texto = f"Fulano CPF {CPF_VALIDO} tel {CELULAR_REAL}"
    limpo = pii.remover_cpf(texto)
    assert CPF_VALIDO not in limpo
    assert pii.MARCADOR in limpo
    assert CELULAR_REAL in limpo


def test_barreira_de_export_aborta_com_cpf():
    with pytest.raises(ValueError, match="CPF detectado"):
        pii.assert_sem_cpf([{"nome": "Ana"}, {"nome": f"Bruno {CPF_VALIDO}"}])


def test_barreira_de_export_deixa_passar_telefone():
    pii.assert_sem_cpf([{"nome": "Ana", "telefone_e164": "+5568999994075"}])
