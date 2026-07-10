"""Regressão do parser do DETRAN-AC. Roda offline, contra a fixture sintética."""

from __future__ import annotations

import pytest

from detran_leads.sources.ac import DetranAC, ListaNaoEncontrada


@pytest.fixture
def resultado(snapshot_ac):
    return DetranAC().parse(snapshot_ac)


def por_credencial(resultado):
    return {i.credencial_id: i for i in resultado.instrutores}


def test_extrai_todos_menos_o_municipio_desconhecido(resultado):
    assert len(resultado.instrutores) == 7
    assert len(resultado.rejeicoes) == 1


def test_separador_de_credencial_varia(resultado):
    # "Cod:1001", "Cod;1002", "Cod1003" e "Cod: 1004" precisam todos ser lidos.
    achados = por_credencial(resultado)
    assert {"1001", "1002", "1003", "1004"} <= set(achados)
    assert achados["1002"].nome == "Bruno Carvalho Lima"
    assert achados["1003"].nome == "Carla Souza Mendes"


def test_rotulo_de_municipio_com_crase_e_sem_dois_pontos(resultado):
    achados = por_credencial(resultado)
    assert achados["1003"].municipio == "Sena Madureira"  # "Municìpio:"
    assert achados["1004"].municipio == "Rodrigues Alves"  # "Município X", sem ":"


def test_nome_dentro_de_strong(resultado):
    assert por_credencial(resultado)["1004"].nome == "Diego Alves Nunes"


def test_email_invalido_vira_aviso_e_preserva_o_telefone(resultado):
    elisa = por_credencial(resultado)["1005"]
    assert elisa.email is None
    assert elisa.telefone_e164 == "+5568999110005"
    assert elisa.avisos == ["email_invalido:elisa.pinto@gmailcom"]


def test_alias_de_municipio_resolve_para_o_nome_do_ibge(resultado):
    elisa = por_credencial(resultado)["1005"]
    assert (elisa.municipio, elisa.municipio_ibge) == ("Porto Walter", 1200393)


def test_cfc_vinculado(resultado):
    assert por_credencial(resultado)["1005"].cfc_vinculado == "Auto Escola Exemplo"
    assert por_credencial(resultado)["1001"].cfc_vinculado is None


def test_numero_de_ordem_repetido_nao_colapsa_registros(resultado):
    # Os dois "5" da página são pessoas diferentes. A credencial é que identifica.
    achados = por_credencial(resultado)
    assert achados["1005"].nome == "Elisa Moreira Pinto"
    assert achados["1006"].nome == "Fabio Teixeira Rocha"


def test_municipio_desconhecido_e_rejeitado_com_motivo(resultado):
    (rejeicao,) = resultado.rejeicoes
    assert rejeicao.motivo == "municipio_desconhecido"
    assert rejeicao.valor == "Vila Fictícia"
    assert rejeicao.credencial_id == "1007"


def test_rodape_do_site_nao_vira_lead(resultado):
    """O último registro precisa ficar com o contato dele, não com o do órgão."""
    helena = por_credencial(resultado)["1008"]
    assert helena.email == "helena.cordeiro@example.com"
    assert helena.telefone_e164 == "+5568999110008"

    emails = {i.email for i in resultado.instrutores}
    assert "diretoria@example.gov.br" not in emails
    assert all(i.telefone_e164 != "+556832154160" for i in resultado.instrutores)


def test_telefones_saem_em_e164(resultado):
    assert all(i.telefone_e164.startswith("+55") for i in resultado.instrutores)


def test_layout_mudou_falha_alto(snapshot_ac):
    quebrado = snapshot_ac.model_copy(update={"conteudo": b"<html><body><p>oi</p></body></html>"})
    with pytest.raises(ListaNaoEncontrada):
        DetranAC().parse(quebrado)
