"""Acessibilidade automática (WCAG 2.2, níveis A e AA) com o axe-core.

Abre cada tela do app, nos temas claro, escuro e alto contraste, e roda o
axe-core (o mesmo motor do Lighthouse). Qualquer problema faz o teste falhar,
com a regra, o elemento e o link explicando como corrigir.

O axe encontra cerca de metade dos problemas de acessibilidade: contraste,
nomes de botões, rótulos, estrutura. Não substitui o teste com pessoas idosas.
"""

from pathlib import Path

import axe_playwright_python
import pytest
from playwright.sync_api import expect

from conftest import CENARIOS, OFICINA, golpe_de_teste, preparar_pagina

LIGACAO = next(i for i, c in enumerate(CENARIOS) if "ligacao" in c)

AXE_JS = (Path(axe_playwright_python.__file__).parent / "axe.min.js").read_text(encoding="utf-8")
REGRAS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"]


def verificar(page, onde):
    """Roda o axe na tela visível e falha com um relatório legível."""
    page.wait_for_timeout(450)  # fim das animações de entrada (contraste correto)
    if not page.evaluate("typeof axe !== 'undefined'"):
        page.evaluate(AXE_JS)
    resultado = page.evaluate(
        "(regras) => axe.run(document, { runOnly: { type: 'tag', values: regras }, resultTypes: ['violations'] })",
        REGRAS,
    )
    problemas = []
    for v in resultado["violations"]:
        alvos = [", ".join(n["target"]) for n in v["nodes"][:4]]
        detalhe = v["nodes"][0].get("failureSummary", "").replace("\n", " ")[:300]
        problemas.append(f"- [{v['impact']}] {v['id']}: {v['help']}\n    elementos: {alvos}\n"
                         f"    {detalhe}\n    {v['helpUrl']}")
    assert not problemas, f"Acessibilidade ({onde}):\n" + "\n".join(problemas)


# Cada tela: (nome, função que leva o app até ela)
def _inicio(page):
    expect(page.locator("#screen-home")).to_be_visible()


def _simulador(page):
    page.evaluate("startSimulator(1)")  # cenário com link
    expect(page.locator("#screen-sim")).to_be_visible()


def _resultado_com_selo(page):
    page.evaluate("startSimulator(0)")
    certa = next(i for i, op in enumerate(CENARIOS[0]["options"]) if op["isSafe"])
    page.locator("#sim-options .btn-option").nth(certa).click()
    expect(page.locator("#novo-selo")).to_be_visible()


def _fim_do_treino(page):
    page.evaluate(f"startSimulator({len(CENARIOS) - 1})")
    page.locator("#sim-options .btn-option").first.click()
    expect(page.locator("#score-box")).to_be_visible()


def _golpe_da_semana_aberto(page):
    page.get_by_role("button", name="👀 Ver como é o golpe").click()
    expect(page.locator("#golpe-semana-detalhes")).to_be_visible()


def _ligacao(page):
    page.evaluate(f"startSimulator({LIGACAO})")
    expect(page.locator("#sim-ligacao")).to_be_visible()


def _revisao(page):
    page.evaluate(f"saveState({{ errados: {{ '{CENARIOS[0]['id']}': true }} }})")
    page.evaluate("iniciarRevisao()")
    expect(page.locator("#sim-progress")).to_have_text("Revisão 1 de 1")


def _fim_da_revisao(page):
    _revisao(page)
    page.locator("#sim-options .btn-option").first.click()
    expect(page.locator("#score-titulo")).to_have_text("🎯 Fim da revisão!")


def _detetive_com_resultado(page):
    page.evaluate("showScreen('screen-detective')")
    page.locator("#suspect-input").fill("Mãe, troquei de número. Faz um Pix urgente pra mim?")
    page.get_by_role("button", name="🔎 Analisar Agora").click()
    expect(page.locator("#detective-result")).to_be_visible()
    expect(page.locator("#detective-result .risk-badge")).to_be_visible()


def _detetive_sem_internet(page):
    page.evaluate("showScreen('screen-detective')")
    page.context.set_offline(True)
    page.locator("#suspect-input").fill("Mãe, troquei de número. Faz um Pix urgente pra mim?")
    page.get_by_role("button", name="🔎 Analisar Agora").click()
    expect(page.locator("#alerta-sem-internet")).to_be_visible()


def _aviso_versao_nova(page):
    page.evaluate("mostrarAvisoVersaoNova()")
    expect(page.locator("#versao-banner")).to_be_visible()


def _detetive_com_print(page):
    from test_tarja import PRINT, passar_o_dedo
    page.evaluate("showScreen('screen-detective')")
    page.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PRINT}])
    expect(page.locator("#tarja-canvas")).to_be_visible()
    page.wait_for_function("document.getElementById('tarja-canvas').width === 600")
    passar_o_dedo(page)
    expect(page.locator("#tarja-status")).to_contain_text("1 tarja")


