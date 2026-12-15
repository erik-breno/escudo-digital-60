"""Aviso "Há uma versão nova do app" (service worker ligado).

Usa uma cópia do site numa pasta temporária, para poder "publicar" uma versão
nova (trocar js/versao.js) com o app aberto.
"""

import functools
import re
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
from playwright.sync_api import expect

from conftest import RAIZ, ApiFalsa, preparar_pagina

VERSAO_RE = re.compile(r"const VERSAO_APP = '([^']+)';")


class _SemCache(SimpleHTTPRequestHandler):
    """Como o GitHub Pages logo depois de publicar: sempre o arquivo novo."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


class _Servidor(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


@pytest.fixture
def copia_do_site(tmp_path):
    pasta = tmp_path / "site"
    ignorar = shutil.ignore_patterns(".git", "backend", "tests-frontend", "ferramentas", "__pycache__",
                                     ".github", "*.md")
    shutil.copytree(RAIZ, pasta, ignore=ignorar, copy_function=shutil.copy)
    servidor = _Servidor(("127.0.0.1", 0), functools.partial(_SemCache, directory=str(pasta)))
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield pasta, f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()


def publicar(pasta, versao):
    arquivo = pasta / "js" / "versao.js"
    arquivo.write_text(VERSAO_RE.sub(f"const VERSAO_APP = '{versao}';", arquivo.read_text(encoding="utf-8")),
                       encoding="utf-8")


@pytest.fixture
def pagina(browser):
    contexto = browser.new_context(viewport={"width": 412, "height": 900}, service_workers="allow")
    page = contexto.new_page()
    api = ApiFalsa()
    erros = preparar_pagina(page, api)
    yield page, api
    contexto.close()
    assert erros == []


def _abrir_controlada(page, url):
    page.goto(f"{url}/index.html")
    page.wait_for_function("navigator.serviceWorker.controller !== null", timeout=20_000)


def _procurar_atualizacao(page):
    page.evaluate("navigator.serviceWorker.getRegistration().then((r) => r.update())")


def test_versao_do_arquivo_e_usada_pelo_service_worker():
    versao = VERSAO_RE.search((RAIZ / "js" / "versao.js").read_text(encoding="utf-8"))
    assert versao, "js/versao.js deve ter a linha: const VERSAO_APP = 'v28';"
    sw = (RAIZ / "sw.js").read_text(encoding="utf-8")
    assert "importScripts('./js/versao.js')" in sw
    assert not re.search(r"escudo-digital-v\d", sw), "o número da versão fica só em js/versao.js"


def test_primeira_visita_nao_mostra_aviso(copia_do_site, pagina):
    _, url = copia_do_site
    page, _ = pagina
    _abrir_controlada(page, url)
    page.wait_for_timeout(800)
    expect(page.locator("#versao-banner")).to_be_hidden()


def test_app_aberto_numa_versao_antiga_mostra_aviso(copia_do_site, pagina):
    pasta, url = copia_do_site
    page, api = pagina
    _abrir_controlada(page, url)
    page.reload()
    page.wait_for_function("scenarios.length > 0")

    publicar(pasta, "v-nova-de-teste")
    _procurar_atualizacao(page)
    banner = page.locator("#versao-banner")
    expect(banner).to_be_visible(timeout=20_000)
    expect(banner).to_contain_text("Há uma versão nova do app")

    page.get_by_role("button", name="🔄 Atualizar agora").click()
    page.wait_for_function("typeof VERSAO_APP !== 'undefined' && VERSAO_APP === 'v-nova-de-teste'")
    page.wait_for_timeout(800)
    expect(page.locator("#versao-banner")).to_be_hidden()
    eventos = api.eventos()
    assert ("versao_nova", "aviso") in eventos
    assert ("versao_nova", "atualizou") in eventos


def test_quem_abre_depois_da_publicacao_nao_ve_aviso(copia_do_site, pagina):
    pasta, url = copia_do_site
    page, _ = pagina
    _abrir_controlada(page, url)

    publicar(pasta, "v-nova-de-teste")
    page.reload()  # a página já vem nova (busca primeiro na internet)
    page.wait_for_function("VERSAO_APP === 'v-nova-de-teste'")
    # O service worker novo assume, mas a versão é igual à da página
    page.wait_for_function(
        """() => new Promise((ok) => {
             const canal = new MessageChannel();
             canal.port1.onmessage = (e) => ok(e.data.versao === 'v-nova-de-teste');
             navigator.serviceWorker.controller.postMessage({ tipo: 'versao' }, [canal.port2]);
           })""",
        timeout=20_000,
    )
    page.wait_for_timeout(800)
    expect(page.locator("#versao-banner")).to_be_hidden()
