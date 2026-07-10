"""Modelos canônicos do pipeline."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Status = Literal["ativo", "sumiu_da_fonte"]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Manifest(BaseModel):
    """Proveniência de um snapshot: de onde veio, quando, e o hash do que veio.

    É a prova de que o dado saiu de fonte pública oficial em uma data determinada.
    Sem isso não há como sustentar o legítimo interesse perante a ANPD.
    """

    uf: str
    url: str
    fetched_at: datetime
    status_code: int
    sha256: str
    num_bytes: int
    user_agent: str
    arquivo: str
    content_type: str | None = None
    etag: str | None = None
    last_modified: str | None = None


class Snapshot(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    manifest: Manifest
    conteudo: bytes

    @property
    def texto(self) -> str:
        # Alguns portais declaram UTF-8 no cabeçalho e servem cp1252 no corpo.
        for enc in ("utf-8", "cp1252"):
            try:
                return self.conteudo.decode(enc)
            except UnicodeDecodeError:
                continue
        return self.conteudo.decode("utf-8", errors="replace")


class RawRecord(BaseModel):
    """Campos como saíram da fonte, antes de qualquer normalização."""

    uf: str
    fonte_url: str
    nome: str
    credencial_id: str
    source_seq: int | None = None
    telefone_raw: str | None = None
    email_raw: str | None = None
    municipio_raw: str | None = None
    cfc_vinculado: str | None = None


class Instrutor(BaseModel):
    """Registro canônico, validado. Nunca contém CPF.

    Telefone e e-mail são opcionais isoladamente, mas ao menos um precisa existir: um
    lead sem canal de contato não serve para nada. A fonte tem e-mails digitados errado
    (`...@gmailcom`), e descartar o registro inteiro por causa disso jogaria fora um
    telefone perfeitamente válido. O defeito vira `avisos`, não vira descarte.
    """

    uf: str
    credencial_id: str
    nome: str
    municipio: str
    municipio_ibge: int
    fonte_url: str
    telefone_e164: str | None = None
    email: str | None = None
    cfc_vinculado: str | None = None
    avisos: list[str] = Field(default_factory=list)

    @field_validator("email")
    @classmethod
    def _email_valido(cls, v: str | None) -> str | None:
        if v is not None and not EMAIL_RE.match(v):
            raise ValueError(f"e-mail inválido: {v!r}")
        return v

    @field_validator("telefone_e164")
    @classmethod
    def _telefone_e164(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith("+"):
            raise ValueError(f"telefone não está em E.164: {v!r}")
        return v

    @model_validator(mode="after")
    def _tem_algum_contato(self) -> Instrutor:
        if not self.telefone_e164 and not self.email:
            raise ValueError("instrutor sem telefone e sem e-mail")
        return self


class LedgerEntry(Instrutor):
    """Instrutor + ciclo de vida acumulado entre execuções."""

    primeira_vez_visto: datetime
    ultima_vez_visto: datetime
    status: Status = "ativo"


class Rejeicao(BaseModel):
    """Linha que não virou Instrutor, com o motivo. Nunca se descarta em silêncio."""

    uf: str
    motivo: str
    valor: str | None = None
    nome: str | None = None
    credencial_id: str | None = None


class ParseResult(BaseModel):
    instrutores: list[Instrutor]
    rejeicoes: list[Rejeicao]


class Diff(BaseModel):
    novos: list[str] = []
    alterados: list[str] = []
    removidos: list[str] = []
    inalterados: list[str] = []

    @property
    def vazio(self) -> bool:
        return not (self.novos or self.alterados or self.removidos)