def _emergencia(page):
    page.evaluate("showScreen('screen-emergency')")
    expect(page.locator("#screen-emergency")).to_be_visible()


def _conquistas(page):
    page.evaluate("saveState({ selos: { '%s': true }, treinoConcluido: true })" % CENARIOS[0]["id"])
    page.evaluate("abrirConquistas()")
    expect(page.locator("#screen-conquistas")).to_be_visible()


def _certificado(page):
    page.evaluate("saveState({ treinoConcluido: true })")
    page.evaluate("abrirCertificado()")
    page.get_by_role("button", name="🎓 Criar certificado").click()
    expect(page.locator("#cert-resultado")).to_be_visible(timeout=30_000)  # desenhar a imagem é lento em máquina ocupada


def _instalar(page):
    page.evaluate("abrirInstalar()")
    expect(page.locator("#screen-instalar")).to_be_visible()


def _qr_tela_cheia(page):
    _instalar(page)
    page.evaluate("abrirQrTelaCheia()")
    expect(page.locator("#qr-tela-cheia")).to_be_visible()


def _oficina_entrada_com_erro(page):
    page.evaluate("abrirOficina()")
    page.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    expect(page.locator("#oficina-erro")).to_be_visible()


def _oficina_teste(page):
    page.evaluate("abrirOficina('TESTE-1')")
    page.locator("#oficina-participante").fill("5")
    page.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    page.get_by_role("button", name="✅ Sim, aceitei participar").click()
    expect(page.locator("#screen-teste")).to_be_visible()


def _oficina_consentimento(page):
    page.evaluate("abrirOficina('TESTE-1')")
    page.locator("#oficina-participante").fill("6")
    page.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    expect(page.locator("#screen-consentimento")).to_be_visible()


def _oficina_sus(page):
    _oficina_teste(page)
    for item in OFICINA["teste"]:
        page.locator(".teste-opcoes").get_by_role("button", name="🤔 Não sei").click()
    page.evaluate("iniciarSus()")
    page.locator(".sus-opcoes .btn-option").first.click()  # mostra o "Pergunta anterior"
    expect(page.locator("#screen-sus")).to_be_visible()


TELAS = {
    "inicio": _inicio,
    "golpe-da-semana-aberto": _golpe_da_semana_aberto,
    "simulador": _simulador,
    "simulador-ligacao": _ligacao,
    "resultado-com-selo": _resultado_com_selo,
    "fim-do-treino": _fim_do_treino,
    "revisao-dos-errados": _revisao,
    "fim-da-revisao": _fim_da_revisao,
    "detetive-com-resultado": _detetive_com_resultado,
    "detetive-com-print": _detetive_com_print,
    "detetive-sem-internet": _detetive_sem_internet,
    "aviso-versao-nova": _aviso_versao_nova,
    "emergencia": _emergencia,
    "conquistas": _conquistas,
    "certificado": _certificado,
    "instalar": _instalar,
    "qr-tela-cheia": _qr_tela_cheia,
    "oficina-entrada-com-erro": _oficina_entrada_com_erro,
    "oficina-consentimento": _oficina_consentimento,
    "oficina-teste": _oficina_teste,
    "oficina-questionario": _oficina_sus,
}


@pytest.mark.parametrize("tema", ["claro", "escuro", "alto-contraste"])
@pytest.mark.parametrize("tela", list(TELAS))
def test_tela_sem_problemas_de_acessibilidade(browser, site, api, tela, tema):
    contexto = browser.new_context(
        color_scheme="dark" if tema == "escuro" else "light",
        viewport={"width": 390, "height": 844},
        service_workers="block",
        locale="pt-BR",
    )
    page = contexto.new_page()
    try:
        api.golpe_da_semana = golpe_de_teste()  # o início sempre com o aviso
        erros = preparar_pagina(page, api)
        if tema == "alto-contraste":
            page.add_init_script(
                "localStorage.setItem('escudo-digital-60', JSON.stringify({ highContrast: true }))")
        page.goto(f"{site}/index.html")
        page.wait_for_function("scenarios.length > 0")
        TELAS[tela](page)
        verificar(page, f"{tela}, tema {tema}")
        assert erros == []
    finally:
        contexto.close()


def test_tamanho_de_letra_maximo_nao_quebra(app):
    # Letra no tamanho máximo (botão "Letra") continua sem problemas
    app.evaluate("applyFontLevel(2)")
    verificar(app, "início com letra grande")
    app.evaluate("startSimulator(1)")
    verificar(app, "simulador com letra grande")
