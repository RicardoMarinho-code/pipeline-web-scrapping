# pipeline-web-scrapping

Extrai instrutores de trânsito autônomos credenciados pelos DETRANs estaduais, para
recrutá-los como mentores na BibiGO.

A Resolução CONTRAN nº 1.020/2025 admite as aulas práticas de primeira habilitação com
Instrutor de Trânsito Autônomo, e obriga cada DETRAN a publicar a relação dos credenciados.
Este pipeline lê essas relações.

> **Antes de abordar qualquer instrutor, leia [docs/LIA.md](docs/LIA.md).** Extrair é uma
> coisa; contatar é outra, e depende de base legal assinada.

## Instalação

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # Linux/macOS: .venv/bin/python
```

Defina `LEADS_CONTATO` com um e-mail de contato: ele entra no `User-Agent`, para que o
DETRAN saiba quem está acessando e como pedir que você pare. Sem a variável, o pipeline
funciona, mas se apresenta anonimamente — o que é pior etiqueta.

```bash
export LEADS_CONTATO="contato@seudominio.com.br"
```

## Uso

```bash
leads fontes                  # que UFs têm adapter
leads fetch  --uf ac          # baixa e grava o snapshot cru  (único acesso à rede)
leads parse  --uf ac          # lê o snapshot do disco e extrai  (offline)
leads diff   --uf ac          # funde no ledger: novos, alterados, sumidos
leads export --uf ac          # CSV de leads, já com a supressão aplicada

leads suprimir fulano@exemplo.com     # opt-out permanente
```

Execução recorrente é um `cron`/Task Scheduler chamando `fetch && parse && diff`. Não há
orquestrador, e não deve haver enquanto couber em um punhado de UFs.

## O desenho, em uma frase

`fetch` é o único estágio que toca a rede; `parse` é função pura sobre os bytes já gravados
em disco.

Disso decorre quase tudo o mais: um bug de parser se conserta sem reincomodar o servidor do
DETRAN, o resultado de ontem é reproduzível, o parser é testável offline com fixture, e o
manifesto de cada snapshot (URL, data, `sha256`) é a prova de proveniência que a LGPD exige.

## Invariantes

Estas regras não são estilo. Se alguma cair, o pipeline está errado:

- **Linha ruim nunca é descartada em silêncio.** Vai para `data/rejected/` com o motivo.
  Valor inválido nunca é coagido para um default.
- **A credencial é a chave. O número de ordem da página não é** — ele repete e pula.
  Credencial repetida com pessoa diferente **falha o run**, não deduplica no escuro.
- **Quem some da fonte não é apagado**, vira `sumiu_da_fonte` — pode ser credencial cassada,
  e o que importa é justamente não abordar essa pessoa.
- **CPF nunca é persistido**, mesmo que a fonte exponha. Há uma barreira que aborta o export.
- **Opt-out é para sempre**, guardado como hash salgado, checado antes de todo export.

## Onde as coisas ficam

```
src/detran_leads/
  core/      snapshot, fetching, normalize, identity, diff, suppression, export, pii
  sources/   um adapter por UF — ac.py hoje
tests/
  fixtures/  HTML anonimizado: nomes falsos, defeitos reais
docs/
  LIA.md     avaliação de legítimo interesse — leia antes de contatar alguém
  FONTES.md  o que cada DETRAN publica, e o que ainda não foi verificado
data/        gitignored: contém dados pessoais, nunca vai para o git
```

## Adicionar uma UF

Veja [docs/FONTES.md](docs/FONTES.md). Resumo: leia o HTML à mão antes de escrever regex,
anote os defeitos da fonte (eles são o requisito), e a fixture de teste vai anonimizada.
