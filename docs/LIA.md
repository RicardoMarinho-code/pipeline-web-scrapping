# Avaliação de Legítimo Interesse (LIA)

> **Rascunho técnico, não parecer jurídico.** Quem escreveu isto é o time de engenharia.
> A LIA precisa ser revisada e assinada por advogado antes da primeira abordagem a
> qualquer instrutor. Enquanto não estiver assinada, o pipeline pode extrair e o CSV pode
> existir — mas **nenhuma mensagem sai**.

Estrutura conforme o *Guia Orientativo sobre Legítimo Interesse* da ANPD.

## Por que isto existe

A ANPD afirmou no **Radar Tecnológico nº 3 (novembro/2024)** que *web scraping* é
tratamento de dados pessoais e está sujeito à LGPD **mesmo quando o dado é publicamente
acessível**. A disponibilidade pública, por si só, não legitima qualquer uso. Scraping
entrou na agenda regulatória da ANPD para 2025, com ações de fiscalização previstas.

Portanto: a base legal precisa estar escrita **antes**, não depois.

## 1. Finalidade

Identificar instrutores de trânsito autônomos credenciados pelos DETRANs estaduais e
convidá-los a atuar como mentores na plataforma BibiGO.

Finalidade **única**. Esta base não vira lista de anúncios, não é vendida, não é cedida a
terceiros, e não é republicada como diretório público. Qualquer um desses usos exige nova
avaliação — o risco é materialmente diferente.

## 2. Necessidade

- Os dados tratados são exclusivamente: nome, município, número de credencial, telefone e
  e-mail, mais o CFC ao qual o instrutor eventualmente se vincula.
- **CPF nunca é tratado**, mesmo que a fonte o exponha. Há uma guarda de código
  (`core/pii.py`) que o remove na entrada e uma barreira que aborta o export se um CPF
  chegar até lá.
- Não há como convidar um profissional sem nome e sem um canal de contato. Não existe
  meio menos invasivo de atingir a finalidade.

## 3. Balanceamento

**A favor.** O dado é publicado pelo próprio poder público, em cumprimento à Resolução
CONTRAN nº 1.020/2025, justamente para que candidatos à CNH possam localizar instrutores
autorizados. São dados profissionais, não íntimos. O convite é de natureza profissional e
oferece ao instrutor um canal adicional de captação de alunos.

**Contra.** O titular não entregou o dado à BibiGO; entregou ao DETRAN, para outra
finalidade. A expectativa legítima dele é ser encontrado por *alunos*, não ser prospectado
por *empresas*. A ANPD sinaliza que dado coletado de fonte pública gera expectativa menor
do que dado coletado do próprio titular. O e-mail e o telefone são pessoais, não
corporativos — em muitos casos, o mesmo número que a pessoa usa na vida privada.

**Conclusão preliminar.** O interesse é legítimo e o tratamento é proporcional, **desde que
as salvaguardas abaixo estejam todas ativas.** Sem elas, o balanceamento não se sustenta.

## 4. Salvaguardas (implementadas no código)

| Salvaguarda | Onde vive |
|---|---|
| Proveniência: URL, data, hash do que foi baixado | `core/snapshot.py`, `data/raw/**/*.manifest.json` |
| Minimização e remoção de CPF | `core/pii.py` |
| Barreira que aborta o export se um CPF escapar | `core/export.py` → `pii.assert_sem_cpf` |
| Opt-out permanente, guardado como hash salgado | `core/suppression.py` |
| Quem sai da lista do DETRAN vira `sumiu_da_fonte` e não é mais abordado | `core/diff.py` |
| `robots.txt` respeitado, 1 requisição a cada 2s, `User-Agent` identificado | `core/fetching.py` |

## 5. Transparência (art. 9º) — pendente

A **primeira** mensagem a qualquer instrutor precisa dizer, sem letra miúda:

1. quem é a BibiGO e por que está entrando em contato;
2. **de onde veio o dado** — nomeando o DETRAN e a URL da lista pública;
3. como exercer os direitos do art. 18;
4. como sair, em um passo, para sempre.

Quem pedir para sair entra na lista de supressão via `leads suprimir <email|telefone>` e
nunca mais aparece em nenhum export, mesmo que continue publicado pelo DETRAN.

> Disparo de mensagem comercial não solicitada também esbarra no Código de Defesa do
> Consumidor e nas regras de "Não Perturbe". Confirmar canal e cadência com o jurídico.

## 6. Retenção — a definir

Proposta: expurgar do ledger quem estiver `sumiu_da_fonte` há mais de 12 meses, exceto os
registros da lista de supressão, que são permanentes por definição (são o que impede a
reabordagem). **Ainda não implementado.**

## 7. Pendências antes do primeiro contato

- [ ] Revisão e assinatura por advogado.
- [ ] Redigir o texto de primeiro contato com o aviso de origem do item 5.
- [ ] Definir e implementar a política de retenção do item 6.
- [ ] Nomear o encarregado (DPO) e publicar o canal de contato do titular.
