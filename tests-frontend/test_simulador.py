"""Simulador de golpes."""

from playwright.sync_api import expect

from conftest import CENARIOS

TOTAL = len(CENARIOS)


def _opcao(cenario, segura):
    return next(i for i, op in enumerate(cenario["options"]) if op["isSafe"] == segura)


def _abrir_simulador(app):
    app.get_by_role("button", name="1. Simulador de Golpes").click()
    expect(app.locator("#screen-sim")).to_be_visible()


def _responder(app, n, segura=True):
    app.locator("#sim-options .btn-option").nth(_opcao(CENARIOS[n], segura)).click()
    expect(app.locator("#screen-feedback")).to_be_visible()


def test_mostra_o_primeiro_cenario(app):
    _abrir_simulador(app)
    sc = CENARIOS[0]
    expect(app.locator("#sim-progress")).to_have_text(f"Cenário 1 de {TOTAL}")
    expect(app.locator("#sim-title")).to_have_text(sc["title"])
    expect(app.locator("#sim-message")).to_have_text(sc["message"])
    expect(app.locator("#sim-options .btn-option")).to_have_count(len(sc["options"]))


def test_resposta_segura_e_trechos_marcados(app, api):
    _abrir_simulador(app)
    _responder(app, 0, segura=True)
    sc = CENARIOS[0]
    op = sc["options"][_opcao(sc, True)]
    expect(app.locator("#feedback-box")).to_have_class("alert-box alert-success")
    expect(app.locator("#feedback-heading")).to_have_text(op["resultTitle"])
    marcas = app.locator("#feedback-signals-text mark.signal")
    expect(marcas).to_have_count(len(sc["highlights"]))
    assert sorted(marcas.all_text_contents()) == sorted(sc["highlights"])
    expect(app.locator("#feedback-tips li")).to_have_count(len(sc["tips"]))
    app.wait_for_timeout(200)
    assert ("simulador_resposta", "certa") in api.eventos()


def test_resposta_errada_mostra_alerta(app, api):
    _abrir_simulador(app)
    _responder(app, 0, segura=False)
    expect(app.locator("#feedback-box")).to_have_class("alert-box alert-danger")
    app.wait_for_timeout(200)
    assert ("simulador_resposta", "errada") in api.eventos()


def test_continua_de_onde_parou(app):
    _abrir_simulador(app)
    _responder(app, 0)
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    expect(app.locator("#sim-home-desc")).to_have_text(f"Continuar do cenário 2 de {TOTAL}")
    expect(app.locator("#btn-restart-sim")).to_be_visible()
    _abrir_simulador(app)
    expect(app.locator("#sim-progress")).to_have_text(f"Cenário 2 de {TOTAL}")


def test_treino_completo_mostra_placar(app, api):
    _abrir_simulador(app)
    for n in range(TOTAL):
        expect(app.locator("#sim-progress")).to_have_text(f"Cenário {n + 1} de {TOTAL}")
        # Erra só o primeiro, para conferir a conta do placar
        _responder(app, n, segura=(n != 0))
        if n < TOTAL - 1:
            app.locator("#btn-next-scenario").click()
    expect(app.locator("#score-box")).to_be_visible()
    expect(app.locator("#score-number")).to_have_text(f"Você acertou {TOTAL - 1} de {TOTAL}")
    expect(app.locator("#btn-next-scenario")).to_be_hidden()
    expect(app.locator("#btn-restart-training")).to_be_visible()
    app.wait_for_timeout(200)
    assert ("simulador_concluido", None) in api.eventos()

    # Treinar de novo zera o placar e volta ao cenário 1
    app.locator("#btn-restart-training").click()
    expect(app.locator("#sim-progress")).to_have_text(f"Cenário 1 de {TOTAL}")
    assert app.evaluate("JSON.stringify(loadState().answers)") == "{}"


def test_aviso_se_os_cenarios_nao_carregarem(page, site, api):
    from conftest import preparar_pagina

    erros = preparar_pagina(page, api)
    page.route("**/dados/cenarios.json", lambda r: r.abort())
    page.goto(f"{site}/index.html")
    expect(page.locator("#sim-home-desc")).to_have_text("Pratique com exemplos reais do WhatsApp, SMS e ligações")
    avisos = []
    page.once("dialog", lambda d: (avisos.append(d.message), d.accept()))
    page.get_by_role("button", name="1. Simulador de Golpes").click()
    page.wait_for_timeout(300)
    assert avisos and "Não foi possível abrir o treino" in avisos[0]
    expect(page.locator("#screen-home")).to_be_visible()

    # A internet voltou: o próximo toque funciona
    page.unroute("**/dados/cenarios.json")
    page.get_by_role("button", name="1. Simulador de Golpes").click()
    expect(page.locator("#sim-progress")).to_have_text(f"Cenário 1 de {TOTAL}")
    assert erros == []


def test_etiqueta_dos_golpes_regionais(app):
    regionais = [n for n, sc in enumerate(CENARIOS) if sc.get("regiao")]
    assert regionais, "nenhum cenário regional"
    app.evaluate(f"startSimulator({regionais[0]})")
    expect(app.locator("#sim-regiao")).to_be_visible()
    expect(app.locator("#sim-regiao")).to_have_text(f"📍 Golpe comum no {CENARIOS[regionais[0]]['regiao']}")
    # Cenário sem região: a etiqueta some
    comum = next(n for n, sc in enumerate(CENARIOS) if not sc.get("regiao"))
    app.evaluate(f"startSimulator({comum})")
    expect(app.locator("#sim-regiao")).to_be_hidden()
