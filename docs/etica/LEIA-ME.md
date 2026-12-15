# Comitê de Ética (CEP) e termo de consentimento

[← Guia da equipe](../operacao.md)

O teste antes e depois e o questionário SUS das oficinas são **pesquisa com pessoas**. Para usar esses resultados em relatórios de pesquisa, artigos, TCC ou eventos, o projeto precisa ser aprovado pelo **Comitê de Ética em Pesquisa (CEP)** antes da coleta. Esta pasta reúne um ponto de partida; **quem decide e assina é o pesquisador responsável (o orientador)**.

| Arquivo | Para quê |
|---|---|
| [`termo-de-consentimento.html`](termo-de-consentimento.html) | rascunho do termo (TCLE) em linguagem simples, para imprimir em duas vias ([abrir no site](https://erik-breno.github.io/escudo-digital-60/docs/etica/termo-de-consentimento.html)) |
| [`dados-e-protecao.md`](dados-e-protecao.md) | o que o app coleta, onde fica, quem acessa, riscos e como são reduzidos: texto de apoio para o projeto |

> ⚠️ Isto é um rascunho feito a partir do funcionamento do app, não uma orientação jurídica nem um parecer de ética. O orientador e o CEP podem pedir mudanças.

## Precisa passar pelo CEP?

**Para publicar os resultados como pesquisa, sim.** A Resolução CNS nº 510/2016 (pesquisas em Ciências Humanas e Sociais) dispensa de avaliação só alguns casos, listados no parágrafo único do art. 1º, como pesquisas de opinião pública com participantes não identificados ou com dados de acesso público. A Conep orienta que a dispensa só vale quando **todos** os procedimentos do projeto se encaixam nesses casos (Ofício Circular nº 17/2022). Oficina com teste antes e depois, questionário e termo assinado não se encaixa. TCC e monografias também precisam passar pelo CEP.

Decisões do orientador:
- **Resolução:** a 510/2016 costuma ser a usada em pesquisas educacionais e de extensão como esta; se o projeto for enquadrado na área da saúde, a 466/2012.
- **Enquanto não houver aprovação:** a oficina pode acontecer como atividade de extensão, mas **sem usar** o teste e o SUS como dados de pesquisa. Dados coletados antes da aprovação não podem ser usados depois.

O CEP da UFOPA ([ufopa.edu.br/cep](https://www.ufopa.edu.br/cep)) recebe os projetos pela **Plataforma Brasil**. Depois de cada parecer com pendências, há prazo para responder (no regimento do CEP-UFOPA, 30 dias).

## Lista para a Plataforma Brasil

Confiram a lista atual na página do CEP-UFOPA; em geral pedem:

- [ ] **Cadastro** do pesquisador responsável e da equipe na Plataforma Brasil.
- [ ] **Projeto detalhado:** justificativa, objetivos, participantes (pessoas com 60 anos ou mais que vão às oficinas; critérios de inclusão e de exclusão), procedimentos (oficina de ~2 horas; teste com 8 mensagens antes e depois; SUS com 10 itens), análise (médias, ganho, taxa de cliques em links, intervalos de confiança), riscos e benefícios, guarda e descarte. Use o [`dados-e-protecao.md`](dados-e-protecao.md).
- [ ] **Folha de rosto**, gerada pela Plataforma Brasil e assinada pelo responsável da unidade da UFOPA.
- [ ] **Termo de consentimento** (o rascunho desta pasta, revisado).
- [ ] **Instrumentos de coleta:** as 8 mensagens do teste e as 10 frases do SUS, de [`dados/oficina.json`](../../dados/oficina.json), copiadas para um documento. As frases do SUS foram escritas em linguagem simples a partir da versão brasileira validada; citem as duas referências abaixo e expliquem a adaptação:
  - BROOKE, J. SUS: a "quick and dirty" usability scale. In: JORDAN, P. W. et al. (ed.). *Usability Evaluation in Industry*. London: Taylor & Francis, 1996. p. 189–194.
  - LOURENÇO, D. F.; CARMONA, E. V.; LOPES, M. H. B. M. Tradução e adaptação transcultural da System Usability Scale para o português do Brasil. *Aquichan*, v. 22, n. 2, e2228, 2022. DOI: [10.5294/aqui.2022.22.2.8](https://doi.org/10.5294/aqui.2022.22.2.8).
- [ ] **Carta de anuência** de cada local das oficinas (CRAS, UBS, centro de convivência), assinada pela direção, autorizando a atividade.
- [ ] **Cronograma** com a coleta **depois** da data prevista de aprovação.
- [ ] **Orçamento** (impressões, transporte), mesmo que pequeno, dizendo quem paga.

## Como usar o termo

1. Abra o [termo no site](https://erik-breno.github.io/escudo-digital-60/docs/etica/termo-de-consentimento.html) e preencha os campos amarelos: local, pesquisador responsável, contatos da equipe, contatos do CEP-UFOPA, CAAE e número do parecer (estes dois só existem depois da aprovação). Os campos ficam guardados naquele navegador.
2. Imprima: saem a **via do participante** e a **via da equipe**. Uma de cada por pessoa, e algumas a mais.
3. Na oficina, leia o termo em voz alta e responda às dúvidas. Quem aceitar assina as duas vias; quem não sabe ou não consegue assinar põe a **digital**, e uma testemunha (que não seja da equipe, de preferência alguém de confiança da pessoa) assina junto.
4. No app, antes do teste, a pessoa confirma que aceitou ("✅ Sim, aceitei participar"). Quem não quiser toca em "Não quero participar" e segue na oficina sem o teste.
5. Anote o código e o número do cartão **só na via do participante**. Guarde as vias da equipe num envelope fechado, separadas de qualquer anotação com números de cartão.

Alguns CEPs pedem rubrica do participante e do pesquisador em todas as páginas: se for o caso, acrescentem a linha no rodapé.

## Se alguém quiser retirar as respostas

A pessoa (ou um familiar, com a via do participante) informa o código da oficina e o número do cartão. No Supabase, em **SQL Editor**, troque o código e o número e rode:

```sql
delete from oficina_sus       where oficina = 'CRAS-NOVA-2027' and participante = 7;
delete from oficina_respostas where oficina = 'CRAS-NOVA-2027' and participante = 7;
```

Se a análise já tiver sido feita, refaça os números sem essa pessoa antes de publicar. Anote a data da retirada (sem o nome) para o relatório final ao CEP.

## Depois da aprovação

- Preencha o CAAE e o número do parecer no termo e reimprima.
- Mudou o teste, o questionário ou o que o app coleta? Envie uma **emenda** ao CEP antes de usar a versão nova.
- Envie os relatórios parcial e final pela Plataforma Brasil (em "Notificação"), nos prazos que o CEP pedir.
