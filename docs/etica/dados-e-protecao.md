# Dados da pesquisa e como são protegidos

[← Guia do Comitê de Ética](LEIA-ME.md)

Texto de apoio para as seções do projeto do CEP sobre **riscos**, **confidencialidade**, **armazenamento** e **descarte**. Descreve o que o app e o servidor fazem de fato, conferido no código deste repositório. Se o código mudar, atualizem este texto antes de mandar uma emenda ao CEP.

## O que a pesquisa coleta (Modo Oficina)

| Dado | Onde fica | Identifica a pessoa? |
|---|---|---|
| Código da oficina (ex.: `CRAS-NOVA-2027`) | banco de dados (Supabase) | não; identifica o encontro |
| Número do cartão (1 a 999) | banco de dados | não, sozinho; o nome só aparece no termo em papel, guardado separado |
| Respostas do teste antes e depois: para cada uma das 8 mensagens, "golpe", "seguro", "não sei" ou "tocou no link"; e se acertou | banco de dados | não |
| As 10 notas do questionário SUS (1 a 5) e a pontuação (0 a 100) | banco de dados | não |
| Data e hora em que cada resposta chegou ao servidor | banco de dados | não |

**Não são coletados:** nome, CPF, telefone, endereço, idade, foto, voz, localização ou IP. O app não tem campo para nome no Modo Oficina e avisa "Não escreva seu nome".

**Ligação entre nome e respostas:** a via da equipe do termo (com o nome) **não tem** o número do cartão. Só a via do participante tem o número, e ela fica com a própria pessoa. Assim, a equipe não consegue saber de quem são as respostas, mas a pessoa consegue pedir a retirada delas dizendo o código e o número.

**Antes de enviar qualquer resposta**, o app pergunta "A equipe leu para você o termo de participação, e você aceitou participar?". Quem toca em "Não quero participar" segue na oficina sem o teste, e nada é enviado.

## Outros dados que o app trata (fora da pesquisa)

| Parte do app | O que acontece |
|---|---|
| **Contagem de uso** | o servidor conta, por dia, quantas vezes cada parte foi usada (ex.: "análise com risco alto", "resposta certa no simulador"). Só números; não guarda quem usou |
| **"A análise estava certa?"** | conta "sim" ou "não" e o nível de risco da análise, por dia. Usado na medida de concordância (ver o guia da equipe) |
| **Detetive de Golpes (texto)** | o app esconde CPF, CNPJ, telefone, e-mail, contas, chaves Pix e nomes em situações comuns ("meu nome é...", "Dona Maria") e envia o texto à IA Gemini, do **Google**. O servidor do Escudo **não guarda** a mensagem. Limite: nomes soltos no meio do texto, sem essas pistas, não são reconhecidos |
| **Detetive de Golpes (print)** | a própria pessoa cobre os dados com uma tarja preta, no celular; só a imagem com as tarjas vai ao Gemini. O servidor não guarda a imagem |
| **Leitura em voz alta** | os textos do app (cenários, perguntas, resultados) são transformados em áudio por um serviço de voz da **Microsoft** (ou do Google, se o primeiro falhar) |
| **Botão "Falar"** (ditar a mensagem) | a voz vira texto pelo serviço do próprio navegador (no Android, do Google) |
| **Contato de confiança** | nome e telefone ficam **só no celular** da pessoa; não vão ao servidor |
| **Progresso, conquistas, certificado** | ficam só no celular |

**Para a oficina:** o roteiro do mediador orienta usar no Detetive as mensagens de exemplo do app, sem pedir que ninguém mostre conversas pessoais. Se a chave do Gemini for do plano gratuito, os termos do Google permitem que o conteúdo enviado seja usado para melhorar os produtos deles (inclusive com leitura por pessoas). Confiram os termos atuais antes de submeter e descrevam isso no projeto.

**Registros técnicos:** o servidor usa o IP só na memória, por até 1 hora, para limitar abusos (não grava em arquivo nem no banco). Os registros de acesso dos provedores (Render, que roda o servidor; GitHub Pages, que publica o app) podem conter o IP e o horário de cada pedido, mas não o conteúdo. No servidor, a parte do endereço depois do `?` é ocultada desses registros.

## Onde os dados ficam e quem acessa

- **Banco de dados:** Supabase (PostgreSQL), num projeto criado na região de São Paulo (como manda o guia da equipe; confiram em Project Settings). Todas as tabelas têm segurança por linha (RLS) ligada e nenhuma regra pública: só o servidor do Escudo, com a chave secreta, lê e grava. A chave fica só nas configurações do Render.
- **Relatórios:** o painel do PET e os endereços de relatório só abrem com a senha da equipe (`STATS_TOKEN`). Senha errada responde como "página não encontrada".
- **Conexões:** sempre criptografadas (HTTPS).
- **Quem acessa:** o pesquisador responsável e os membros da equipe com a senha. Listar os nomes no projeto do CEP.

## Guarda e descarte

- **Termos em papel (vias da equipe):** envelope fechado, num armário com chave da UFOPA, por **5 anos** após o fim da pesquisa; depois, destruídos (picotados). Confirmem o prazo com o CEP.
- **Respostas no banco:** exportadas em planilha (CSV) para a análise e guardadas pelo mesmo prazo, em pasta da equipe com acesso restrito. Ao fim do prazo, apagadas do banco e das cópias.
- **Retirada a pedido:** com o código e o número do cartão, o pesquisador apaga as respostas da pessoa (comandos no [guia do CEP](LEIA-ME.md#se-alguém-quiser-retirar-as-respostas)).

## Riscos e como são reduzidos

| Risco | Como é reduzido |
|---|---|
| Cansaço, vergonha de errar | teste curto (8 mensagens), sem nota, com "não sei"; pausa a qualquer momento; o mediador não corrige no teste e reforça que errar faz parte |
| Lembrar de um golpe sofrido | a equipe acolhe sem julgar e mostra a tela de Emergência (banco, provas, boletim de ocorrência); a pessoa pode parar |
| Identificação pelas respostas | sem nome no app; nome só no papel, separado do número; resultados publicados só em conjunto |
| Vazamento do banco | banco sem dados que identifiquem; acesso só com a chave secreta e a senha da equipe |
| Dados pessoais enviados ao Google no Detetive | uso de mensagens de exemplo na oficina; ocultação automática de dados no texto; tarja nos prints |
| Pessoas que não leem ou têm baixa visão | termo lido em voz alta; assinatura por digital com testemunha; o app lê as perguntas em voz alta |
