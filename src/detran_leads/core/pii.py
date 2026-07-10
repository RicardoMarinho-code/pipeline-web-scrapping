"""Guarda de CPF.

O pipeline nunca persiste CPF, mesmo que a fonte exponha. Minimização (art. 6º, III da LGPD).

A sutileza: um CPF sem pontuação tem 11 dígitos, e um celular brasileiro com DDD também
(68999994075). Tratar todo `\\d{11}` como CPF apagaria os telefones — que são justamente o
dado que queremos. Por isso um número nu só é CPF se passar no dígito verificador E não
for um telefone brasileiro válido.
"""

from __future__ import annotations

import re

import phonenumbers

CPF_FORMATADO = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
ONZE_DIGITOS = re.compile(r"\b\d{11}\b")
MARCADOR = "[CPF REMOVIDO]"


def _digito_verificador_ok(cpf: str) -> bool:
    if len(set(cpf)) == 1:
        return False
    for tamanho in (9, 10):
        soma = sum(int(cpf[i]) * (tamanho + 1 - i) for i in range(tamanho))
        resto = (soma * 10) % 11
        esperado = 0 if resto == 10 else resto
        if esperado != int(cpf[tamanho]):
            return False
    return True


def _e_telefone_br(digitos: str) -> bool:
    try:
        numero = phonenumbers.parse(f"+55{digitos}", None)
    except phonenumbers.NumberParseException:
        return False
    return phonenumbers.is_valid_number(numero)


def _e_cpf_nu(digitos: str) -> bool:
    return _digito_verificador_ok(digitos) and not _e_telefone_br(digitos)


def contem_cpf(texto: str) -> bool:
    if CPF_FORMATADO.search(texto):
        return True
    return any(_e_cpf_nu(m.group()) for m in ONZE_DIGITOS.finditer(texto))


def remover_cpf(texto: str) -> str:
    texto = CPF_FORMATADO.sub(MARCADOR, texto)
    return ONZE_DIGITOS.sub(lambda m: MARCADOR if _e_cpf_nu(m.group()) else m.group(), texto)


def assert_sem_cpf(linhas: list[dict[str, object]]) -> None:
    """Última barreira antes de qualquer arquivo sair do pipeline."""
    for i, linha in enumerate(linhas):
        for campo, valor in linha.items():
            if isinstance(valor, str) and contem_cpf(valor):
                raise ValueError(f"CPF detectado na linha {i}, campo {campo!r}. Export abortado.")
