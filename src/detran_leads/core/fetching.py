"""HTTP educado: robots.txt, um pedido a cada 2s por host, backoff, GET condicional."""

from __future__ import annotations

import os
import time
import urllib.robotparser
from urllib.parse import urlsplit

import httpx

# Um crawler educado diz quem é e como ser contatado. Vem do ambiente para que um endereço
# pessoal não fique gravado no repositório.
CONTATO = os.getenv("LEADS_CONTATO", "").strip()
UA_PADRAO = f"detran-leads/0.1 (+contato: {CONTATO})" if CONTATO else "detran-leads/0.1"
INTERVALO_MINIMO = 2.0
TENTATIVAS = 3
RETENTAR_EM = {429, 500, 502, 503, 504}


class BloqueadoPorRobots(Exception):
    pass


class NaoModificado(Exception):
    """O servidor respondeu 304: o conteúdo é o mesmo do snapshot anterior."""


class ClienteEducado:
    def __init__(self, user_agent: str = UA_PADRAO, intervalo: float = INTERVALO_MINIMO) -> None:
        self.user_agent = user_agent
        self.intervalo = intervalo
        self._ultimo_acesso: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._cliente = httpx.Client(
            headers={"User-Agent": user_agent}, timeout=30.0, follow_redirects=True
        )

    def __enter__(self) -> ClienteEducado:
        return self

    def __exit__(self, *_: object) -> None:
        self._cliente.close()

    def _permitido(self, url: str) -> bool:
        partes = urlsplit(url)
        host = f"{partes.scheme}://{partes.netloc}"
        if host not in self._robots:
            leitor = urllib.robotparser.RobotFileParser()
            leitor.set_url(f"{host}/robots.txt")
            try:
                resposta = self._cliente.get(f"{host}/robots.txt")
                leitor.parse(resposta.text.splitlines() if resposta.status_code == 200 else [])
            except httpx.HTTPError:
                # robots.txt inacessível não é autorização; mas também não é proibição.
                leitor.parse([])
            self._robots[host] = leitor
        return self._robots[host].can_fetch(self.user_agent, url)

    def _esperar(self, url: str) -> None:
        host = urlsplit(url).netloc
        agora = time.monotonic()
        anterior = self._ultimo_acesso.get(host)
        if anterior is not None:
            atraso = self.intervalo - (agora - anterior)
            if atraso > 0:
                time.sleep(atraso)
        self._ultimo_acesso[host] = time.monotonic()

    def get(self, url: str, etag: str | None = None, last_modified: str | None = None):
        if not self._permitido(url):
            raise BloqueadoPorRobots(f"robots.txt proíbe {url} para {self.user_agent!r}")

        cabecalhos = {}
        if etag:
            cabecalhos["If-None-Match"] = etag
        if last_modified:
            cabecalhos["If-Modified-Since"] = last_modified

        ultimo_erro: Exception | None = None
        for tentativa in range(TENTATIVAS):
            self._esperar(url)
            try:
                resposta = self._cliente.get(url, headers=cabecalhos)
            except httpx.HTTPError as erro:
                ultimo_erro = erro
                time.sleep(2**tentativa)
                continue

            if resposta.status_code == 304:
                raise NaoModificado(url)
            if resposta.status_code in RETENTAR_EM and tentativa < TENTATIVAS - 1:
                espera = resposta.headers.get("retry-after")
                time.sleep(float(espera) if espera and espera.isdigit() else 2**tentativa)
                continue

            resposta.raise_for_status()
            return resposta

        raise httpx.HTTPError(f"falhou após {TENTATIVAS} tentativas: {url}") from ultimo_erro
