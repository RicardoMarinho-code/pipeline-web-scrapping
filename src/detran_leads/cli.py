"""CLI. Cada estágio é um verbo, independentemente re-executável. Só `fetch` toca a rede."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime

from .core import diff as diff_mod
from .core import export as export_mod
from .core import paths, snapshot, suppression
from .core.fetching import ClienteEducado, NaoModificado
from .core.identity import deduplicar
from .core.models import Instrutor
from .sources import REGISTRO


def _fonte(uf: str):
    try:
        return REGISTRO[uf.lower()]
    except KeyError:
        conhecidas = ", ".join(sorted(REGISTRO)) or "(nenhuma)"
        raise SystemExit(f"UF sem adapter: {uf!r}. Disponíveis: {conhecidas}") from None


def cmd_fontes(_: argparse.Namespace) -> int:
    for uf, fonte in sorted(REGISTRO.items()):
        print(f"{uf}  {fonte.url}\n    {fonte.descricao}")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    fonte = _fonte(args.uf)
    anterior = snapshot.ultimo(fonte.uf)
    with ClienteEducado() as cliente:
        try:
            resposta = fonte.fetch(cliente, anterior.manifest if anterior else None)
        except NaoModificado:
            print(f"304 Not Modified — conteúdo idêntico ao último snapshot de {fonte.uf}.")
            return 0
        snap = snapshot.salvar(fonte.uf, resposta, cliente.user_agent)

    igual = anterior is not None and anterior.manifest.sha256 == snap.manifest.sha256
    print(f"{snap.manifest.status_code} {snap.manifest.num_bytes} bytes -> {snap.manifest.arquivo}")
    print(f"sha256 {snap.manifest.sha256}{'  (idêntico ao anterior)' if igual else ''}")
    return 0


def cmd_parse(args: argparse.Namespace) -> int:
    fonte = _fonte(args.uf)
    snap = snapshot.resolver(fonte.uf, args.snapshot)
    resultado = fonte.parse(snap)
    instrutores = deduplicar(resultado.instrutores)

    carimbo = snap.manifest.fetched_at.strftime("%Y%m%dT%H%M%SZ")
    snapshot.escrever_json(
        paths.parseado(fonte.uf) / f"{carimbo}.json",
        {
            "visto_em": snap.manifest.fetched_at.isoformat(),
            "fonte_url": snap.manifest.url,
            "snapshot_sha256": snap.manifest.sha256,
            "instrutores": [json.loads(i.model_dump_json()) for i in instrutores],
        },
    )
    if resultado.rejeicoes:
        snapshot.escrever_json(
            paths.rejeitado(fonte.uf) / f"{carimbo}.json",
            [json.loads(r.model_dump_json()) for r in resultado.rejeicoes],
        )

    print(f"{len(instrutores)} instrutores  |  {len(resultado.rejeicoes)} rejeitados")
    for rejeicao in resultado.rejeicoes:
        print(f"  rejeitado: {rejeicao.motivo}  {rejeicao.nome!r}  valor={rejeicao.valor!r}")
    if resultado.rejeicoes and not args.ignorar_rejeicoes:
        print("\nHá linhas rejeitadas. Corrija e rode `parse` de novo — o fetch não se repete.")
        return 1
    return 0


def _ultimo_parse(uf: str) -> dict:
    arquivos = sorted(paths.parseado(uf).glob("*.json")) if paths.parseado(uf).is_dir() else []
    if not arquivos:
        raise SystemExit(f"nenhum parse para {uf}. Rode `leads parse --uf {uf}` antes.")
    return json.loads(arquivos[-1].read_text(encoding="utf-8"))


def cmd_diff(args: argparse.Namespace) -> int:
    uf = _fonte(args.uf).uf
    dados = _ultimo_parse(uf)
    instrutores = [Instrutor.model_validate(d) for d in dados["instrutores"]]
    visto_em = datetime.fromisoformat(dados["visto_em"])

    ledger = diff_mod.carregar_ledger(uf)
    resultado = diff_mod.aplicar(ledger, instrutores, visto_em)
    diff_mod.gravar_ledger(uf, ledger)

    print(
        f"novos {len(resultado.novos)}  alterados {len(resultado.alterados)}  "
        f"removidos {len(resultado.removidos)}  inalterados {len(resultado.inalterados)}"
    )
    for chave in resultado.removidos:
        print(f"  sumiu da fonte (não abordar): {chave}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    uf = _fonte(args.uf).uf
    ledger = diff_mod.carregar_ledger(uf)
    if not ledger:
        raise SystemExit(f"ledger vazio para {uf}. Rode `leads diff --uf {uf}` antes.")
    resultado = export_mod.para_csv(uf, ledger, incluir_inativos=args.incluir_inativos)
    print(f"{resultado.escritas} linhas -> {resultado.caminho}")
    print(f"suprimidas {resultado.suprimidas}  |  inativas omitidas {resultado.inativas}")
    return 0


def cmd_suprimir(args: argparse.Namespace) -> int:
    adicionados = suppression.suprimir(*args.valores)
    print(f"{adicionados} novo(s) na lista de supressão (total protegido por hash salgado).")
    return 0


def main(argv: list[str] | None = None) -> int:
    analisador = argparse.ArgumentParser(prog="leads", description=__doc__)
    sub = analisador.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("fontes", help="lista os adapters disponíveis")
    p.set_defaults(func=cmd_fontes)

    p = sub.add_parser("fetch", help="baixa e grava o snapshot cru (único acesso à rede)")
    p.add_argument("--uf", required=True)
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("parse", help="lê um snapshot do disco e extrai os instrutores")
    p.add_argument("--uf", required=True)
    p.add_argument("--snapshot", help="arquivo específico; por padrão, o mais recente")
    p.add_argument("--ignorar-rejeicoes", action="store_true")
    p.set_defaults(func=cmd_parse)

    p = sub.add_parser("diff", help="funde o último parse no ledger e mostra o que mudou")
    p.add_argument("--uf", required=True)
    p.set_defaults(func=cmd_diff)

    p = sub.add_parser("export", help="gera o CSV de leads, aplicando a supressão")
    p.add_argument("--uf", required=True)
    p.add_argument("--incluir-inativos", action="store_true")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("suprimir", help="adiciona e-mails/telefones ao opt-out permanente")
    p.add_argument("valores", nargs="+")
    p.set_defaults(func=cmd_suprimir)

    args = analisador.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
