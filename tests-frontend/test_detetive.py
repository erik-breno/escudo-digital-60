"""Detetive de Golpes (com o backend simulado)."""

import base64

from playwright.sync_api import expect

from conftest import RESPOSTA_ALTO

# Imagem PNG de 1x1 pixel, para simular um print
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def _abrir_detetive(app):
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    expect(app.locator("#screen-detective")).to_be_visible()


def _analisar(app, texto="Seu cartão foi bloqueado, acesse bb-seguranca.xyz"):
    _abrir_detetive(app)
    app.locator("#suspect-input").fill(texto)
    app.locator("#btn-analyze").click()


def test_resultado_de_golpe(app, api):
    _analisar(app)
    resultado = app.locator("#detective-result")
    expect(resultado.locator(".risk-badge")).to_have_text("🚨 É GOLPE")
    expect(resultado.locator("h3")).to_have_text(RESPOSTA_ALTO["titulo_alerta"])
    expect(resultado.locator(".checklist li")).to_have_count(2)
    expect(resultado.locator(".link-imitacao .link-domain")).to_have_text("bb-seguranca.xyz")
    expect(resultado).to_contain_text("Site falso")
    expect(resultado).to_contain_text(RESPOSTA_ALTO["acao_recomendada"])
    expect(app.locator("#btn-analyze")).to_be_enabled()

    corpo = api.corpos("/analisar")[0]
    assert corpo["text"] == "Seu cartão foi bloqueado, acesse bb-seguranca.xyz"
    assert corpo["image_base64"] is None


def test_resultado_seguro_e_aviso_de_verificacao_extra(app, api):
    api.analisar_resposta = {
        **RESPOSTA_ALTO,
        "nivel_risco": "MEDIO",
        "links_verificados": [],
        "verificacao_extra": True,
    }
    _analisar(app)
    resultado = app.locator("#detective-result")
    expect(resultado.locator(".risk-badge")).to_have_text("⚠️ CUIDADO")
    expect(resultado.locator(".extra-check")).to_be_visible()
    expect(resultado.locator(".links-box")).to_have_count(0)


def test_texto_da_ia_nunca_vira_codigo(app, api):
    # Se a IA repetir HTML do golpista, ele aparece como texto, sem executar
    ataque = '<img src=x onerror="window.__invadido = true">'
    api.analisar_resposta = {**RESPOSTA_ALTO, "titulo_alerta": ataque, "sinais_alerta": [ataque]}
    _analisar(app)
    resultado = app.locator("#detective-result")
    expect(resultado.locator("h3")).to_have_text(ataque)
    expect(resultado.locator("img")).to_have_count(0)
    assert app.evaluate("window.__invadido === undefined")


def test_pergunta_se_a_analise_estava_certa(app, api):
    api.analisar_resposta = {**RESPOSTA_ALTO, "nivel_risco": "BAIXO", "links_verificados": []}
    _analisar(app)
    caixa = app.locator(".rating-box")
    expect(caixa.locator(".rating-question")).to_have_text("A análise estava certa?")
    caixa.get_by_role("button", name="👎 Não estava certa").click()
    expect(caixa.locator(".rating-thanks")).to_contain_text("confie no seu instinto")
    expect(caixa.get_by_role("button", name="👍 Sim, estava certa")).to_be_disabled()
    expect(caixa.get_by_role("button", name="👎 Não estava certa")).to_have_attribute("aria-pressed", "true")
    app.wait_for_timeout(200)
    assert ("avaliacao", "errada_baixo") in api.eventos()
    # Só o resultado vai junto, nunca a mensagem analisada
    assert all("cartão" not in str(c) for c in api.corpos("/evento"))


def test_avaliacao_positiva(app, api):
    _analisar(app)
    app.get_by_role("button", name="👍 Sim, estava certa").click()
    expect(app.locator(".rating-thanks")).to_have_text("Obrigado! Sua resposta ajuda a melhorar o Escudo Digital.")
    app.wait_for_timeout(200)
    assert ("avaliacao", "certa_alto") in api.eventos()


def test_envio_de_print(app, api):
    _abrir_detetive(app)
    app.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PNG_1PX}]
    )
    expect(app.locator("#image-preview-container")).to_be_visible()
    app.locator("#btn-analyze").click()
    expect(app.locator(".risk-badge")).to_be_visible()
    corpo = api.corpos("/analisar")[0]
    assert corpo["mime_type"] == "image/jpeg"  # o app reduz e converte para JPEG
    assert base64.b64decode(corpo["image_base64"].split(",")[-1])[:2] == b"\xff\xd8"

    app.get_by_role("button", name="🗑️ Remover esta foto").click()
    expect(app.locator("#image-preview-container")).to_be_hidden()


def test_sem_mensagem_pede_para_escrever(app, api):
    _abrir_detetive(app)
    avisos = []
    app.once("dialog", lambda d: (avisos.append(d.message), d.accept()))
    app.locator("#btn-analyze").click()
    app.wait_for_timeout(200)
    assert avisos and "envie um print" in avisos[0]
    assert api.corpos("/analisar") == []


def test_muitas_analises_seguidas(app, api):
    api.analisar_status = 429
    _analisar(app)
    expect(app.locator("#detective-result h3")).to_have_text("⏳ Muitas análises seguidas")
    expect(app.locator("#btn-analyze")).to_be_enabled()


def test_servidor_com_erro(app, api):
    api.analisar_status = 502
    _analisar(app)
    expect(app.locator("#detective-result h3")).to_have_text("⚠️ Sem conexão com a Inteligência Artificial")
    expect(app.locator("#detective-result")).to_contain_text("nunca clique em links")


def test_sem_internet(app, api):
    _abrir_detetive(app)
    app.context.set_offline(True)
    expect(app.locator("#offline-banner")).to_be_visible()
    app.locator("#suspect-input").fill("Oi, sou eu, troquei de número")
    app.locator("#btn-analyze").click()
    # Conferência básica no próprio celular
    expect(app.locator("#detective-result h3")).to_have_text("⚠️ Atenção: encontramos sinais de alerta")
    expect(app.locator("#alerta-sem-internet-sinais li")).to_have_text(["Diz que trocou de número ou de celular."])
    assert api.corpos("/analisar") == []
    # A internet voltou: a análise completa começa sozinha
    app.context.set_offline(False)
    expect(app.locator("#offline-banner")).to_be_hidden()
    expect(app.locator("#detective-result .risk-badge")).to_be_visible()
    assert len(api.corpos("/analisar")) == 1
    app.wait_for_timeout(300)
    eventos = api.eventos()
    assert ("analise_offline", "com_sinais") in eventos
    assert ("analise_offline", "retomada") in eventos


def test_exemplo_de_golpe_preenche_o_campo(app):
    _abrir_detetive(app)
    app.get_by_role("button", name="📋 Testar com um exemplo de golpe").click()
    assert app.locator("#suspect-input").input_value().strip() != ""
