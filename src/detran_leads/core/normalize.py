"""Normalização: da grafia da fonte para a forma canônica."""

from __future__ import annotations

import json
import re
import unicodedata
from functools import cache
from importlib.resources import files

import phonenumbers

from . import pii
from .models import EMAIL_RE, Instrutor, RawRecord

# Grafias que os DETRANs usam e o IBGE não reconhece, mesmo depois de dobrar acentos.
ALIASES: dict[str, dict[str, str]] = {
    # A página do Detran-AC escreve "Porto Valter"; o IBGE registra "Porto Walter".
    "ac": {"porto valter": "porto walter"},
}


class ErroDeNormalizacao(Exception):
    def __init__(self, motivo: str, valor: str | None = None) -> None:
        super().__init__(f"{motivo}: {valor!r}")
        self.motivo = motivo
        self.valor = valor


def dobrar(texto: str) -> str:
    """Minúsculas, sem acento, espaços colapsados. Só para comparar, nunca para exibir."""
    decomposto = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento).strip().lower()


@cache
def _municipios(uf: str) -> dict[str, tuple[str, int]]:
    caminho = files("detran_leads.core").joinpath("data", f"municipios_{uf.lower()}.json")
    if not caminho.is_file():
        raise ErroDeNormalizacao("uf_sem_tabela_ibge", uf)
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return {dobrar(m["nome"]): (m["nome"], m["id"]) for m in dados}


def resolver_municipio(uf: str, bruto: str) -> tuple[str, int]:
    """Devolve o nome oficial do IBGE e o código. Falha alto em grafia desconhecida.

    Guardar o nome oficial (e não o da fonte) impede que "Brasileia" virar "Brasiléia"
    no site apareça como alteração real no diff.
    """
    chave = dobrar(bruto)
    chave = ALIASES.get(uf.lower(), {}).get(chave, chave)
    tabela = _municipios(uf)
    if chave not in tabela:
        raise ErroDeNormalizacao("municipio_desconhecido", bruto)
    return tabela[chave]


def normalizar_nome(bruto: str) -> str:
    nome = pii.remover_cpf(re.sub(r"\s+", " ", bruto)).strip(" -–—.,;")
    if len(nome) < 3:
        raise ErroDeNormalizacao("nome_curto", bruto)
    return nome


def normalizar_email(bruto: str) -> str:
    email = bruto.strip().strip(".,;:").lower()
    if not EMAIL_RE.match(email):
        raise ErroDeNormalizacao("email_invalido", bruto)
    return email


def normalizar_telefone(bruto: str) -> str:
    try:
        numero = phonenumbers.parse(bruto, "BR")
    except phonenumbers.NumberParseException as erro:
        raise ErroDeNormalizacao("telefone_ilegivel", bruto) from erro
    if not phonenumbers.is_valid_number(numero):
        raise ErroDeNormalizacao("telefone_invalido", bruto)
    return phonenumbers.format_number(numero, phonenumbers.PhoneNumberFormat.E164)


def normalizar_credencial(bruto: str) -> str:
    credencial = bruto.strip().lstrip("0") or "0"
    if not credencial.isdigit():
        raise ErroDeNormalizacao("credencial_nao_numerica", bruto)
    return credencial


def _opcional(valor: str | None, funcao, rotulo: str, avisos: list[str]) -> str | None:
    """Normaliza um canal de contato; um defeito vira aviso, não descarte."""
    if not valor:
        avisos.append(f"{rotulo}_ausente")
        return None
    try:
        return funcao(valor)
    except ErroDeNormalizacao as erro:
        avisos.append(f"{erro.motivo}:{erro.valor}")
        return None


def para_instrutor(bruto: RawRecord) -> Instrutor:
    """Levanta ErroDeNormalizacao. Quem chama transforma em Rejeicao."""
    if not bruto.municipio_raw:
        raise ErroDeNormalizacao("municipio_ausente")
    municipio, ibge = resolver_municipio(bruto.uf, bruto.municipio_raw)

    avisos: list[str] = []
    telefone = _opcional(bruto.telefone_raw, normalizar_telefone, "telefone", avisos)
    email = _opcional(bruto.email_raw, normalizar_email, "email", avisos)
    if not telefone and not email:
        raise ErroDeNormalizacao("sem_canal_de_contato", "; ".join(avisos))

    return Instrutor(
        uf=bruto.uf.lower(),
        credencial_id=normalizar_credencial(bruto.credencial_id),
        nome=normalizar_nome(bruto.nome),
        municipio=municipio,
        municipio_ibge=ibge,
        telefone_e164=telefone,
        email=email,
        cfc_vinculado=(
            pii.remover_cpf(re.sub(r"\s+", " ", bruto.cfc_vinculado)).strip(" -–—.,;")
            if bruto.cfc_vinculado
            else None
        )
        or None,
        fonte_url=bruto.fonte_url,
        avisos=avisos,
    )
