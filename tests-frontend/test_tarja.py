"""Tarja no print: a pessoa cobre os dados pessoais e só a foto coberta é enviada."""

import struct
import zlib

from playwright.sync_api import expect

from conftest import preparar_pagina


def png_de_uma_cor(largura, altura, rgb=(220, 30, 30)):
    """PNG liso (vermelho), para ver onde a tarja preta ficou."""
    linha = b"\x00" + bytes(rgb) * largura
    dados = zlib.compress(linha * altura)

    def bloco(tipo, conteudo):
        return (struct.pack(">I", len(conteudo)) + tipo + conteudo
                + struct.pack(">I", zlib.crc32(tipo + conteudo) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0))
            + bloco(b"IDAT", dados) + bloco(b"IEND", b""))


PRINT = png_de_uma_cor(600, 400)

# Lê a cor de um ponto (em fração da largura/altura) de uma imagem em data URL
COR_DO_PONTO = """async ([url, fx, fy]) => {
    const img = new Image();
    img.src = url;
    await img.decode();
    const c = document.createElement('canvas');
    c.width = img.width; c.height = img.height;
    const ctx = c.getContext('2d');
    ctx.drawImage(img, 0, 0);
    const [r, g, b] = ctx.getImageData(Math.floor(img.width * fx), Math.floor(img.height * fy), 1, 1).data;
    return [r, g, b];
}"""


def preta(cor):
    return all(c < 40 for c in cor)


def vermelha(cor):
    return cor[0] > 170 and cor[1] < 80 and cor[2] < 80


def abrir_com_print(app):
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PRINT}])
    expect(app.locator("#image-preview-container")).to_be_visible()
    expect(app.locator("#tarja-canvas")).to_be_visible()
    app.wait_for_function("document.getElementById('tarja-canvas').width === 600")


def passar_o_dedo(app, de=(0.2, 0.5), ate=(0.8, 0.5)):
    """Arrasta sobre o print, de um ponto a outro (frações da foto na tela)."""
    app.locator("#tarja-canvas").scroll_into_view_if_needed()
    app.wait_for_timeout(300)  # fim da rolagem suave
    caixa = app.locator("#tarja-canvas").bounding_box()
    x0, y0 = caixa["x"] + caixa["width"] * de[0], caixa["y"] + caixa["height"] * de[1]
    x1, y1 = caixa["x"] + caixa["width"] * ate[0], caixa["y"] + caixa["height"] * ate[1]
    app.mouse.move(x0, y0)
    app.mouse.down()
    app.mouse.move(x1, y1, steps=12)
    app.mouse.up()


def cor_enviada(app, api, fx, fy):
    url = api.corpos("/analisar")[-1]["image_base64"]
    return app.evaluate(COR_DO_PONTO, [url, fx, fy])


def test_print_abre_no_quadro_de_tarja(app):
    abrir_com_print(app)
    expect(app.locator("#tarja-status")).to_contain_text("Nenhuma tarja ainda")
    expect(app.get_by_role("button", name="↩️ Desfazer")).to_be_disabled()
    expect(app.get_by_role("img", name="Seu print. Passe o dedo")).to_be_visible()


def test_so_a_foto_com_tarja_e_enviada(app, api):
    abrir_com_print(app)
    passar_o_dedo(app)
    expect(app.locator("#tarja-status")).to_contain_text("1 tarja na foto")
    expect(app.get_by_role("button", name="↩️ Desfazer")).to_be_enabled()

    app.locator("#btn-analyze").click()
    expect(app.locator(".risk-badge")).to_be_visible()
    # Onde o dedo passou: preto. Longe da tarja: a cor original.
    assert preta(cor_enviada(app, api, 0.5, 0.5))
    assert preta(cor_enviada(app, api, 0.25, 0.5))
    assert vermelha(cor_enviada(app, api, 0.5, 0.1))
    assert vermelha(cor_enviada(app, api, 0.05, 0.9))
    assert api.corpos("/analisar")[-1]["mime_type"] == "image/jpeg"
    app.wait_for_timeout(200)
    assert ("print_tarja", "com") in api.eventos()


def test_desfazer_tira_a_ultima_tarja(app, api):
    abrir_com_print(app)
    passar_o_dedo(app, de=(0.2, 0.3), ate=(0.8, 0.3))
    passar_o_dedo(app, de=(0.2, 0.7), ate=(0.8, 0.7))
    expect(app.locator("#tarja-status")).to_contain_text("2 tarjas na foto")
    app.get_by_role("button", name="↩️ Desfazer").click()
    expect(app.locator("#tarja-status")).to_contain_text("1 tarja na foto")

    app.locator("#btn-analyze").click()
    expect(app.locator(".risk-badge")).to_be_visible()
    assert preta(cor_enviada(app, api, 0.5, 0.3))     # a primeira ficou
    assert vermelha(cor_enviada(app, api, 0.5, 0.7))  # a segunda saiu


def test_grossura_da_tarja(app, api):
    abrir_com_print(app)
    botao = app.locator("#btn-tarja-grossura")
    expect(botao).to_have_text("🖍️ Tarja média")
    botao.click()
    expect(botao).to_have_text("🖍️ Tarja grossa")
    passar_o_dedo(app)  # grossa: 1/8 da largura = 75 px de altura (a foto tem 400)
    app.locator("#btn-analyze").click()
    expect(app.locator(".risk-badge")).to_be_visible()
    assert preta(cor_enviada(app, api, 0.5, 0.5 + 30 / 400))
    assert vermelha(cor_enviada(app, api, 0.5, 0.5 + 50 / 400))
    botao.click()
    expect(botao).to_have_text("🖍️ Tarja fina")
    botao.click()
    expect(botao).to_have_text("🖍️ Tarja média")


def test_sem_tarja_tambem_pode_enviar(app, api):
    abrir_com_print(app)
    app.locator("#btn-analyze").click()
    expect(app.locator(".risk-badge")).to_be_visible()
    assert vermelha(cor_enviada(app, api, 0.5, 0.5))
    app.wait_for_timeout(200)
    assert ("print_tarja", "sem") in api.eventos()


def test_remover_a_foto_apaga_tudo(app, api):
    abrir_com_print(app)
    passar_o_dedo(app)
    app.get_by_role("button", name="🗑️ Remover esta foto").click()
    expect(app.locator("#image-preview-container")).to_be_hidden()
    assert app.evaluate("uploadedImageBase64") is None
    assert app.evaluate("quantasTarjas()") == 0
    assert app.evaluate("document.getElementById('tarja-canvas').width") == 0

    # Nova foto começa sem as tarjas da anterior
    app.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PRINT}])
    expect(app.locator("#tarja-status")).to_contain_text("Nenhuma tarja ainda")


def test_toque_com_o_dedo_na_tela(browser, site, api):
    contexto = browser.new_context(has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844},
                                   service_workers="block", locale="pt-BR")
    page = contexto.new_page()
    try:
        erros = preparar_pagina(page, api)
        page.goto(f"{site}/index.html")
        page.wait_for_function("scenarios.length > 0")
        abrir_com_print(page)
        page.locator("#tarja-canvas").scroll_into_view_if_needed()
        page.wait_for_timeout(300)
        caixa = page.locator("#tarja-canvas").bounding_box()
        page.touchscreen.tap(caixa["x"] + caixa["width"] / 2, caixa["y"] + caixa["height"] / 2)
        expect(page.locator("#tarja-status")).to_contain_text("1 tarja na foto")
        assert page.evaluate("getComputedStyle(document.getElementById('tarja-canvas')).touchAction") == "none"
        assert erros == []
    finally:
        contexto.close()
