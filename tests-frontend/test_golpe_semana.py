"""Aviso "Golpe da semana" na tela inicial (vem de dados/golpe-da-semana.json)."""

from datetime import date, timedelta

from playwright.sync_api import expect

from conftest import CENARIOS, golpe_de_teste, preparar_pagina


def abrir(page, site, api, golpe):
    api.golpe_da_semana = golpe
    erros = preparar_pagina(page, api)
    page.goto(f"{site}/index.html")
    page.wait_for_function("scenarios.length > 0")
    return erros


def test_aviso_aparece_e_abre_os_detalhes(page, site, api):
    golpe = golpe_de_teste()
    erros = abrir(page, site, api, golpe)
    aviso = page.locator("#golpe-semana")
    expect(aviso).to_be_visible()
    expect(page.locator("#golpe-semana-titulo")).to_have_text(golpe["titulo"])
    expect(page.locator("#golpe-semana-detalhes")).to_be_hidden()

    botao = page.get_by_role("button", name="👀 Ver como é o golpe")
    expect(botao).to_have_attribute("aria-expanded", "false")
    botao.click()
    expect(page.locator("#golpe-semana-detalhes")).to_be_visible()
    expect(page.locator("#btn-golpe-semana")).to_have_attribute("aria-expanded", "true")
    expect(page.locator("#golpe-semana-resumo")).to_have_text(golpe["resumo"])
    expect(page.locator("#golpe-semana-sinais li")).to_have_text(golpe["sinais"])
    expect(page.locator("#golpe-semana-fazer")).to_have_text(golpe["oQueFazer"])
    page.wait_for_timeout(300)
    assert ("golpe_semana", "aberto") in api.eventos()
    assert erros == []


def test_ouvir_em_voz_alta(page, site, api):
    abrir(page, site, api, golpe_de_teste())
    page.get_by_role("button", name="👀 Ver como é o golpe").click()
    page.locator("#golpe-semana-detalhes").get_by_role("button", name="🔊 Ouvir em voz alta").click()
    page.wait_for_timeout(500)
    textos = [c["text"] for c in api.corpos("/falar/preparar")]
    assert any(t.startswith("Golpe da semana: Falsa entrega de encomenda.") for t in textos)


def test_treinar_com_o_exemplo_nao_mexe_no_treino(page, site, api):
    golpe = golpe_de_teste()
    erros = abrir(page, site, api, golpe)
    page.evaluate("saveState({ scenarioIdx: 3, answers: { 0: true, 1: true, 2: false } })")
    page.get_by_role("button", name="👀 Ver como é o golpe").click()
    page.get_by_role("button", name="🎯 Treinar com um exemplo").click()

    idx = next(i for i, c in enumerate(CENARIOS) if c["id"] == golpe["cenario"])
    expect(page.locator("#screen-sim")).to_be_visible()
    expect(page.locator("#sim-title")).to_have_text(CENARIOS[idx]["title"])
    expect(page.locator("#sim-progress")).to_have_text("Exemplo para treinar")
    expect(page.locator("#sim-modo")).to_have_text("📢 Golpe da semana")

    certa = next(i for i, op in enumerate(CENARIOS[idx]["options"]) if op["isSafe"])
    page.locator("#sim-options .btn-option").nth(certa).click()
    expect(page.locator("#screen-feedback")).to_be_visible()
    # Sem placar, sem "Próximo" e sem "Treinar de novo": só voltar ao início
    expect(page.locator("#score-box")).to_be_hidden()
    expect(page.locator("#btn-next-scenario")).to_be_hidden()
    expect(page.locator("#btn-restart-training")).to_be_hidden()
    assert page.evaluate("loadState().scenarioIdx") == 3
    assert page.evaluate("loadState().answers") == {"0": True, "1": True, "2": False}
    page.wait_for_timeout(300)
    assert ("golpe_semana", "treino") in api.eventos()
    assert erros == []


def test_ja_entendi_esconde_ate_o_proximo_golpe(page, site, api):
    abrir(page, site, api, golpe_de_teste())
    page.get_by_role("button", name="👀 Ver como é o golpe").click()
    page.get_by_role("button", name="✅ Já entendi").click()
    expect(page.locator("#golpe-semana")).to_be_hidden()
    # O foco vai para o primeiro botão do início, não se perde
    assert page.evaluate("document.activeElement.classList.contains('action-card')")
    page.wait_for_timeout(300)
    assert ("golpe_semana", "entendido") in api.eventos()

    page.reload()
    page.wait_for_function("scenarios.length > 0")
    page.wait_for_timeout(300)
    expect(page.locator("#golpe-semana")).to_be_hidden()

    # A equipe publica outro golpe: o aviso volta
    api.golpe_da_semana = golpe_de_teste(id="teste-outro-golpe", titulo="Falso empréstimo consignado")
    page.reload()
    expect(page.locator("#golpe-semana-titulo")).to_have_text("Falso empréstimo consignado")


def test_fora_da_data_nao_aparece(page, site, api):
    hoje = date.today()
    vencido = golpe_de_teste(publicadoEm=(hoje - timedelta(days=20)).isoformat(),
                             validoAte=(hoje - timedelta(days=1)).isoformat())
    abrir(page, site, api, vencido)
    page.wait_for_timeout(500)
    expect(page.locator("#golpe-semana")).to_be_hidden()

    futuro = golpe_de_teste(publicadoEm=(hoje + timedelta(days=1)).isoformat(),
                            validoAte=(hoje + timedelta(days=8)).isoformat())
    api.golpe_da_semana = futuro
    page.reload()
    page.wait_for_function("scenarios.length > 0")
    page.wait_for_timeout(500)
    expect(page.locator("#golpe-semana")).to_be_hidden()


def test_sem_arquivo_nao_aparece_e_sem_cenario_nao_tem_treino(page, site, api):
    erros = abrir(page, site, api, None)
    page.wait_for_timeout(500)
    expect(page.locator("#golpe-semana")).to_be_hidden()
    assert erros == []

    sem_cenario = golpe_de_teste()
    del sem_cenario["cenario"]
    api.golpe_da_semana = sem_cenario
    page.reload()
    page.get_by_role("button", name="👀 Ver como é o golpe").click()
    expect(page.locator("#btn-golpe-semana-treinar")).to_be_hidden()


def test_arquivo_de_verdade_esta_no_formato_certo(page, site):
    """O app aceita o arquivo publicado (o conteúdo é conferido no teste do backend)."""
    import json
    from conftest import RAIZ
    golpe = json.loads((RAIZ / "dados" / "golpe-da-semana.json").read_text(encoding="utf-8"))
    page.goto(f"{site}/index.html")
    assert page.evaluate("(g) => { const h = hojeNoCelular; window.hojeNoCelular = () => g.publicadoEm; "
                         "const ok = golpeValido(g); window.hojeNoCelular = h; return ok; }", golpe)
