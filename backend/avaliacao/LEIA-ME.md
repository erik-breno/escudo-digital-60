# Medir a precisão do Detetive

Esta pasta mede quantas vezes o Detetive de Golpes acerta. É a "calibração da IA" da etapa 6 do plano de trabalho e dá os números para o relatório e os artigos.

O programa analisa cada mensagem de [`mensagens.json`](mensagens.json) pelo mesmo caminho do app:

1. esconde os dados pessoais;
2. consulta o Gemini;
3. aplica as regras do servidor.

Depois compara o nível de risco dado pelo Detetive com a resposta certa.

## Como rodar

Na pasta `backend`, com a `GEMINI_API_KEY` no arquivo `backend/.env`:

```bash
python avaliacao/avaliar_detetive.py --limite 3     # teste rápido: 3 golpes + 3 seguras
python avaliacao/avaliar_detetive.py                # conjunto inteiro
python avaliacao/avaliar_detetive.py --repeticoes 3 # analisa cada mensagem 3 vezes (consistência)
```

**Onde roda:** no próprio computador, e não no servidor do Render. Assim a medição não gasta o limite de análises do app nem entra na contagem de uso do relatório.

**Cota do Gemini:** cada mensagem é uma consulta à IA, e há uma pausa de 6 segundos entre elas, que se muda com `--pausa`. Se a chave gratuita bater no limite, as falhas aparecem no relatório e ficam fora da conta.

**Resultados:** ficam em `avaliacao/resultados/<data-hora>/`:

- `relatorio.md`: tabelas prontas para o relatório e os artigos;
- `resultados.csv`: uma linha por mensagem (abre no Excel);
- `resumo.json`: os números, para comparar duas versões.

## O que cada número significa

| Medida | Pergunta que responde |
|---|---|
| **Acurácia** | Em quantas mensagens o Detetive acertou, no total? Vem com o intervalo de confiança de 95% (método de Wilson) |
| **Sensibilidade** | Dos golpes, quantos o Detetive pegou? **O número mais importante para o público 60+**: um golpe que passa como "seguro" é o pior erro |
| **Especificidade** | Das mensagens seguras, quantas não deram alarme falso? |
| **Precisão** | Dos alarmes, quantos eram golpe de verdade? |
| **F1** | Equilíbrio entre precisão e sensibilidade |

O Detetive responde ALTO, MÉDIO ou BAIXO. O relatório mostra duas leituras:

- **cautelosa (principal):** MÉDIO conta como alerta, porque o app já manda a pessoa desconfiar;
- **estrita:** só ALTO conta como "é golpe".

## O conjunto de mensagens

Cada mensagem tem:

```json
{ "id": "golpe-021", "golpe": true, "categoria": "falso-parente", "origem": "real-anonimizado", "texto": "..." }
```

- **`golpe`:** a resposta certa: `true` (é golpe) ou `false` (é segura).
- **`origem`:** de onde veio a mensagem:
  - `exemplo-escrito`: escrita pela equipe;
  - `real-anonimizado`: recebida por alguém de verdade, com os dados pessoais trocados por dados inventados.

> ⚠️ **Para o artigo:** as 40 mensagens que vêm no repositório foram **escritas pela equipe**. Exemplos escritos costumam ser mais fáceis que mensagens reais, então a precisão medida com eles tende a sair **acima** da real. Antes de publicar números:
>
> 1. Junte mensagens reais. Fontes possíveis:
>    - o mapeamento do item 3.1;
>    - participantes das oficinas, com autorização;
>    - alertas oficiais de bancos e órgãos públicos.
> 2. Troque nomes, CPFs, telefones e chaves Pix por dados inventados, e marque a origem como `real-anonimizado`.
> 3. Mantenha golpes e mensagens seguras em quantidades parecidas. Inclua mensagens seguras parecidas com golpes, como uma cobrança verdadeira ou um aviso real do banco. São elas que mostram os alarmes falsos.
> 4. Peça para duas pessoas da equipe classificarem cada mensagem sem ver a resposta da outra. Quando discordarem, decidam juntas com o orientador.

**Não mude o conjunto no meio de uma comparação.** O relatório mostra uma "versão" do conjunto e uma das instruções da IA (o prompt). Para comparar duas versões do Detetive, por exemplo antes e depois de pôr exemplos no prompt (item 10), use o **mesmo** conjunto nas duas medições.
