"""'Treinar só os que errei': depois do treino, repete só os cenários errados."""

from playwright.sync_api import expect

from conftest import CENARIOS

TOTAL = len(CENARIOS)


def _opcao(cenario, segura):
    return next(i for i, op in enumerate(cenario["options"]) if op["isSafe"] == segura)


def _responder(app, n, segura):
    app.locator("#sim-options .btn-option").nth(_opcao(CENARIOS[n], segura)).click()
    expect(app.locator("#screen-feedback")).to_be_visible()


def _treino_completo(app, errar):
    """Faz o treino inteiro errando os cenários da lista 'errar'."""
    app.get_by_role("button", name="1. Simulador de Golpes").click()
    for n in range(TOTAL):
        _responder(app, n, segura=n not in errar)
        if n < TOTAL - 1:
            app.locator("#btn-next-scenario").click()
    expect(app.locator("#score-box")).to_be_visible()


def test_sem_erros_nao_mostra_o_botao(app):
    expect(app.locator("#btn-revisar-home")).to_be_hidden()
    _treino_completo(app, errar=set())
    expect(app.locator("#btn-revisar-fim")).to_be_hidden()
    expect(app.locator("#btn-certificado-fim")).to_be_visible()


def test_revisa_so_os_errados_e_nao_mexe_no_treino(app, api):
    _treino_completo(app, errar={2, 5})
    respostas_antes = app.evaluate("loadState().answers")
    botao = app.locator("#btn-revisar-fim")
    expect(botao).to_have_text("🎯 Treinar só os que errei (2)")
    botao.click()

    # Primeiro errado: o cenário 3 (índice 2)
    expect(app.locator("#screen-sim")).to_be_visible()
    expect(app.locator("#sim-progress")).to_have_text("Revisão 1 de 2")
    expect(app.locator("#sim-modo")).to_have_text("🎯 Os que você errou")
    expect(app.locator("#sim-title")).to_have_text(CENARIOS[2]["title"])
    _responder(app, 2, segura=True)  # agora acerta
    expect(app.locator("#score-box")).to_be_hidden()
    app.locator("#btn-next-scenario").click()

    expect(app.locator("#sim-progress")).to_have_text("Revisão 2 de 2")
    expect(app.locator("#sim-title")).to_have_text(CENARIOS[5]["title"])
    _responder(app, 5, segura=False)  # erra de novo

    expect(app.locator("#score-box")).to_be_visible()
    expect(app.locator("#score-titulo")).to_have_text("🎯 Fim da revisão!")
    expect(app.locator("#score-number")).to_have_text("Você acertou 1 de 2")
    expect(app.locator("#score-message")).to_contain_text("falta 1 cenário")
    expect(botao).to_have_text("🎯 Treinar só os que errei (1)")

    # A revisão não muda o placar nem o ponto do treino normal
    assert app.evaluate("loadState().answers") == respostas_antes
    assert app.evaluate("loadState().scenarioIdx") == 0
    assert app.evaluate("Object.keys(loadState().errados)") == [CENARIOS[5]["id"]]

    # Revisar de novo: só sobrou um
    botao.click()
    expect(app.locator("#sim-progress")).to_have_text("Revisão 1 de 1")
    _responder(app, 5, segura=True)
    expect(app.locator("#score-message")).to_contain_text("acertou todos os que tinha errado")
    expect(botao).to_be_hidden()

    app.wait_for_timeout(300)
    eventos = api.eventos()
    assert eventos.count(("simulador_revisao", "iniciada")) == 2
    assert eventos.count(("simulador_revisao", "concluida")) == 2


def test_botao_no_inicio_e_treino_normal_depois(app):
    _treino_completo(app, errar={0})
    app.get_by_role("button", name="🏠 Voltar ao Início").click()
    inicio = app.locator("#btn-revisar-home")
    expect(inicio).to_have_text("🎯 Treinar só os que errei (1)")
    inicio.click()
    expect(app.locator("#sim-progress")).to_have_text("Revisão 1 de 1")

    # Voltar no meio da revisão e abrir o treino normal: volta ao modo normal
    app.locator("#screen-sim").get_by_role("button", name="⬅️ Voltar ao Início").click()
    app.get_by_role("button", name="1. Simulador de Golpes").click()
    expect(app.locator("#sim-progress")).to_have_text(f"Cenário 1 de {TOTAL}")
    expect(app.locator("#sim-modo")).to_have_text("Treino Prático")


def test_errados_continuam_depois_de_fechar_o_app(app):
    app.get_by_role("button", name="1. Simulador de Golpes").click()
    _responder(app, 0, segura=False)
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    expect(app.locator("#btn-revisar-home")).to_have_text("🎯 Treinar só os que errei (1)")


def test_id_que_saiu_do_arquivo_e_ignorado(app):
    app.evaluate("saveState({ errados: { 'cenario-que-nao-existe-mais': true } })")
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    expect(app.locator("#btn-revisar-home")).to_be_hidden()
