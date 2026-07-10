"""Contrato de uma fonte estadual.

`fetch` é o único ponto que toca a rede. `parse` é função pura sobre os bytes do snapshot:
roda offline, é testável com fixture, e um bug nela se conserta sem reincomodar o servidor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from ..core.fetching import ClienteEducado
from ..core.models import Manifest, ParseResult, Snapshot


class Fonte(ABC):
    uf: str
    url: str
    descricao: str

    def fetch(self, cliente: ClienteEducado, anterior: Manifest | None = None) -> httpx.Response:
        return cliente.get(
            self.url,
            etag=anterior.etag if anterior else None,
            last_modified=anterior.last_modified if anterior else None,
        )

    @abstractmethod
    def parse(self, snapshot: Snapshot) -> ParseResult: ...
