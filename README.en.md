# 🛡️ Escudo Digital 60+

[![Backend tests](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-backend.yml/badge.svg)](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-backend.yml)
[![Page tests](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-frontend.yml/badge.svg)](https://github.com/erik-breno/escudo-digital-60/actions/workflows/testes-frontend.yml)
[![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![PWA](https://img.shields.io/badge/PWA-works%20offline-5A0FC8?logo=pwa&logoColor=white)](https://erik-breno.github.io/escudo-digital-60/)

🇧🇷 [Leia em português](README.md)

> A free Progressive Web App that helps older adults recognize and avoid phone scams.
> Built at **PET-IEG / UFOPA** (Federal University of Western Pará, Santarém, Brazil) and used in hands-on workshops with people aged 60+.

**[▶️ Open the app](https://erik-breno.github.io/escudo-digital-60/)** (the interface is in Brazilian Portuguese)

![Escudo Digital 60+ screens: home, scam simulator and message detective](docs/img/escudo-telas.jpg)

## At a glance

- **Scam simulator** with 16 real-world scams (WhatsApp, SMS and phone calls with AI-cloned voices), badges and a certificate.
- **Message detective:** paste a message or upload a screenshot and the AI (Gemini) rates the risk. Personal data is masked before anything is sent.
- **Works offline**, with large text, high contrast and read-aloud.
- **Workshop mode** for research: before-and-after test and the System Usability Scale (SUS).

## Technical highlights

- **Privacy by design (Brazil's LGPD):** the backend masks taxpayer IDs, phone numbers, emails, bank accounts, Pix keys and names before calling the AI. On screenshots, users cover their data with a redaction bar that is burned into the image.
- **Multimodal AI with measured accuracy:** few-shot prompts with labeled examples, plus a script that reports accuracy, sensitivity and specificity with confidence intervals.
- **Offline-first:** a service worker caches the app, a basic version of the detective runs on the phone, and answers are queued until the connection comes back.
- **Automated tests on GitHub Actions:** pytest for the backend and Playwright end-to-end tests, including accessibility checks (axe-core, WCAG 2.2 A/AA) in light, dark and high-contrast themes.
- **Ongoing maintenance:** Dependabot and `pip-audit` for dependencies; Supabase (PostgreSQL with row-level security) for anonymous usage and research data.

## The problem

WhatsApp and SMS scams often target people over 60, many of whom have little experience with technology. Escudo Digital gives them a safe place to practice and a quick way to check suspicious messages.

## Features

| Area | What it does |
|---|---|
| 🎮 Simulator | 16 scenarios (5 specific to the state of Pará), clickable fake links, badges, levels and a certificate; "practice only the ones I got wrong" |
| 📞 Phone scams | Fake bank call center and a "grandson" with an AI-cloned voice, with audio and transcript |
| 🔎 Detective | AI analysis of text or screenshots, redaction bar, a basic offline version and a "send to a trusted contact" button |
| 📢 Scam of the week | Alert on the home screen, edited by the team in `dados/golpe-da-semana.json` |
| ♿ Accessibility | Adjustable text size, high contrast, dark mode and read-aloud |
| 🆘 Emergency | Official toll-free numbers to report scams and get help |
| 📊 Research | Anonymous usage counts and workshop mode (before/after test and SUS) |

## Architecture

```
Frontend (GitHub Pages)            Backend (Render)
index.html + sw.js   ── HTTPS ──▶  FastAPI
                                    ├─ /analisar  → masks personal data → Gemini (text + image)
                                    ├─ /falar     → edge-tts (neural voice, streaming)
                                    ├─ /evento    → anonymous usage count
                                    └─ /oficina/* → before/after test and SUS
                                          │
                                          ▼
                                    Supabase (PostgreSQL): usage counts and workshop data
```

## Tech stack

- **Frontend:** HTML, CSS, vanilla JavaScript, Service Worker, Web App Manifest
- **Backend:** Python, FastAPI, Pydantic, Google Gemini API, edge-tts / gTTS
- **Testing:** pytest, Playwright, axe-core
- **Data and infrastructure:** Supabase (PostgreSQL), GitHub Pages, Render, GitHub Actions, Dependabot

## Running locally

```bash
git clone https://github.com/erik-breno/escudo-digital-60.git
cd escudo-digital-60/backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
echo "GEMINI_API_KEY=your_key_here" > .env
uvicorn main:app --reload
```

Then serve `index.html` with a static server (for example `python -m http.server` from the project root) and point the backend URL to `http://localhost:8000`.

Tests:

```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest
cd tests-frontend && pip install -r requirements.txt && python -m playwright install chromium && python -m pytest
```

> The backend runs on Render's free plan: after a period of inactivity, the first analysis can take up to a minute.

## License

This is an open project, as its work plan calls for a "free, open and replicable technology solution":

- **Code** (HTML, CSS, JavaScript, Python): [MIT License](LICENSE).
- **Educational content** (scenarios, workshop test, SUS questions in `dados/`): [CC BY 4.0](dados/LICENCA.md).

## Author

**Erik Breno** · [LinkedIn](https://www.linkedin.com/in/erik-breno) · PET-IEG / UFOPA
