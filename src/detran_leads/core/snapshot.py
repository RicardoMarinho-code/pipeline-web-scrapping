"""Snapshots crus + manifesto de proveniência.

O corpo da resposta é gravado antes de qualquer parsing. Assim, corrigir um bug de parser
não custa outra batida no servidor do DETRAN, e o resultado de ontem é reproduzível.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from . import paths
from .models import Manifest, Snapshot

CARIMBO = "%Y%m%dT%H%M%SZ"


def _carimbo(momento: datetime) -> str:
    return momento.astimezone(UTC).strftime(CARIMBO)


def salvar(uf: str, resposta: httpx.Response, user_agent: str) -> Snapshot:
    agora = datetime.now(UTC)
    destino = paths.garantir(paths.bruto(uf))
    conteudo = resposta.content
    corpo = destino / f"{_carimbo(agora)}.html"
    corpo.write_bytes(conteudo)

    manifesto = Manifest(
        uf=uf.lower(),
        url=str(resposta.url),
        fetched_at=agora,
        status_code=resposta.status_code,
        sha256=hashlib.sha256(conteudo).hexdigest(),
        num_bytes=len(conteudo),
        user_agent=user_agent,
        arquivo=corpo.name,
        content_type=resposta.headers.get("content-type"),
        etag=resposta.headers.get("etag"),
        last_modified=resposta.headers.get("last-modified"),
    )
    corpo.with_suffix(".manifest.json").write_text(
        manifesto.model_dump_json(indent=2), encoding="utf-8"
    )
    return Snapshot(manifest=manifesto, conteudo=conteudo)


def _manifestos(uf: str) -> list[Path]:
    diretorio = paths.bruto(uf)
    if not diretorio.is_dir():
        return []
    return sorted(diretorio.glob("*.manifest.json"))


def carregar(caminho_manifesto: Path) -> Snapshot:
    manifesto = Manifest.model_validate_json(caminho_manifesto.read_text(encoding="utf-8"))
    corpo = caminho_manifesto.parent / manifesto.arquivo
    return Snapshot(manifest=manifesto, conteudo=corpo.read_bytes())


def ultimo(uf: str) -> Snapshot | None:
    manifestos = _manifestos(uf)
    return carregar(manifestos[-1]) if manifestos else None


def resolver(uf: str, arquivo: str | None) -> Snapshot:
    """Snapshot explícito (por nome de arquivo) ou o mais recente da UF."""
    if arquivo:
        caminho = Path(arquivo)
        if not caminho.is_absolute():
            caminho = paths.bruto(uf) / caminho
        if caminho.suffix != ".json":
            caminho = caminho.with_suffix(".manifest.json")
        return carregar(caminho)
    snap = ultimo(uf)
    if snap is None:
        raise FileNotFoundError(f"nenhum snapshot para {uf}. Rode `leads fetch --uf {uf}` antes.")
    return snap


def escrever_json(caminho: Path, dados: object) -> None:
    paths.garantir(caminho.parent)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
