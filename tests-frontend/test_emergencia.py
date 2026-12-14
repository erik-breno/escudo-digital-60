"""Tela de Emergência e contato de confiança."""

from playwright.sync_api import expect


def _abrir_emergencia(app):
    app.get_by_role("button", name="3. Emergência e Telefones").click()
    expect(app.locator("#screen-emergency")).to_be_visible()


def test_telefones_oficiais(app):
    _abrir_emergencia(app)
    for numero in ("190", "135", "145"):
        expect(app.locator(f'a.phone-link[href="tel:{numero}"]')).to_be_visible()
    expect(app.locator('a[data-ligacao="procon"]')).to_have_attribute("href", "tel:+5593991050648")
    expect(app.locator('a[href="https://www.delegaciavirtual.pa.gov.br"]').first).to_be_visible()


def test_ligacao_e_contada(app, api):
    _abrir_emergencia(app)
    app.locator('a[data-ligacao="190"]').click()
    app.locator('a[data-ligacao="procon"] .phone-name').click()  # toque no texto do cartão
    app.wait_for_timeout(300)
    eventos = api.eventos()
    assert ("emergencia_aberta", None) in eventos
    assert ("ligacao", "190") in eventos
    assert ("ligacao", "procon") in eventos


def test_contato_de_confianca(app):
    _abrir_emergencia(app)
    form = app.locator("#trusted-form")
    expect(form).to_be_visible()

    # Telefone incompleto
    app.locator("#trusted-name").fill("Minha filha Ana")
    app.locator("#trusted-phone").fill("9912")
    form.get_by_role("button", name="💾 Salvar contato").click()
    expect(app.locator("#trusted-error")).to_contain_text("Telefone inválido")

    # Telefone certo
    app.locator("#trusted-phone").fill("(93) 99123-4567")
    form.get_by_role("button", name="💾 Salvar contato").click()
    ligar = app.locator("#trusted-call")
    expect(ligar).to_have_text("📞 Ligar para Minha filha Ana")
    expect(ligar).to_have_attribute("href", "tel:+5593991234567")
    expect(app.locator("#trusted-whatsapp")).to_have_attribute("href", __import__("re").compile(r"^https://wa\.me/5593991234567\?text="))

    # Continua salvo depois de fechar e abrir o app
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    _abrir_emergencia(app)
    expect(app.locator("#trusted-call")).to_have_text("📞 Ligar para Minha filha Ana")


def test_contato_aparece_no_resultado_do_detetive(app, api):
    app.evaluate("saveState({ trustedContact: { name: 'Ana', phone: '5593991234567' } })")
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#suspect-input").fill("Faz um Pix urgente pra mim")
    app.locator("#btn-analyze").click()
    resultado = app.locator("#detective-result")
    expect(resultado.get_by_role("link", name="📞 Ligar para Ana")).to_have_attribute("href", "tel:+5593991234567")
    resultado.get_by_role("link", name="💬 Mandar este resultado para Ana").click()
    resultado.get_by_role("link", name="📞 Ligar para Ana").click()
    app.wait_for_timeout(300)
    eventos = api.eventos()
    assert ("resultado_compartilhado", "contato") in eventos
    assert ("ligacao", "contato") in eventos


def test_apagar_contato(app):
    app.evaluate("saveState({ trustedContact: { name: 'Ana', phone: '5593991234567' } })")
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    _abrir_emergencia(app)
    app.get_by_role("button", name="✏️ Trocar contato").click()
    app.locator("#trusted-remove").click()
    expect(app.locator("#trusted-form")).to_be_visible()
    expect(app.locator("#trusted-view")).to_be_hidden()
    assert app.evaluate("loadState().trustedContact") is None
