# 🛡️ Escudo Digital 60+

> PWA gratuita que ajuda pessoas idosas a reconhecer e evitar golpes no celular.
> Projeto do **PET-IEG / UFOPA** (Santarém, PA).

**[▶️ Acessar a demo](https://erik-breno.github.io/escudo-digital-60/)**

## O problema

Golpes por WhatsApp e SMS atingem com frequência o público 60+, que muitas vezes tem pouca familiaridade com tecnologia. O Escudo Digital oferece um lugar seguro para treinar e uma forma rápida de tirar dúvidas sobre mensagens suspeitas.

## Funcionalidades

- **Simulador de golpes:** cenários baseados em golpes reais de WhatsApp e SMS, com feedback e sinais de alerta.
- **Detetive de mensagens:** a pessoa cola um texto ou envia um print e a IA avalia o risco.
- **Proteção de dados (LGPD):** CPF, telefone, e-mail e números de conta são mascarados no backend antes de chegar à IA.
- **Leitura em voz alta:** voz neural em português para quem tem dificuldade de leitura.
- **Acessibilidade:** alto contraste e ajuste do tamanho da fonte.
- **Emergência:** telefones oficiais gratuitos para denúncia e ajuda.
- **PWA:** instalável no celular, com service worker.
- **"A análise estava certa?":** a pessoa avalia o resultado do Detetive; se disser que errou, recebe uma orientação de segurança.
- **Contagem anônima de uso:** números para o relatório do PET, sem guardar mensagens nem quem usou.

## Arquitetura

```
Frontend (GitHub Pages)            Backend (Render)
index.html + sw.js   ── HTTPS ──▶  FastAPI
                                    ├─ /analisar  → sanitiza dados → Gemini (texto + imagem)
                                    ├─ /falar     → edge-tts (voz neural, streaming)
                                    └─ /evento    → contagem anônima de uso
```

### Arquivos do app

```
index.html            telas do app (só HTML)
css/estilo.css        aparência (cores, letras, modo escuro, alto contraste)
js/base.js            configuração, dados salvos no celular, cenários, contagem de uso
js/voz.js             letra, contraste e leitura em voz alta
js/navegacao.js       troca de telas e início do app
js/simulador.js       simulador de golpes
js/contato.js         contato de confiança
js/detetive.js        Detetive de Golpes (texto, print, colar, ditar, resultado)
dados/cenarios.json   cenários do simulador: veja dados/LEIA-ME.md para editar
sw.js                 funcionamento sem internet (PWA)
```

Ao criar um arquivo novo de CSS, JS ou dados, inclua-o também na lista `ASSETS_TO_CACHE` do `sw.js` e troque o número em `CACHE_NAME`. Assim ele continua funcionando sem internet.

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

- **Testes do backend** (`backend/tests`): API, proteção de dados, verificação de links, voz, contagem de uso e o arquivo de cenários.
- **Testes da página** (`tests-frontend`): abrem o app num navegador de verdade (Playwright + Chromium), com o backend simulado. Cobrem as três telas, a acessibilidade, o contato de confiança e o funcionamento sem internet.

Se um teste da página falhar, o GitHub guarda uma gravação passo a passo (*gravacoes-dos-testes*, na página da execução). Ela abre em [trace.playwright.dev](https://trace.playwright.dev).

Para rodar no computador:

```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest
cd tests-frontend && pip install -r requirements.txt && python -m playwright install chromium && python -m pytest
```

## Relatório de uso (PET)

O servidor conta, **por dia**, quantas vezes cada parte do app foi usada: aberturas, respostas do simulador, análises por nível de risco, avaliações "a análise estava certa?", ligações para os telefones de ajuda e compartilhamentos. Não guarda IP, mensagens, prints, horário exato nem nada que identifique a pessoa.

1. No Render, em **Environment**, crie a variável `STATS_TOKEN` com uma senha longa (só a equipe deve saber).
2. Para ver os números: `https://escudo-digital-60.onrender.com/estatisticas?token=SUA_SENHA`
3. Para abrir numa planilha (Excel / Google Planilhas): acrescente `&formato=csv` ao endereço.

Sem a variável `STATS_TOKEN`, o relatório fica desligado (o endereço responde "não encontrado").

> ⚠️ **Plano gratuito do Render:** o arquivo com a contagem é apagado a cada nova publicação (deploy). **Baixe o CSV antes de publicar uma nova versão** e junte as planilhas no fim do período. O caminho do arquivo pode ser trocado pela variável `STATS_FILE` (por exemplo, para um disco persistente do Render).

## Próximos passos

- [x] Restringir o CORS ao domínio do GitHub Pages
- [x] Testes automatizados da função de sanitização de dados

## Autor

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · PET-IEG / UFOPA
