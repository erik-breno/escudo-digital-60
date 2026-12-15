"""Testes da página (frontend) com Playwright: abrem o app num navegador de verdade.

O backend é SIMULADO dentro do navegador (page.route): os testes não usam o
Render nem o Gemini, rodam rápido e sempre dão o mesmo resultado.

Rodar no computador (na pasta tests-frontend):
    pip install -r requirements.txt
    python -m playwright install chromium
    python -m pytest
"""

import functools
import json
import threading
from datetime import date, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import expect

# Computadores do GitHub Actions são mais lentos: espera até 10 s por cada tela
expect.set_options(timeout=10_000)

RAIZ = Path(__file__).resolve().parent.parent
API = "https://escudo-digital-60.onrender.com"
CENARIOS = json.loads((RAIZ / "dados" / "cenarios.json").read_text(encoding="utf-8"))
OFICINA = json.loads((RAIZ / "dados" / "oficina.json").read_text(encoding="utf-8"))

RESPOSTA_ALTO = {
    "nivel_risco": "ALTO",
    "titulo_alerta": "Golpe do falso banco",
    "sinais_alerta": ["Link que imita o banco", "Pedido de senha"],
    "acao_recomendada": "Não clique no link e ligue para o seu banco.",
    "texto_para_audio": "Cuidado, essa mensagem é golpe.",
    "links_verificados": [
        {
            "url": "http://bb-seguranca.xyz/login",
            "dominio": "bb-seguranca.xyz",
            "situacao": "imitacao",
            "explicacao": "Usa o nome do Banco do Brasil, mas não é o site oficial.",
        }
    ],
    "verificacao_extra": False,
}


# ---------------------------------------------------------------------------
# Servidor da página (como o GitHub Pages, mas no próprio computador)
# ---------------------------------------------------------------------------
class _SemLog(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class _ServidorDeTeste(ThreadingHTTPServer):
    # O padrão do Python é uma fila de só 5 conexões. Na primeira abertura o
    # navegador pede ~10 arquivos de uma vez e, no Windows, alguns eram
    # recusados (o app abria sem o simulador.js, por exemplo).
    request_queue_size = 128
    daemon_threads = True


@pytest.fixture(scope="session")
def site():
    handler = functools.partial(_SemLog, directory=str(RAIZ))
    servidor = _ServidorDeTeste(("127.0.0.1", 0), handler)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()


@pytest.fixture
def browser_context_args(browser_context_args):
    # Celular comum; service worker desligado para o backend simulado funcionar
    # (o teste de "sem internet" abre um navegador próprio com ele ligado)
    return {
        **browser_context_args,
        "viewport": {"width": 412, "height": 900},
        "locale": "pt-BR",
        "service_workers": "block",
    }


# ---------------------------------------------------------------------------
# Backend simulado
# ---------------------------------------------------------------------------
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, POST",
    "Access-Control-Allow-Headers": "Content-Type",
}


