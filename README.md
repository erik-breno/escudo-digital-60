# 🛡️ Escudo Digital 60+

> PWA gratuita que ajuda pessoas idosas a reconhecer e evitar golpes no celular.
> Projeto do **PET-IEG / UFOPA** (Santarém, PA).

**[▶️ Acessar a demo](https://erik-breno.github.io/escudo-digital-60/)**

## O problema

Golpes por WhatsApp e SMS atingem com frequência o público 60+, que muitas vezes tem pouca familiaridade com tecnologia. O Escudo Digital oferece um lugar seguro para treinar e uma forma rápida de tirar dúvidas sobre mensagens suspeitas.

## Funcionalidades

- **Simulador de golpes:** 16 cenários baseados em golpes reais de WhatsApp, SMS e ligações, com feedback e sinais de alerta. Cinco são golpes comuns no Pará (Bolsa Família, conta de luz, IPVA, falso advogado e vaga de emprego falsa) e aparecem com a etiqueta "📍 Golpe comum no Pará". Os links das mensagens falsas aparecem sublinhados, como no WhatsApp: quem toca neles "cai no golpe" e vê a explicação (o app conta quantos tocaram, para a taxa de cliques do plano de trabalho).
- **Conquistas:** cada golpe reconhecido vale um selo; os selos levam aos níveis Iniciante 🌱, Atento 👀, Protetor 🛡️ e Guardião Digital 🏆. Ao terminar o treino, a pessoa gera um **certificado** (imagem feita no próprio celular, com o nome opcional, que não sai do aparelho) para salvar ou compartilhar.
- **Golpes por ligação:** dois cenários são ligações: a falsa central de segurança do banco e o "neto" com a voz imitada por inteligência artificial (voz clonada). A tela mostra a chamada recebida e o botão "📞 Atender e ouvir a ligação", que toca a fala do golpista numa voz masculina; a fala também aparece escrita, para quem não ouve bem.
- **Golpe da semana:** um aviso na tela inicial com um golpe que está circulando, os sinais de alerta, o que fazer e um exemplo para treinar. A equipe troca o golpe editando `dados/golpe-da-semana.json` (ver `dados/LEIA-ME.md`); o aviso some sozinho depois da data de validade.
- **Treinar só os que errei:** o app guarda quais cenários a pessoa errou (acertou depois, sai da lista). No fim do treino e na tela inicial aparece "🎯 Treinar só os que errei (N)", que repete só esses, com placar próprio. A revisão não muda o placar da rodada nem o ponto onde o treino parou.
- **Detetive de mensagens:** a pessoa cola um texto ou envia um print e a IA avalia o risco.
- **Detetive sem internet:** sem conexão, o próprio celular faz uma conferência básica da mensagem, com as mesmas regras fixas da "segunda opinião" do servidor: pedido de Pix, de código ou senha, de instalar aplicativo, de foto de documento, links (e links que imitam banco ou governo), pressa e "troquei de número". Nada sai do celular. Quando a internet volta, a análise completa com a IA começa sozinha, se a pessoa ainda estiver no Detetive.
- **Mostrar para o contato de confiança:** no resultado, "💬 Mostrar a mensagem para (nome)" abre o WhatsApp do familiar cadastrado com o resultado, o que fazer e a própria mensagem suspeita, com os links desligados (`site[.]com`, para ninguém tocar por engano). Se foi um print, o botão "📷 Mandar o print" envia a foto já com a tarja (nos celulares que compartilham arquivos). Sem contato cadastrado, o app oferece cadastrar alguém e volta ao resultado depois de salvar.
- **Tarja nos prints:** antes de enviar, a pessoa passa o dedo sobre o nome, o CPF, o saldo e a conta e cobre com uma tarja preta. A tarja é gravada na própria imagem: só a foto coberta vai para a IA, e a original não sai do celular. O texto continua sendo mascarado automaticamente no servidor; no print, quem cobre é a própria pessoa (o app não lê o texto da imagem).
- **Proteção de dados (LGPD):** CPF, CNPJ, telefone, e-mail, números de conta, chaves Pix (inclusive aleatórias e "Pix copia e cola") e nomes de pessoas em situações comuns ("meu nome é...", "Sr./Dona...", "Favorecido:") são mascarados no backend antes de chegar à IA. Nomes soltos, sem essas pistas, não são reconhecidos (ver `backend/privacidade.py`).
- **Leitura em voz alta:** voz neural em português para quem tem dificuldade de leitura.
- **Acessibilidade:** alto contraste e ajuste do tamanho da fonte.
- **Emergência:** telefones oficiais gratuitos para denúncia e ajuda.
- **PWA:** instalável no celular, com service worker. Se o app estiver aberto quando sai uma versão nova, aparece o aviso "🆕 Há uma versão nova do app" com o botão "Atualizar agora". A tela **"Como instalar"** mostra o passo a passo para Android e iPhone, tem um botão "Instalar agora" quando o navegador permite e um **QR code** em tela cheia para projetar na oficina.
- **"A análise estava certa?":** a pessoa avalia o resultado do Detetive; se disser que errou, recebe uma orientação de segurança.
- **Contagem anônima de uso:** números para o relatório do PET, sem guardar mensagens nem quem usou.
- **Modo Oficina:** teste antes e depois da oficina (sem nome, só um número) e questionário SUS, com relatório para a pesquisa.

## Arquitetura

```
Frontend (GitHub Pages)            Backend (Render)
index.html + sw.js   ── HTTPS ──▶  FastAPI
                                    ├─ /analisar  → sanitiza dados → Gemini (texto + imagem)
                                    ├─ /falar     → edge-tts (voz neural, streaming)
                                    ├─ /evento    → contagem anônima de uso
                                    └─ /oficina/* → teste antes/depois e SUS
                                          │
                                          ▼
                                    Supabase (PostgreSQL): contagem de uso e dados das oficinas
```

### Arquivos do app

```
index.html            telas do app (só HTML)
css/estilo.css        aparência (cores, letras, modo escuro, alto contraste)
js/versao.js          número da versão do app (troque a cada publicação)
js/base.js            configuração, dados salvos no celular, cenários, contagem de uso
js/voz.js             letra, contraste e leitura em voz alta
js/navegacao.js       troca de telas e início do app
js/simulador.js       simulador de golpes
js/golpe-semana.js    aviso "Golpe da semana" da tela inicial
js/conquistas.js      selos, níveis e certificado do simulador
js/contato.js         contato de confiança
js/alerta-local.js    conferência básica do Detetive sem internet
js/detetive.js        Detetive de Golpes (texto, print, colar, ditar, resultado)
js/tarja.js           tarja preta para cobrir dados pessoais no print
js/oficina.js         Modo Oficina (teste antes/depois e questionário SUS)
js/instalar.js        tela "Como instalar" e QR code em tela cheia
icons/qr-app.svg      QR code do app (gerado por ferramentas/gerar_qr.py)
dados/cenarios.json   cenários do simulador: veja dados/LEIA-ME.md para editar
dados/golpe-da-semana.json  golpe da semana (a equipe atualiza: veja dados/LEIA-ME.md)
dados/oficina.json    perguntas do teste da oficina e do questionário SUS
sw.js                 funcionamento sem internet (PWA)
```

Ao criar um arquivo novo de CSS, JS ou dados, inclua-o também na lista `ASSETS_TO_CACHE` do `sw.js`. Assim ele continua funcionando sem internet.

A cada publicação que muda o app, troque o número em `js/versao.js` (ex.: `'v27'` → `'v28'`). Ele é usado pela página e pelo `sw.js`: o celular guarda a versão nova e, se o app estiver aberto na versão antiga, aparece o aviso "🆕 Há uma versão nova do app" com o botão "Atualizar agora".

## Tecnologias

- **Frontend:** HTML, CSS, JavaScript puro, Service Worker, Web App Manifest
- **Backend:** Python, FastAPI, Pydantic, Google Gemini API, edge-tts / gTTS

## Como rodar localmente

```bash
git clone https://github.com/erik-breno/escudo-digital-60.git
cd escudo-digital-60/backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
echo "GEMINI_API_KEY=sua_chave_aqui" > .env
uvicorn main:app --reload
```

Depois, abra `index.html` com um servidor estático (por exemplo `python -m http.server` na raiz) e aponte a URL do backend para `http://localhost:8000`.

## Testes automáticos

A cada envio ao GitHub, o **GitHub Actions** roda dois conjuntos de testes (aba *Actions* do repositório):

- **Testes do backend** (`backend/tests`): API, proteção de dados, verificação de links, voz, contagem de uso, Modo Oficina, o arquivo de cenários e as contas da medição de precisão do Detetive.
- **Testes da página** (`tests-frontend`): abrem o app num navegador de verdade (Playwright + Chromium), com o backend simulado. Cobrem as três telas, o contato de confiança, o Modo Oficina, as conquistas e o funcionamento sem internet.
- **Acessibilidade automática** (`tests-frontend/test_acessibilidade.py`): roda o [axe-core](https://github.com/dequelabs/axe-core) em todas as telas, nos temas claro, escuro e alto contraste, conferindo as regras da WCAG 2.2 (níveis A e AA): contraste, nomes de botões e links, rótulos, estrutura. Qualquer problema faz o teste falhar no GitHub. O axe acha cerca de metade dos problemas de acessibilidade; o teste com pessoas idosas continua necessário.

Se um teste da página falhar, o GitHub guarda uma gravação passo a passo (*gravacoes-dos-testes*, na página da execução). Ela abre em [trace.playwright.dev](https://trace.playwright.dev).

Para rodar no computador:

```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest
cd tests-frontend && pip install -r requirements.txt && python -m playwright install chromium && python -m pytest
```

## Atualizações automáticas (Dependabot)

O [Dependabot](https://docs.github.com/pt/code-security/dependabot) do GitHub confere se as bibliotecas usadas pelo projeto têm versões novas e abre **pedidos de atualização** (aba *Pull requests*), configurados em `.github/dependabot.yml`:

| O quê | Quando |
|---|---|
| Servidor (`backend/requirements.txt`) | toda segunda-feira |
| Testes da página (`tests-frontend/requirements.txt`) e ferramentas (`ferramentas/requirements.txt`) | uma vez por mês |
| Ações do GitHub usadas nos testes (`.github/workflows`) | uma vez por mês |

As atualizações pequenas vêm juntas num pedido só; as grandes, que podem mudar o funcionamento, vêm uma por pedido. **Correções de segurança chegam na hora**, fora desse calendário.

**O que fazer com um pedido do Dependabot:**

1. Espere os testes automáticos terminarem (aparecem no próprio pedido).
2. **Tudo verde ✅:** toque em *Merge pull request*. Se for do servidor, o Render publica a versão nova (sozinho, se o *Auto-Deploy* estiver ligado; senão, em *Manual Deploy*). Depois, abra o app e faça uma análise no Detetive para conferir.
3. **Algo vermelho ❌:** não junte. A atualização quebrou alguma coisa; peça ajuda a quem cuida do código ou feche o pedido (o Dependabot oferece de novo na próxima versão).

Os testes do servidor também rodam o `pip-audit`, que falha se alguma biblioteca tiver uma falha de segurança conhecida.

> Para receber as correções de segurança, quem administra o repositório precisa ligar uma vez, em *Settings → Code security*: **Dependabot alerts** e **Dependabot security updates**.

## Relatório de uso (PET)

O servidor conta, **por dia**, quantas vezes cada parte do app foi usada: aberturas, respostas do simulador, análises por nível de risco, avaliações "a análise estava certa?", ligações para os telefones de ajuda, compartilhamentos, toques nos links falsos do simulador, certificados gerados, revisões dos cenários errados, aberturas do golpe da semana, conferências feitas sem internet, avisos de versão nova, prints enviados com ou sem tarja e instalações do app. Não guarda IP, mensagens, prints, horário exato nem nada que identifique a pessoa.

1. No Render, em **Environment**, crie a variável `STATS_TOKEN` com uma senha longa (só a equipe deve saber).
2. Para ver os números: `https://escudo-digital-60.onrender.com/estatisticas?token=SUA_SENHA`
3. Para abrir numa planilha (Excel / Google Planilhas): acrescente `&formato=csv` ao endereço.

Sem a variável `STATS_TOKEN`, o relatório fica desligado (o endereço responde "não encontrado").

> ⚠️ **Sem o Supabase**, a contagem fica num arquivo que o Render gratuito apaga a cada nova publicação. **Com o Supabase configurado (abaixo), os números ficam guardados de forma permanente.**

## Banco de dados (Supabase)

A contagem de uso e os dados das oficinas ficam num banco PostgreSQL gratuito do [Supabase](https://supabase.com).

1. Crie uma conta e um projeto no Supabase (região **South America (São Paulo)**).
2. No painel do projeto, abra **SQL Editor**, cole todo o arquivo [`backend/supabase/schema.sql`](backend/supabase/schema.sql) e clique em **Run**.
3. Em **Project Settings → API Keys**, copie a **chave secreta** (*secret key* `sb_secret_...` ou, nas contas antigas, a *service_role*).
4. No Render, em **Environment**, crie:
   - `SUPABASE_URL`: o endereço do projeto, por exemplo `https://abcdefgh.supabase.co`
   - `SUPABASE_SERVICE_KEY`: a chave secreta do passo 3

> 🔒 A chave secreta dá acesso total ao banco. Ela fica **só no Render**: nunca no `index.html`, no GitHub ou em mensagens. As tabelas têm RLS ligada e nenhuma regra pública, então a chave pública do Supabase não lê nada.

Sem essas duas variáveis, o servidor continua funcionando com arquivos locais (bom para testar no computador).

## Modo Oficina (pesquisa do PET)

Mede o objetivo 6 do plano de trabalho: **retenção de aprendizado (teste antes × depois)** e **usabilidade (SUS)**.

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
   - Anote a oficina em [`dados/agenda-oficinas.json`](dados/agenda-oficinas.json), só com data e horário (**sem local nem nomes**: o repositório é público):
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

> 📚 **Para o relatório e os artigos:** as perguntas do teste e a redação do SUS estão em [`dados/oficina.json`](dados/oficina.json). O SUS foi escrito em linguagem simples para o público 60+; confiram com o orientador e citem a versão em português usada como referência. Num item do teste, o campo `link` indica o endereço da mensagem que vira link tocável (escrito igual ao da `mensagem`). **Não mudem as perguntas no meio da coleta**: os resultados antes × depois deixam de ser comparáveis.

## Precisão do Detetive

A pasta [`backend/avaliacao`](backend/avaliacao/LEIA-ME.md) mede quantas vezes o Detetive acerta. O programa passa um conjunto de mensagens já classificadas (golpe ou não) pelo mesmo caminho do app e calcula a acurácia, a sensibilidade, a especificidade e a precisão, com intervalo de confiança:

```bash
cd backend
python avaliacao/avaliar_detetive.py
```

As instruções da IA levam exemplos já classificados (few-shot), que ficam em [`backend/exemplos_prompt.json`](backend/exemplos_prompt.json). Para medir se eles ajudam, rode a medição com `--sem-exemplos` e sem essa opção, e compare.

As 40 mensagens do repositório foram escritas pela equipe. Antes de publicar números, acrescente mensagens reais anonimizadas (veja o LEIA-ME da pasta).

## Próximos passos

- [x] Restringir o CORS ao domínio do GitHub Pages
- [x] Testes automatizados da função de sanitização de dados

## Licença

Este é um projeto aberto, como prevê o plano de trabalho ("solução tecnológica gratuita, aberta e replicável"):

- **Código** (HTML, CSS, JavaScript, Python): [licença MIT](LICENSE). Pode ser usado, copiado e modificado por qualquer pessoa, inclusive por outros grupos PET, desde que se mantenha o aviso de autoria.
- **Conteúdo educativo** (cenários, teste da oficina, perguntas do SUS, na pasta `dados/`): [CC BY 4.0](dados/LICENCA.md). Pode ser adaptado para oficinas, cartilhas e pesquisas, dando o crédito ao projeto.

## Autor

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · PET-IEG / UFOPA
