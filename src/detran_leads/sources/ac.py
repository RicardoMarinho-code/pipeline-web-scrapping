"""DETRAN-AC — Instrutores de Trânsito Autônomos credenciados.

A página é um bloco de <p> soltos gerados por um editor de texto do WordPress. Cada
registro ocupa de três a quatro parágrafos:

    <p>29  Regimar Souza do Nascimento  Cod241</p>
    <p>Contato: (68) 99933-5151, E-mail: <a href="mailto:...">...</a></p>
    <p>Vinculado: Auto escola Trovão</p>      (opcional)
    <p>Município: Rio Branco</p>

Três defeitos da fonte que o parser precisa absorver, todos observados no HTML real:

1. O separador de `Cod` varia: `Cod:1179`, `Cod;879`, `Cod: 1223` e `Cod241` (sem nada).
2. O nº de ordem repete (dois registros "116") e pula (não há "29" visível ao usuário,
   porque `Cod241` quebrava o padrão). Ele não serve de chave — a credencial serve.
3. Fora do container de conteúdo, o rodapé do site tem `Telefone:` e `E-mail:` do próprio
   DETRAN. Sem escopo, o último instrutor herda o contato institucional do órgão.

Além disso, os rótulos são digitados à mão e erram o acento (`Municìpio`, com crase).
Por isso rótulo se casa com o texto dobrado — sem acento e em minúsculas — e o valor sai
do texto original.
"""

from __future__ import annotations

import re

from selectolax.parser import HTMLParser, Node

from ..core.models import ParseResult, RawRecord, Rejeicao, Snapshot
from ..core.normalize import ErroDeNormalizacao, dobrar, para_instrutor
from .base import Fonte

CABECALHO = re.compile(r"^(?P<seq>\d{1,3})\s+(?P<nome>.+?)\s+Cod\s*[:;]?\s*(?P<cod>\d+)\s*$", re.I)
CONTATO = re.compile(r"cont[aá]to:?\s*([()\d\s\-+.]+)", re.I)
EMAIL_NO_TEXTO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

TITULO = "LISTA INSTRUTORES"


class ListaNaoEncontrada(Exception):
    pass


def _texto(no: Node) -> str:
    return re.sub(r"\s+", " ", no.text(deep=True, separator=" ").replace("\xa0", " ")).strip()


def _valor_do_rotulo(linhas: list[str], rotulo: str) -> str | None:
    """`rotulo` já vem dobrado. Devolve o valor com a grafia original.

    Aceita "Município: X", "Municìpio: X" (crase) e "Município X" (sem dois-pontos) —
    as três formas aparecem na mesma página.
    """
    for linha in linhas:
        cabeca, dois_pontos, cauda = linha.partition(":")
        if dois_pontos:
            if dobrar(cabeca) == rotulo and cauda.strip():
                return cauda.strip()
            continue
        primeira, _, resto = linha.partition(" ")
        if dobrar(primeira) == rotulo and resto.strip():
            return resto.strip()
    return None


def _container(arvore: HTMLParser) -> Node:
    for lixo in arvore.css("script, style"):
        lixo.decompose()
    candidatos = [c for c in arvore.css("div.elementor-widget-container") if TITULO in c.text()]
    if not candidatos:
        raise ListaNaoEncontrada(f"nenhum container com {TITULO!r}: o layout da página mudou")
    return candidatos[-1]


def _email(paragrafos: list[Node], texto_bloco: str) -> str | None:
    for no in paragrafos:
        for ancora in no.css("a"):
            href = ancora.attributes.get("href") or ""
            if href.lower().startswith("mailto:"):
                return href[7:].split("?", 1)[0]
    # Um dos 117 registros escreve o e-mail sem link.
    achado = EMAIL_NO_TEXTO.search(texto_bloco)
    return achado.group() if achado else None


class DetranAC(Fonte):
    uf = "ac"
    url = "https://www.detran.ac.gov.br/instrutores-autonomos/"
    descricao = "Instrutores autônomos credenciados — lista em HTML, sem paginação"

    def parse(self, snapshot: Snapshot) -> ParseResult:
        conteudo = _container(HTMLParser(snapshot.texto))
        paragrafos = [(p, _texto(p)) for p in conteudo.css("p")]
        paragrafos = [(p, t) for p, t in paragrafos if t]

        inicios = [i for i, (_, t) in enumerate(paragrafos) if CABECALHO.match(t)]
        if not inicios:
            raise ListaNaoEncontrada("container achado, mas nenhum registro casou o cabeçalho")

        instrutores, rejeicoes = [], []
        for posicao, comeco in enumerate(inicios):
            fim = inicios[posicao + 1] if posicao + 1 < len(inicios) else len(paragrafos)
            bloco = paragrafos[comeco:fim]
            cabecalho = CABECALHO.match(bloco[0][1])
            assert cabecalho is not None

            corpo = [t for _, t in bloco[1:]]
            texto_corpo = " ".join(corpo)
            contato = CONTATO.search(texto_corpo)

            bruto = RawRecord(
                uf=self.uf,
                fonte_url=snapshot.manifest.url,
                source_seq=int(cabecalho["seq"]),
                nome=cabecalho["nome"],
                credencial_id=cabecalho["cod"],
                telefone_raw=contato.group(1).strip() if contato else None,
                email_raw=_email([p for p, _ in bloco], texto_corpo),
                municipio_raw=_valor_do_rotulo(corpo, "municipio"),
                cfc_vinculado=_valor_do_rotulo(corpo, "vinculado"),
            )

            try:
                instrutores.append(para_instrutor(bruto))
            except ErroDeNormalizacao as erro:
                rejeicoes.append(
                    Rejeicao(
                        uf=self.uf,
                        motivo=erro.motivo,
                        valor=erro.valor,
                        nome=bruto.nome,
                        credencial_id=bruto.credencial_id,
                    )
                )

        return ParseResult(instrutores=instrutores, rejeicoes=rejeicoes)
