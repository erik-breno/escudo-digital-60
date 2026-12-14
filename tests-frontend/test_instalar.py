"""Tela "Como instalar" e QR code."""

import sys
from pathlib import Path

from playwright.sync_api import expect

from conftest import preparar_pagina

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "ferramentas"))
import gerar_qr  # noqa: E402

UA_IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
             "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1")

# Simula o aviso "pode instalar" do Chrome do Android
AVISO_DE_INSTALACAO = """() => {
    const evento = new Event('beforeinstallprompt');
    window.__pediuInstalacao = 0;
    evento.prompt = () => { window.__pediuInstalacao += 1; };
    evento.userChoice = Promise.resolve({ outcome: 'accepted' });
    window.dispatchEvent(evento);
}"""


def abrir(app):
    app.get_by_role("button", name="📲 Como instalar o app no celular").click()
    expect(app.locator("#screen-instalar")).to_be_visible()


def test_android_abre_o_passo_a_passo_do_android(app, api):
    abrir(app)
    expect(app.locator("#instalar-android")).to_have_attribute("open", "")
    expect(app.locator("#instalar-iphone")).not_to_have_attribute("open", "")
    expect(app.locator("#instalar-android .instalar-passos li")).to_have_count(4)
    expect(app.locator("#btn-instalar-agora")).to_be_hidden()  # o navegador não ofereceu
    expect(app.locator("#instalar-ja-instalado")).to_be_hidden()
    app.wait_for_timeout(200)
    assert ("instalacao", "tela") in api.eventos()


def test_iphone_abre_o_passo_a_passo_do_iphone(browser, site, api):
    contexto = browser.new_context(user_agent=UA_IPHONE, viewport={"width": 390, "height": 844},
                                   service_workers="block", locale="pt-BR")
    page = contexto.new_page()
    try:
        erros = preparar_pagina(page, api)
        page.goto(f"{site}/index.html")
        abrir(page)
        expect(page.locator("#instalar-iphone")).to_have_attribute("open", "")
        expect(page.locator("#instalar-android")).not_to_have_attribute("open", "")
        assert "Safari" in page.evaluate("textoInstalar()")
        assert erros == []
    finally:
        contexto.close()


def test_botao_instalar_agora(app):
    app.evaluate(AVISO_DE_INSTALACAO)
    abrir(app)
    botao = app.get_by_role("button", name="📲 Instalar agora")
    expect(botao).to_be_visible()
    botao.click()
    assert app.evaluate("window.__pediuInstalacao") == 1
    expect(botao).to_be_hidden()  # o aviso do navegador só pode ser usado uma vez


def test_app_ja_instalado(page, site, api):
    erros = preparar_pagina(page, api)
    page.add_init_script("""
        const original = window.matchMedia.bind(window);
        window.matchMedia = (q) => q === '(display-mode: standalone)'
            ? { matches: true, media: q, addEventListener() {}, removeEventListener() {} }
            : original(q);
    """)
    page.goto(f"{site}/index.html")
    expect(page.locator("#btn-instalar-home")).to_be_hidden()
    page.evaluate("abrirInstalar()")
    expect(page.locator("#instalar-ja-instalado")).to_be_visible()
    assert erros == []


def test_qr_em_tela_cheia(app):
    abrir(app)
    expect(app.locator(".qr-box img")).to_have_attribute("src", "./icons/qr-app.svg")
    assert app.evaluate("document.querySelector('.qr-box img').naturalWidth") > 0
    botao = app.get_by_role("button", name="📽️ Mostrar o QR code em tela cheia")
    botao.click()
    tela = app.get_by_role("dialog", name="Aponte a câmera do celular")
    expect(tela).to_be_visible()
    expect(app.locator("#btn-fechar-qr")).to_be_focused()
    app.keyboard.press("Tab")  # o foco não escapa para trás do QR
    expect(app.locator("#btn-fechar-qr")).to_be_focused()
    app.keyboard.press("Escape")
    expect(tela).to_be_hidden()
    expect(botao).to_be_focused()  # volta para onde estava

    botao.click()
    app.get_by_role("button", name="✖️ Fechar").click()
    expect(tela).to_be_hidden()


def test_qr_do_repositorio_aponta_para_o_app():
    # Se o endereço do app mudar, rode: python ferramentas/gerar_qr.py
    salvo = (RAIZ / "icons" / "qr-app.svg").read_text(encoding="utf-8")
    assert salvo == gerar_qr.svg_do_qr(gerar_qr.ENDERECO_APP)
    assert gerar_qr.ENDERECO_APP == "https://erik-breno.github.io/escudo-digital-60/"


def test_qr_de_oficina_confere_o_codigo():
    assert gerar_qr.endereco_oficina("cras-nova-2027").endswith("/?oficina=CRAS-NOVA-2027")
    try:
        gerar_qr.endereco_oficina("x")
    except ValueError:
        pass
    else:
        raise AssertionError("aceitou código inválido")
