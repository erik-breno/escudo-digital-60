# 🛡️ Escudo Digital 60+

> PWA gratuita que ajuda pessoas idosas a reconhecer e evitar golpes no celular.
> Projeto do **PET-IEG / UFOPA** (Santarém, PA).

**[▶️ Acessar a demo](https://breno-max-lab.github.io/escudo-digital-60/)**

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

## Arquitetura

```
Frontend (GitHub Pages)            Backend (Render)
index.html + sw.js   ── HTTPS ──▶  FastAPI
                                    ├─ /analisar  → sanitiza dados → Gemini (texto + imagem)
                                    └─ /falar     → edge-tts (voz neural, streaming)
```

## Tecnologias

- **Frontend:** HTML, CSS, JavaScript puro, Service Worker, Web App Manifest
- **Backend:** Python, FastAPI, Pydantic, Google Gemini API, edge-tts / gTTS

## Como rodar localmente

```bash
git clone https://github.com/Breno-max-lab/escudo-digital-60.git
cd escudo-digital-60/backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
echo "GEMINI_API_KEY=sua_chave_aqui" > .env
uvicorn main:app --reload
```

Depois, abra `index.html` com um servidor estático (por exemplo `python -m http.server` na raiz) e aponte a URL do backend para `http://localhost:8000`.

## Próximos passos

- [ ] Restringir o CORS ao domínio do GitHub Pages
- [ ] Testes automatizados da função de sanitização de dados

## Autor

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · PET-IEG / UFOPA
