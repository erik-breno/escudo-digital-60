"""Tela inicial, barra de acessibilidade, navegação e contagem de uso."""

from playwright.sync_api import expect

from conftest import CENARIOS


def test_inicio_abre_com_os_cenarios(app):
    expect(app.locator("h1")).to_have_text("Escudo Digital 60+")
    expect(app.locator("#screen-home")).to_be_visible()
    expect(app.locator("#sim-home-desc")).to_have_text(
        f"Pratique com {len(CENARIOS)} exemplos reais do WhatsApp, SMS e ligações"
    )
    # O recomeçar só aparece depois de começar o treino
    expect(app.locator("#btn-restart-sim")).to_be_hidden()


def test_estilos_e_codigo_carregaram(app):
    # Se o css/estilo.css não carregar, o cartão fica sem cantos arredondados
    raio = app.evaluate("getComputedStyle(document.querySelector('.card')).borderRadius")
    assert raio not in ("", "0px")
    for funcao in ("speakText", "showScreen", "startSimulator", "analyzeMessage", "saveTrustedContact"):
        assert app.evaluate(f"typeof {funcao}") == "function", funcao


def test_preferencias_de_acessibilidade_ficam_salvas(app):
    app.get_by_role("button", name="Letra: Normal").click()
    expect(app.locator("#font-label")).to_have_text("Grande")
    app.locator("#btn-contrast").click()
    expect(app.locator("#btn-contrast")).to_have_attribute("aria-pressed", "true")
    expect(app.locator("body")).to_have_class("high-contrast")
    app.get_by_role("button", name="Voz: Normal").click()
    expect(app.locator("#voice-label")).to_have_text("Devagar")

    app.reload()
    expect(app.locator("#font-label")).to_have_text("Grande")
    expect(app.locator("#btn-contrast")).to_have_attribute("aria-pressed", "true")
    expect(app.locator("#voice-label")).to_have_text("Devagar")


def test_letra_gigante_nao_corta_os_botoes(app):
    botao = app.get_by_role("button", name="Letra: Normal")
    botao.click()
    botao = app.get_by_role("button", name="Letra: Grande")
    botao.click()
    expect(app.locator("#font-label")).to_have_text("Gigante")
    for tela in ("screen-home", "screen-emergency", "screen-detective"):
        app.evaluate(f"showScreen('{tela}')")
        cortados = app.evaluate(
            """[...document.querySelectorAll('.btn, .action-card, .phone-link, .a11y-btn')]
                 .filter(el => el.offsetParent && el.scrollWidth > el.clientWidth + 1)
                 .map(el => el.textContent.trim().slice(0, 40))"""
        )
        assert cortados == [], f"{tela}: texto saindo do botão: {cortados}"


def test_botao_voltar_do_celular_volta_ao_inicio(app):
    app.get_by_role("button", name="3. Emergência e Telefones").click()
    expect(app.locator("#screen-emergency")).to_be_visible()
    app.go_back()
    expect(app.locator("#screen-home")).to_be_visible()
    expect(app.locator("#screen-emergency")).to_be_hidden()


def test_titulo_da_tela_recebe_o_foco(app):
    # Leitores de tela anunciam a nova tela
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    assert app.evaluate("document.activeElement.textContent") == "Detetive de Golpes"


def test_abertura_do_app_conta_uma_vez_por_sessao(app, api):
    app.wait_for_timeout(300)
    assert api.eventos().count(("app_aberto", None)) == 1
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    app.wait_for_timeout(300)
    assert api.eventos().count(("app_aberto", None)) == 1
