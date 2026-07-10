from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from detran_leads.core.models import Manifest, Snapshot

FIXTURES = Path(__file__).parent / "fixtures"
_VISTO_EM = datetime(2026, 7, 9, 12, 0, tzinfo=UTC)


@pytest.fixture
def visto_em() -> datetime:
    return _VISTO_EM


@pytest.fixture
def dados_tmp(tmp_path, monkeypatch):
    """Isola data/ — inclusive o sal e a lista de supressão — em um diretório temporário."""
    monkeypatch.setenv("LEADS_DATA_DIR", str(tmp_path))
    return tmp_path


def montar_snapshot(uf: str, caminho: Path, url: str = "https://exemplo.invalid/lista") -> Snapshot:
    conteudo = caminho.read_bytes()
    manifesto = Manifest(
        uf=uf,
        url=url,
        fetched_at=_VISTO_EM,
        status_code=200,
        sha256="0" * 64,
        num_bytes=len(conteudo),
        user_agent="pytest",
        arquivo=caminho.name,
    )
    return Snapshot(manifest=manifesto, conteudo=conteudo)


@pytest.fixture
def snapshot_ac() -> Snapshot:
    return montar_snapshot("ac", FIXTURES / "ac" / "lista_anonimizada.html")
