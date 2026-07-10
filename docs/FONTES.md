# Inventário de fontes por UF

Cada DETRAN publica do seu jeito. Não existe dataset nacional consolidado de instrutores
autônomos credenciados. Este arquivo registra o que foi **verificado de fato** contra o que
é só indício de busca — a distinção importa: adapter escrito sobre suposição quebra na
primeira execução.

Base normativa: **Resolução CONTRAN nº 1.020/2025** (vigente desde dez/2025), que admite as
aulas práticas de primeira habilitação com Instrutor de Trânsito Autônomo e obriga os
DETRANs a manter a relação pública desses credenciados.

## Verificadas

### AC — implementado ✅

- URL: <https://www.detran.ac.gov.br/instrutores-autonomos/>
- Formato: parágrafos `<p>` soltos, gerados por editor de texto do WordPress/Elementor.
- Sem paginação, sem captcha, sem formulário, sem JavaScript. Um `GET` basta.
- `robots.txt`: bloqueia apenas `/wp-admin/`. Sem `Crawl-delay`. Extração permitida.
- Não envia `ETag` nem `Last-Modified` — o `GET` condicional não ajuda aqui; a detecção de
  mudança se dá pelo `sha256` do corpo.
- **117 registros** na leitura de 09/07/2026. Campos: nome, `Cod`, telefone, e-mail,
  município e, em 21 deles, o CFC ao qual o instrutor é vinculado.

Defeitos da fonte que o adapter absorve (todos observados no HTML real, todos cobertos por
teste em `tests/test_ac_parser.py`):

| Defeito | Exemplo |
|---|---|
| Separador de `Cod` varia | `Cod:1179`, `Cod;879`, `Cod: 1223`, `Cod241` |
| Nº de ordem repete e não é chave | dois registros "116" |
| Rótulo com acento errado | `Municìpio:` (crase) |
| Rótulo sem dois-pontos | `Município Rodrigues Alves` |
| E-mail digitado errado | `...@gmailcom` — vira aviso, não descarte |
| Grafia fora do IBGE | `Porto Valter` → `Porto Walter` (alias) |
| Rodapé do site fica após o último registro | contato institucional do DETRAN |

### PR — não implementado

- Página de entrada: <https://www.detran.pr.gov.br/Pagina/Instrutor-de-Transito-Autonomo>
- A consulta em si é um Struts legado (`listarRelacaoInstrutoresAutonomos.do`). Um `GET`
  simples devolve o *shell* do sistema de habilitação, não a lista — exige sessão e/ou
  submissão de formulário.
- É a **fatia 2** proposta: é ela que prova se a interface `Fonte` aguenta fonte
  form-driven, e se `playwright` passa a ser necessário.

### SP — não implementado

- <https://credenciados.detran.sp.gov.br/> — "Consulta de Regulados", por categoria
  (inclui "Instrutor de Trânsito"). Interface de formulário; não se observou download em
  massa nem endpoint JSON documentado.
- Mercado grande, fonte cara. Antes de escrever adapter, tentar a via LAI (abaixo).

## Indícios de busca — não verificados

Precisam de inspeção antes de virar adapter. Não confie nesta seção.

| UF | Pista |
|---|---|
| SC | `detran.sc.gov.br/instrutores-credenciados/` — página existe; formato não confirmado |
| PE | `detran.pe.gov.br` — lista de CFCs; instrutores autônomos não localizados |
| ES | `detran.es.gov.br` — páginas de CFCs |
| DF | `detran.df.gov.br/texto-credenciados/` |
| MA | `detran.ma.gov.br/Credenciados/Listar/cfc` — retornou **404** na verificação |

## A via preferencial: LAI / e-SIC

Para qualquer DETRAN que não publique a relação, ou que a esconda atrás de formulário ou
captcha, **peça o dado formalmente** pelo e-SIC (Lei de Acesso à Informação, 12.527/2011),
em vez de escrever um adapter frágil.

Costuma render planilha limpa, não quebra quando o site muda de tema, e produz trilha
documental de que o dado veio de fonte oficial mediante pedido — o que reforça a
proveniência exigida pela [LIA](LIA.md).

Regra prática: **captcha é sinal de que a resposta certa é o e-SIC, não o `playwright`.**

## Como adicionar uma UF

1. Baixe a página uma vez à mão. Leia o HTML antes de escrever qualquer regex.
2. Anote os defeitos da fonte aqui, nesta tabela. Eles são o requisito, não o acidente.
3. Crie `src/detran_leads/sources/<uf>.py` herdando de `Fonte`, implementando `parse`.
4. Vendorize `src/detran_leads/core/data/municipios_<uf>.json` a partir da API do IBGE:
   `https://servicodados.ibge.gov.br/api/v1/localidades/estados/<UF>/municipios`
5. Registre em `sources/__init__.py`.
6. Crie a fixture **anonimizada** em `tests/fixtures/<uf>/` — nomes, telefones e e-mails
   inventados, defeitos preservados. Dado pessoal real nunca entra no git.
