"""Tela de Emergência e contato de confiança."""

from urllib.parse import unquote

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
    resultado.get_by_role("link", name="💬 Mostrar a mensagem para Ana").click()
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


def test_mensagem_vai_junto_com_os_links_desligados(app):
    app.evaluate("saveState({ trustedContact: { name: 'Ana', phone: '5593991234567' } })")
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#suspect-input").fill("Seu CPF foi bloqueado. Regularize em https://gov-cpf.site/pagar agora")
    app.locator("#btn-analyze").click()
    link = app.locator("#detective-result").get_by_role("link", name="💬 Mostrar a mensagem para Ana")
    href = link.get_attribute("href")
    assert href.startswith("https://wa.me/5593991234567?text=")
    texto = unquote(href.split("text=", 1)[1])
    assert texto.startswith("Oi, Ana!")
    assert "Seu CPF foi bloqueado" in texto
    assert "gov-cpf[.]site" in texto
    assert "https://" not in texto and "gov-cpf.site" not in texto
    assert "links foram desligados" in texto
    assert texto.rstrip().endswith("Pode me ajudar a conferir antes de eu fazer qualquer coisa?")


def test_sem_contato_oferece_cadastrar_e_volta_ao_resultado(app, api):
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#suspect-input").fill("Faz um Pix urgente pra mim")
    app.locator("#btn-analyze").click()
    resultado = app.locator("#detective-result")
    expect(resultado.get_by_role("button", name="📲 Mandar para um familiar")).to_be_visible()
    resultado.get_by_role("button", name="👨‍👩‍👧 Cadastrar alguém de confiança").click()

    expect(app.locator("#screen-emergency")).to_be_visible()
    app.locator("#trusted-name").fill("Ana")
    app.locator("#trusted-phone").fill("(93) 99123-4567")
    app.locator("#trusted-form").get_by_role("button", name="💾 Salvar contato").click()

    # Volta ao resultado, já com os botões do contato
    expect(app.locator("#screen-detective")).to_be_visible()
    expect(resultado.get_by_role("link", name="💬 Mostrar a mensagem para Ana")).to_be_visible()
    expect(resultado.get_by_role("button", name="📲 Mandar para outra pessoa")).to_be_visible()
    expect(resultado.get_by_role("button", name="👨‍👩‍👧 Cadastrar alguém de confiança")).to_have_count(0)
    app.wait_for_timeout(300)
    assert ("resultado_compartilhado", "cadastrar_contato") in api.eventos()


def test_cadastro_pela_tela_de_emergencia_nao_volta_ao_detetive(app):
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#suspect-input").fill("Faz um Pix urgente pra mim")
    app.locator("#btn-analyze").click()
    app.locator("#detective-result").get_by_role("button", name="👨‍👩‍👧 Cadastrar alguém de confiança").click()
    # Desiste e vai ao início; depois cadastra pela Emergência
    app.evaluate("goHome()")
    _abrir_emergencia(app)
    app.locator("#trusted-name").fill("Ana")
    app.locator("#trusted-phone").fill("(93) 99123-4567")
    app.locator("#trusted-form").get_by_role("button", name="💾 Salvar contato").click()
    expect(app.locator("#screen-emergency")).to_be_visible()
    expect(app.locator("#trusted-call")).to_have_text("📞 Ligar para Ana")


def test_manda_o_print_com_tarja_para_o_contato(app, api):
    from test_tarja import PRINT
    # Simula um celular que compartilha arquivos (o Chrome do computador não deixa)
    app.evaluate("""() => {
        window.__compartilhado = null;
        Object.defineProperty(navigator, 'canShare', { configurable: true, value: (d) => !!(d && d.files) });
        Object.defineProperty(navigator, 'share', { configurable: true,
            value: async (d) => { window.__compartilhado = { nomes: d.files.map((f) => f.name), tipo: d.files[0].type, texto: d.text }; } });
    }""")
    app.evaluate("saveState({ trustedContact: { name: 'Ana', phone: '5593991234567' } })")
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PRINT}])
    expect(app.locator("#tarja-canvas")).to_be_visible()
    app.locator("#btn-analyze").click()
    resultado = app.locator("#detective-result")
    resultado.get_by_role("button", name="📷 Mandar o print para Ana").click()
    app.wait_for_function("window.__compartilhado !== null")
    enviado = app.evaluate("window.__compartilhado")
    assert enviado["nomes"] == ["print-com-tarja.jpg"]
    assert enviado["tipo"] == "image/jpeg"
    assert enviado["texto"].startswith("Oi, Ana!")
    app.wait_for_timeout(300)
    assert ("resultado_compartilhado", "print") in api.eventos()


def test_sem_suporte_a_arquivos_nao_mostra_o_botao_do_print(app):
    from test_tarja import PRINT
    app.evaluate("Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => false })")
    app.evaluate("saveState({ trustedContact: { name: 'Ana', phone: '5593991234567' } })")
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PRINT}])
    expect(app.locator("#tarja-canvas")).to_be_visible()
    app.locator("#btn-analyze").click()
    resultado = app.locator("#detective-result")
    expect(resultado.get_by_role("link", name="💬 Mostrar a mensagem para Ana")).to_be_visible()
    expect(resultado.get_by_role("button", name="📷 Mandar o print para Ana")).to_have_count(0)
