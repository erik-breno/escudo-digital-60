# 🛡️ Escudo Digital 60+

[![Testes do backend](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-backend.yml/badge.svg)](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-backend.yml)
[![Testes da página](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-frontend.yml/badge.svg)](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-frontend.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)
[![PWA](https://img.shields.io/badge/PWA-funciona%20offline-5A0FC8?logo=pwa&logoColor=white)](https://erik-breno.github.io/escudo-digital-60/)

🇺🇸 [Read in English](README.en.md)

> PWA gratuita que ajuda pessoas idosas a reconhecer e evitar golpes no celular.
> Projeto do **PET-IEG / UFOPA** (Santarém, PA), usado em oficinas com o público 60+.

**[▶️ Abrir o app](https://erik-breno.github.io/escudo-digital-60/)**

![Telas do Escudo Digital 60+: início, simulador de golpes e detetive de mensagens](docs/img/escudo-telas.jpg)

## Em resumo

- **Simulador** com 16 golpes reais (WhatsApp, SMS e ligações com voz clonada), selos e certificado.
- **Detetive de mensagens:** a pessoa cola um texto ou envia um print e a IA (Gemini) avalia o risco, com dados pessoais mascarados antes do envio.
- **Funciona sem internet**, com letra grande, alto contraste e leitura em voz alta.
- **Modo Oficina** para a pesquisa do PET: teste antes × depois e questionário de usabilidade (SUS).

## Destaques técnicos

- **Privacidade (LGPD):** o backend mascara CPF, CNPJ, telefone, e-mail, contas, chaves Pix e nomes antes de chamar a IA; nos prints, a própria pessoa cobre os dados com uma tarja que é gravada na imagem.
- **IA multimodal com avaliação de precisão:** prompts com exemplos classificados (few-shot) e um script que mede acurácia, sensibilidade e especificidade com intervalo de confiança.
- **Offline-first:** service worker com cache dos recursos, conferência básica do Detetive no próprio celular e fila de envio das respostas quando a internet volta.
- **Testes automatizados no GitHub Actions:** pytest no backend e testes de ponta a ponta com Playwright, incluindo verificação de acessibilidade (axe-core, WCAG 2.2 A/AA) nos temas claro, escuro e alto contraste.
- **Manutenção contínua:** Dependabot e `pip-audit` para dependências; Supabase (PostgreSQL com RLS) para dados anônimos de uso e da pesquisa.

## O problema

Golpes por WhatsApp e SMS atingem com frequência o público 60+, que muitas vezes tem pouca familiaridade com tecnologia. O Escudo Digital oferece um lugar seguro para treinar e uma forma rápida de tirar dúvidas sobre mensagens suspeitas.

## Funcionalidades

| Área | O que faz |
|---|---|
| 🎮 Simulador | 16 cenários (5 típicos do Pará), links falsos clicáveis, selos, níveis e certificado; "Treinar só os que errei" |
| 📞 Golpes por ligação | Central falsa do banco e "neto" com voz clonada por IA, com áudio e transcrição |
| 🔎 Detetive | Análise de texto ou print com IA, tarja nos prints, versão básica sem internet e envio ao contato de confiança |
| 📢 Golpe da semana | Aviso na tela inicial, editável pela equipe em `dados/golpe-da-semana.json` |
| ♿ Acessibilidade | Letra ajustável, alto contraste, modo escuro e leitura em voz alta |
| 🆘 Emergência | Telefones oficiais gratuitos para denúncia e ajuda |
| 📊 Pesquisa | Contagem anônima de uso e Modo Oficina (teste antes × depois e SUS) |

Descrição completa de cada recurso: [docs/funcionalidades.md](docs/funcionalidades.md).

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

## Tecnologias

- **Frontend:** HTML, CSS, JavaScript puro, Service Worker, Web App Manifest
- **Backend:** Python, FastAPI, Pydantic, Google Gemini API, edge-tts / gTTS
- **Testes:** pytest, Playwright, axe-core
- **Dados e infraestrutura:** Supabase (PostgreSQL), GitHub Pages, Render, GitHub Actions, Dependabot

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

Testes:

```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest
cd tests-frontend && pip install -r requirements.txt && python -m playwright install chromium && python -m pytest
```

> O servidor usa o plano gratuito do Render: depois de um tempo parado, a primeira análise pode levar até 1 minuto.

## Documentação da equipe

- [Guia de desenvolvimento](docs/desenvolvimento.md): arquivos do app, versão do PWA, testes e Dependabot.
- [Guia da equipe](docs/operacao.md): Supabase, relatório de uso, Modo Oficina e precisão do Detetive.
- [Comitê de Ética e termo de consentimento](docs/etica/LEIA-ME.md): o que levar ao CEP, o termo para imprimir e como os dados da pesquisa são protegidos.
- [Roteiro do mediador](https://erik-breno.github.io/escudo-digital-60/mediador.html) para as oficinas.
- [Painel do PET](https://erik-breno.github.io/escudo-digital-60/painel/): gráficos de uso, antes × depois, SUS e cliques em links (com senha), prontos para relatórios e slides.

## Licença

Este é um projeto aberto, como prevê o plano de trabalho ("solução tecnológica gratuita, aberta e replicável"):

- **Código** (HTML, CSS, JavaScript, Python): [licença MIT](LICENSE). Pode ser usado, copiado e modificado por qualquer pessoa, inclusive por outros grupos PET, desde que se mantenha o aviso de autoria.
- **Conteúdo educativo** (cenários, teste da oficina, perguntas do SUS, na pasta `dados/`): [CC BY 4.0](dados/LICENCA.md). Pode ser adaptado para oficinas, cartilhas e pesquisas, dando o crédito ao projeto.

## Autor

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · PET-IEG / UFOPA