class ApiFalsa:
    def __init__(self):
        self.analisar_status = 200
        self.analisar_resposta = dict(RESPOSTA_ALTO)
        self.pedidos = []  # (caminho, corpo em dict ou None)
        self.codigos_oficina = {"TESTE-1"}
        self.oficina_status = 200  # troque para 503 para simular o servidor fora do ar
        # Aviso "Golpe da semana": nenhum por padrão, para os testes não dependerem
        # da data de hoje (use golpe_de_teste() para ligar)
        self.golpe_da_semana = None

    def atender_golpe(self, route):
        if self.golpe_da_semana is None:
            return route.fulfill(status=404, body="")
        return route.fulfill(status=200, json=self.golpe_da_semana)

    def corpos(self, caminho):
        return [corpo for c, corpo in self.pedidos if c == caminho]

    def eventos(self):
        return [(c["evento"], c.get("detalhe")) for c in self.corpos("/evento")]

    def atender(self, route):
        req = route.request
        caminho = req.url[len(API):].split("?")[0] or "/"
        if req.method == "OPTIONS":
            return route.fulfill(status=204, headers=CORS)
        corpo = None
        if req.post_data:
            try:
                corpo = json.loads(req.post_data)
            except ValueError:
                corpo = req.post_data
        self.pedidos.append((caminho, corpo))

        if caminho == "/":
            return route.fulfill(status=200, json={"status": "online"}, headers=CORS)
        if caminho == "/analisar":
            if self.analisar_status != 200:
                return route.fulfill(status=self.analisar_status, json={"detail": "erro simulado"}, headers=CORS)
            return route.fulfill(status=200, json=self.analisar_resposta, headers=CORS)
        if caminho == "/evento":
            return route.fulfill(status=204, headers=CORS)
        if caminho.startswith("/oficina/") and self.oficina_status != 200:
            return route.fulfill(status=self.oficina_status, json={"detail": "fora do ar"}, headers=CORS)
        if caminho == "/oficina/entrar":
            codigo = corpo["oficina"].strip().upper()
            if codigo not in self.codigos_oficina:
                return route.fulfill(status=404, json={"detail": "não encontrado"}, headers=CORS)
            return route.fulfill(status=200, json={"oficina": codigo, "itens": len(OFICINA["teste"])}, headers=CORS)
        if caminho == "/oficina/resposta":
            return route.fulfill(status=204, headers=CORS)
        if caminho == "/oficina/sus":
            return route.fulfill(status=200, json={"pontuacao": 50.0}, headers=CORS)
        if caminho == "/falar/preparar":
            return route.fulfill(status=200, json={"id": "0" * 32}, headers=CORS)
        # Áudio: responde "não encontrado" e o app usa a voz do próprio navegador
        return route.fulfill(status=404, json={"detail": "sem áudio nos testes"}, headers=CORS)


# Não deixa abrir o discador do celular nos testes (o clique continua sendo contado)
SEM_DISCADOR = """
document.addEventListener('click', (e) => {
  if (e.target.closest && e.target.closest('a[href^="tel:"], a[target="_blank"]')) e.preventDefault();
}, true);
"""


def golpe_de_teste(**mudancas):
    """Golpe da semana no ar hoje (publicado ontem, vale por mais 7 dias)."""
    hoje = date.today()
    golpe = {
        "id": "teste-encomenda",
        "titulo": "Falsa entrega de encomenda",
        "resumo": "Chegam mensagens dizendo que a sua encomenda está parada e pedindo uma taxa.",
        "sinais": ["Taxa pequena e com pressa.", "Link que não é dos Correios."],
        "oQueFazer": "Não toque no link. Confira no aplicativo da loja.",
        "cenario": "encomenda-taxa",
        "publicadoEm": (hoje - timedelta(days=1)).isoformat(),
        "validoAte": (hoje + timedelta(days=7)).isoformat(),
    }
    golpe.update(mudancas)
    return golpe


@pytest.fixture
def api():
    return ApiFalsa()


def preparar_pagina(page, api):
    """Liga o backend simulado, bloqueia a internet de fora e junta erros de JavaScript."""
    erros = []
    page.on("pageerror", lambda exc: erros.append(str(exc)))
    page.route(f"{API}/**", api.atender)
    page.route("**/dados/golpe-da-semana.json", api.atender_golpe)
    page.route("https://fonts.googleapis.com/**", lambda r: r.abort())
    page.route("https://fonts.gstatic.com/**", lambda r: r.abort())
    page.add_init_script(SEM_DISCADOR)
    return erros


@pytest.fixture
def app(page, site, api):
    """Página do app aberta na tela inicial, com os cenários já carregados."""
    erros = preparar_pagina(page, api)
    page.goto(f"{site}/index.html")
    page.wait_for_function("scenarios.length > 0")
    yield page
    assert erros == [], f"Erro de JavaScript na página: {erros}"
