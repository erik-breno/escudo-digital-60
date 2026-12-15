# Guia da equipe: operação, dados e pesquisa

[← Voltar ao README](../README.md)

## Banco de dados (Supabase)

A contagem de uso e os dados das oficinas ficam num banco PostgreSQL gratuito do [Supabase](https://supabase.com).

**Configurar (uma vez só, uns 15 minutos)**

1. Crie uma conta e um projeto no Supabase (região **South America (São Paulo)**). Use a conta do projeto PET ou de quem coordena, não uma conta pessoal que vai sumir quando a pessoa sair do grupo. Guarde a senha do banco que o Supabase pede (ela não é usada pelo app, mas serve para recuperar o projeto).
2. No painel do projeto, abra **SQL Editor**, cole **todo** o arquivo [`backend/supabase/schema.sql`](../backend/supabase/schema.sql) e clique em **Run**. Deve aparecer *Success. No rows returned*.
3. Copie duas coisas do Supabase:
   - o **Project URL** (em **Project Settings → Data API**, ou no botão **Connect**, no topo): algo como `https://abcdefgh.supabase.co`;
   - a **chave secreta** (em **Project Settings → API Keys**): a *secret key*, que começa com `sb_secret_` (nas contas antigas, a *service_role*). **Não** é a *publishable* nem a *anon*: essas são públicas e não leem nada.
4. No Render, no serviço do Escudo, em **Environment → Add Environment Variable**, crie:
   - `SUPABASE_URL` = o Project URL
   - `SUPABASE_SERVICE_KEY` = a chave secreta

   Salve (**Save, rebuild, and deploy**). O Render reinicia o servidor em 1 ou 2 minutos.

> 🔒 A chave secreta dá acesso total ao banco. Ela fica **só no Render**: nunca no `index.html`, no GitHub, em prints ou em mensagens. Se vazar, gere outra em **API Keys**, troque no Render e apague a antiga. As tabelas têm RLS ligada e nenhuma regra pública, então a chave pública do Supabase não lê nada.

Sem essas duas variáveis, o servidor continua funcionando com arquivos locais (bom para testar no computador), mas no Render a contagem é apagada a cada publicação e o Modo Oficina recusa os códigos.

**Conferir**

5. Abra o [painel do PET](https://erik-breno.github.io/escudo-digital-60/painel/) com a senha `STATS_TOKEN`. O quadro **Banco de dados**, no topo, testa o endereço, o tipo da chave, as 4 tabelas, a permissão de gravar, o envio da contagem de uso e as oficinas ativas, e diz o que corrigir. O certo é: **✅ Tudo pronto: Supabase conectado.**
   *(O mesmo resultado, em texto: `https://escudo-digital-60.onrender.com/diagnostico?token=SUA_SENHA`.)*

| O quadro diz | O que fazer |
|---|---|
| Supabase não configurado | falta uma das variáveis do passo 4 (ou o Render ainda está reiniciando) |
| Endereço do projeto: endereço do painel do site | use o Project URL (`https://....supabase.co`), não o endereço `supabase.com/dashboard/...` |
| Chave do Supabase: chave PÚBLICA | troque pela chave secreta (`sb_secret_...`) |
| Tabela ... não existe | rode o `schema.sql` inteiro de novo (passo 2) |
| O Supabase recusou a chave | a chave foi copiada pela metade ou foi apagada no Supabase |
| Não consegui conectar / demorou demais | confira o Project URL; ou o projeto foi **pausado** (abaixo) |

**Teste de ponta a ponta (antes da primeira oficina)**

6. No **SQL Editor**, cadastre uma oficina de teste:
   ```sql
   insert into oficinas (codigo, descricao) values ('TESTE-PET', 'Teste da equipe');
   ```
   Em até 1 minuto, `TESTE-PET` aparece em "Oficinas ativas", no painel.
7. No celular, abra `https://erik-breno.github.io/escudo-digital-60/?oficina=TESTE-PET&participante=1`, faça o **teste antes**, depois o **teste depois** e o **SUS**.
8. No painel, toque em **🔄 Atualizar** e filtre por `TESTE-PET`: deve aparecer 1 participante, com as notas e o SUS. A contagem de uso também sobe (é enviada ao banco a cada 30 segundos).
9. Apague o teste, para ele não entrar nos resultados da pesquisa:
   ```sql
   delete from oficina_sus       where oficina = 'TESTE-PET';
   delete from oficina_respostas where oficina = 'TESTE-PET';
   delete from oficinas          where codigo  = 'TESTE-PET';
   ```

**Projeto pausado:** no plano gratuito, o Supabase pausa o projeto depois de uns 7 dias sem uso. Ele não perde os dados, mas o servidor deixa de gravar. **Na semana de cada oficina, abra o painel**: se o quadro acusar erro de conexão, entre no Supabase e clique em **Restore project** (leva alguns minutos).

## Relatório de uso (PET)

O servidor conta, **por dia**, quantas vezes cada parte do app foi usada: aberturas, respostas do simulador, análises por nível de risco, avaliações "a análise estava certa?", ligações para os telefones de ajuda, compartilhamentos, toques nos links falsos do simulador, certificados gerados, revisões dos cenários errados, aberturas do golpe da semana, conferências feitas sem internet, avisos de versão nova, prints enviados com ou sem tarja e instalações do app. Não guarda IP, mensagens, prints, horário exato nem nada que identifique a pessoa.

1. No Render, em **Environment**, crie a variável `STATS_TOKEN` com uma senha longa (só a equipe deve saber).
2. Para ver os números em gráficos, abra o **[painel do PET](https://erik-breno.github.io/escudo-digital-60/painel/)** (veja abaixo). Ou os números puros: `https://escudo-digital-60.onrender.com/estatisticas?token=SUA_SENHA`
3. Para abrir numa planilha (Excel / Google Planilhas): acrescente `&formato=csv` ao endereço.

Sem a variável `STATS_TOKEN`, o relatório fica desligado (o endereço responde "não encontrado").

### Painel do PET (gráficos para relatórios e slides)

Endereço: **https://erik-breno.github.io/escudo-digital-60/painel/**. A senha é a mesma `STATS_TOKEN`.

| Gráfico | O que mostra |
|---|---|
| Banco de dados (quadro no topo) | se o Supabase está configurado e pronto para a oficina, e o que corrigir se não estiver |
| Uso por dia | quantas vezes o app foi aberto e quantas análises o Detetive fez em cada dia (dias sem uso entram com zero) |
| Resultado das análises do Detetive | % das análises que deram risco alto, médio e baixo |
| Precisão do Detetive no uso real | das pessoas que responderam "A análise estava certa?", quantas disseram "sim", por nível de risco e mês a mês, com o intervalo de confiança de 95% (veja "Precisão do Detetive", abaixo) |
| Acerto por pergunta: antes × depois | % de respostas certas em cada mensagem do teste, nas oficinas |
| Acerto de cada participante: antes → depois | a nota de cada número de cartão no início e no fim (só quem fez os dois testes), em ordem de ganho |
| Usabilidade (SUS) | quantas pessoas deram cada faixa de nota, com a média e a referência 68 |

Também mostra a **taxa de cliques em links falsos** antes e depois. Dá para filtrar uma oficina pelo código.

- **🖼️ Baixar imagem (PNG):** cada gráfico sai em alta resolução, com fundo branco, título, legenda, valores e fonte, pronto para colar no relatório ou nos slides (mesmo com o celular ou o computador no modo escuro).
- **Ver os números em tabela:** os mesmos valores do gráfico, para conferir ou copiar.
- **Baixar CSV:** as planilhas do uso e das oficinas.

> 🔒 A senha vai só no cabeçalho da conexão segura com o servidor (nunca no endereço da página) e só para `escudo-digital-60.onrender.com`. Ela só fica guardada se você marcar "Lembrar até fechar esta aba". Num computador compartilhado, toque em **Sair** no fim. Senha errada responde como "não encontrado". Se o painel avisar que o banco não está configurado, falta o Supabase (acima).
>
> ⚠️ O painel precisa do servidor atualizado (ele passou a aceitar a senha no cabeçalho `Authorization`). Depois de enviar ao GitHub, confira se o Render publicou a versão nova (*Manual Deploy → Deploy latest commit*, se o deploy automático estiver desligado).

> ⚠️ **Sem o Supabase**, a contagem fica num arquivo que o Render gratuito apaga a cada nova publicação. **Com o Supabase configurado (acima), os números ficam guardados de forma permanente.**

## Modo Oficina (pesquisa do PET)

Mede o objetivo 6 do plano de trabalho: **retenção de aprendizado (teste antes × depois)** e **usabilidade (SUS)**.

> ⚖️ **Comitê de Ética:** para usar o teste e o SUS como dados de pesquisa, o projeto precisa ser aprovado pelo CEP **antes** da coleta. O passo a passo, o termo de consentimento para imprimir e a descrição dos dados estão em [`docs/etica`](etica/LEIA-ME.md). No app, antes do primeiro teste, a pessoa confirma que aceitou participar; quem não quiser segue na oficina sem o teste.

**Antes da oficina**
1. Cadastre um código para a oficina no Supabase (**SQL Editor**):
   ```sql
   insert into oficinas (codigo, descricao) values ('CRAS-NOVA-2027', 'CRAS Nova República, 12/08/2027');
   ```
   Use letras maiúsculas, números e hífen (3 a 20 caracteres). Um código difícil de adivinhar evita respostas de fora. Para encerrar: `update oficinas set ativa = false where codigo = '...';`
   *(Sem Supabase, os códigos vêm da variável `CODIGOS_OFICINA`, separados por vírgula.)*
2. Imprima um **cartão para cada participante**, com o código, um **número** (1, 2, 3...) e um QR que já abre o Modo Oficina com o código **e o número** preenchidos. **Não anote nomes** junto com os números.
   ```bash
   pip install -r ferramentas/requirements.txt
   python ferramentas/gerar_cartoes.py --oficina CRAS-NOVA-2027 --quantidade 25
   ```
   Sai `cartoes-CRAS-NOVA-2027.html`: abra no navegador e imprima em A4 (8 cartões por folha, com linhas para recortar). Para mais cartões depois, use `--inicio 26`.
3. Opcional: um QR code único da oficina (sem número), para o projetor ou o WhatsApp:
   ```bash
   pip install -r ferramentas/requirements.txt
   python ferramentas/gerar_qr.py --oficina CRAS-NOVA-2027
   ```
   Saem `qr-oficina-CRAS-NOVA-2027.svg` (para imprimir) e `.png` (para slides ou WhatsApp). O QR só do app fica na tela "Como instalar", com o botão de tela cheia para o projetor.

4. **Servidor acordado.** No plano gratuito do Render, o servidor "dorme" depois de ~15 minutos parado, e o primeiro acesso leva até 1 minuto. Para a oficina não começar com 20 pessoas esperando:
   - Anote a oficina em [`dados/agenda-oficinas.json`](../dados/agenda-oficinas.json), só com data e horário (**sem local nem nomes**: o repositório é público):
     ```json
     { "oficinas": [ { "data": "2027-03-15", "inicio": "14:00", "fim": "17:00" } ] }
     ```
     No dia, a partir de 45 minutos antes do início, o GitHub toca no servidor a cada 4 minutos até o fim.
   - **No dia, uns 20 minutos antes, toque também no botão** (o GitHub às vezes atrasa os agendamentos): aba **Actions** → **Manter servidor acordado** → **Run workflow** → escolha as horas → **Run workflow**. Em ~1 minuto aparece a execução em andamento; tocando nela, dá para ver cada toque e o tempo de resposta.
   - Na hora, abra o app no seu celular e faça uma análise de teste no Detetive: se responder rápido, está tudo pronto.

📋 **Roteiro do mediador:** [`mediador.html`](https://erik-breno.github.io/escudo-digital-60/mediador.html) traz o passo a passo da oficina (cerca de 1h50), com o tempo de cada parte, o que falar, a lista do que levar e o que fazer se algo der errado. Tem botão para imprimir.

**Na oficina**
1. No início, cada pessoa aponta a câmera para o QR do seu cartão (ou toca em **"Participo de uma oficina do PET"** e digita o código e o número) → **Teste ANTES da oficina** (8 mensagens: é golpe, é seguro ou não sei). O teste **não mostra a resposta certa**. Nas mensagens com link, a pessoa também pode tocar no link: isso vale como resposta `link` (conta como erro) e entra na **taxa de cliques em links falsos** do relatório.
2. Oficina normal com o Simulador, o Detetive e a Emergência.
3. No fim: mesmo código e número → **Teste DEPOIS da oficina** → o app mostra quantas acertou e compara com o início → **questionário SUS** (10 perguntas, uma por tela, com leitura em voz alta).

Se o wi-fi cair, as respostas ficam guardadas no celular e são enviadas sozinhas quando a internet voltar. Vale a **primeira** resposta de cada pergunta.

**Depois: relatório** (mesma senha `STATS_TOKEN` do relatório de uso)

| Endereço (acrescente `&token=SUA_SENHA`) | Conteúdo |
|---|---|
| `/oficina/relatorio?` | resumo: médias antes e depois, ganho médio, média SUS, taxa de cliques em links falsos antes e depois, acerto por pergunta |
| `/oficina/relatorio?formato=csv` | planilha: uma linha por participante (antes, depois, toques em links, ganho, SUS) |
| `/oficina/relatorio?formato=respostas` | dados brutos: cada resposta do teste |
| `/oficina/relatorio?formato=sus` | dados brutos: as 10 notas do SUS de cada pessoa |

Acrescente `&oficina=CRAS-NOVA-2027` para ver uma oficina só. As médias consideram só quem respondeu o teste **completo**; o ganho, só quem fez **os dois** testes.

> 📚 **Para o relatório e os artigos:** as perguntas do teste e a redação do SUS estão em [`dados/oficina.json`](../dados/oficina.json). O SUS foi escrito em linguagem simples para o público 60+; confiram com o orientador e citem a versão original (Brooke, 1996) e a versão brasileira validada (Lourenço, Carmona e Lopes, 2022), com as referências completas em [docs/etica/LEIA-ME.md](etica/LEIA-ME.md). Num item do teste, o campo `link` indica o endereço da mensagem que vira link tocável (escrito igual ao da `mensagem`). **Não mudem as perguntas no meio da coleta**: os resultados antes × depois deixam de ser comparáveis.

## Precisão do Detetive

A pasta [`backend/avaliacao`](../backend/avaliacao/LEIA-ME.md) mede quantas vezes o Detetive acerta. O programa passa um conjunto de mensagens já classificadas (golpe ou não) pelo mesmo caminho do app e calcula a acurácia, a sensibilidade, a especificidade e a precisão, com intervalo de confiança:

```bash
cd backend
python avaliacao/avaliar_detetive.py
```

As instruções da IA levam exemplos já classificados (few-shot), que ficam em [`backend/exemplos_prompt.json`](../backend/exemplos_prompt.json). Para medir se eles ajudam, rode a medição com `--sem-exemplos` e sem essa opção, e compare.

As 40 mensagens do repositório foram escritas pela equipe. Antes de publicar números, acrescente mensagens reais anonimizadas (veja o LEIA-ME da pasta).

### No uso real: "A análise estava certa?"

No fim de cada análise, o app pergunta **"A análise estava certa?"** (👍 sim / 👎 não). O servidor conta só a resposta e o nível de risco da análise, por dia: nada da mensagem nem de quem respondeu. O [painel do PET](https://erik-breno.github.io/escudo-digital-60/painel/) mostra, na seção **Precisão do Detetive no uso real**:

| Número | O que é |
|---|---|
| **Concordância** | das pessoas que responderam, quantas disseram "sim". Vem com o **intervalo de confiança de 95%** (método de Wilson, o mesmo da medição com as mensagens classificadas) |
| **Taxa de resposta** | quantas análises receberam resposta. Se for baixa, quem respondeu pode não representar todos |
| **Risco baixo, mas discordaram** | a pessoa achou que era golpe e o Detetive disse risco baixo: **possíveis golpes que passaram**, o erro mais grave para o público 60+ |
| **Risco alto, mas discordaram** | a pessoa achou que não era golpe: possíveis alarmes falsos (ou a pessoa não percebeu o golpe) |

Por nível de risco e mês a mês. A planilha (**Concordância por mês e nível (CSV)**, ou `/estatisticas?formato=concordancia`) traz tudo com os intervalos, pronta para tabelas do relatório.

**Como ler e relatar:**
- **Concordância não é acurácia.** É a opinião de quem usou, e a pessoa também pode se enganar (por exemplo, achar que um golpe era seguro). Ela **complementa** a medição com as mensagens classificadas; não a substitui. No texto, use "concordância dos usuários com a análise", e não "acurácia".
- **Olhe o n.** Com menos de 30 respostas num nível ou num mês, o intervalo fica largo e o número muda muito de um mês para outro. Relate sempre o n e o intervalo junto com a porcentagem.
- **Compare antes e depois de mudar o Detetive** (as regras, as instruções da IA ou os exemplos): o gráfico mês a mês mostra se a opinião de quem usa mudou. Anote a data de cada mudança para poder explicar os meses.
- Se "risco baixo, mas discordaram" subir, vale juntar exemplos desse tipo de mensagem (anonimizados) e acrescentar ao conjunto de [`backend/avaliacao`](../backend/avaliacao/LEIA-ME.md).

