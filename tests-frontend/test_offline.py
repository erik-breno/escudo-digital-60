"""Funcionamento sem internet (service worker) e arquivos do app."""

import re

from playwright.sync_api import expect

from conftest import RAIZ, ApiFalsa, preparar_pagina


def _lista_do_service_worker():
    sw = (RAIZ / "sw.js").read_text(encoding="utf-8")
    bloco = re.search(r"ASSETS_TO_CACHE\s*=\s*\[(.*?)\]", sw, re.S).group(1)
    return {item.lstrip("./") for item in re.findall(r"'([^']+)'", bloco)} - {""}


# Arquivos de dados que o app não usa (lidos só pelo GitHub Actions)
FORA_DO_APP = {"dados/agenda-oficinas.json"}


def test_arquivos_do_app_estao_na_lista_do_service_worker():
    # Lembrete do README: arquivo novo de CSS/JS/dados precisa entrar no sw.js
    lista = _lista_do_service_worker()
    arquivos = {
        p.relative_to(RAIZ).as_posix()
        for pasta in ("css", "js", "dados")
        for p in (RAIZ / pasta).glob("*")
        if p.suffix in (".css", ".js", ".json")
    } - FORA_DO_APP
    faltando = arquivos - lista
    assert not faltando, f"Inclua no ASSETS_TO_CACHE do sw.js: {sorted(faltando)}"
    inexistentes = {a for a in lista if not (RAIZ / a).exists()}
    assert not inexistentes, f"O sw.js lista arquivos que não existem: {sorted(inexistentes)}"


def test_index_aponta_para_arquivos_que_existem():
    html = (RAIZ / "index.html").read_text(encoding="utf-8")
    locais = re.findall(r'(?:src|href)="\./([^"]+)"', html)
    assert locais, "nenhum arquivo local encontrado no index.html"
    faltando = [a for a in locais if not (RAIZ / a).exists()]
    assert not faltando, f"index.html aponta para arquivos que não existem: {faltando}"


def test_app_funciona_sem_internet(browser, site):
    contexto = browser.new_context(viewport={"width": 412, "height": 900}, service_workers="allow")
    page = contexto.new_page()
    erros = preparar_pagina(page, ApiFalsa())
    try:
        page.goto(f"{site}/index.html")
        page.evaluate("navigator.serviceWorker.ready.then(() => true)")
        # Espera o service worker terminar de guardar os arquivos
        page.wait_for_function(
            """async () => {
                 const nomes = await caches.keys();
                 const nome = nomes.find(n => n.startsWith('escudo-digital-v'));
                 if (!nome) return false;
                 const chaves = await (await caches.open(nome)).keys();
                 return chaves.some(r => r.url.endsWith('/dados/cenarios.json'));
               }"""
        )

        contexto.set_offline(True)
        page.reload()
        page.wait_for_function("typeof scenarios !== 'undefined' && scenarios.length > 0")
        raio = page.evaluate("getComputedStyle(document.querySelector('.card')).borderRadius")
        assert raio not in ("", "0px"), "abriu sem os estilos"
        expect(page.locator("#offline-banner")).to_be_visible()

        page.get_by_role("button", name="1. Simulador de Golpes").click()
        expect(page.locator("#sim-progress")).to_contain_text("Cenário 1 de")
        page.locator("#sim-options .btn-option").first.click()
        expect(page.locator("#screen-feedback")).to_be_visible()

        page.evaluate("showScreen('screen-emergency')")
        expect(page.locator('a[href="tel:190"]')).to_be_visible()
        assert erros == []
    finally:
        contexto.close()
