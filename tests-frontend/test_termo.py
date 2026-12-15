"""Termo de consentimento (docs/etica/termo-de-consentimento.html) e guia do CEP."""

import json

import pytest
from playwright.sync_api import expect

from conftest import OFICINA, RAIZ
from test_acessibilidade import verificar

PAGINA = "/docs/etica/termo-de-consentimento.html"
TERMO = (RAIZ / "docs/etica/termo-de-consentimento.html").read_text(encoding="utf-8")


@pytest.fixture
def termo(page, site):
    erros = []
    page.on("pageerror", lambda exc: erros.append(str(exc)))
    page.goto(f"{site}{PAGINA}")
    yield page
    assert erros == [], f"Erro de JavaScript: {erros}"


def test_duas_vias_e_o_numero_do_cartao_so_na_do_participante(termo):
    vias = termo.locator("article.via")
    expect(vias).to_have_count(2)
    participante, equipe = vias.nth(0), vias.nth(1)
    expect(participante.locator(".qual-via")).to_have_text("VIA DO PARTICIPANTE")
    expect(equipe.locator(".qual-via")).to_have_text("VIA DA EQUIPE")
    expect(participante).to_contain_text("Número do cartão")
    # a via que fica com a equipe (e tem o nome) não liga o nome ao número das respostas
    expect(equipe).not_to_contain_text("Número do cartão")
    # ids não se repetem na cópia
    ids = termo.evaluate("[...document.querySelectorAll('[id]')].map((e) => e.id)")
    assert len(ids) == len(set(ids))


def test_campos_valem_nas_duas_vias_e_ficam_guardados(termo):
    campo = termo.locator("article.via").nth(0).locator('[data-campo="pesquisador"]')
    campo.click()
    termo.wait_for_function("getSelection().toString() === '[nome do professor orientador]'")  # exemplo selecionado
    campo.type("Profa. Fulana de Tal")  # substitui o exemplo
    copia = termo.locator("article.via").nth(1).locator('[data-campo="pesquisador"]')
    expect(copia).to_have_text("Profa. Fulana de Tal")
    termo.reload()
    expect(termo.locator('[data-campo="pesquisador"]')).to_have_text(["Profa. Fulana de Tal"] * 2)
    guardado = json.loads(termo.evaluate("localStorage.getItem('termo-pet-campos')"))
    assert guardado == {"pesquisador": "Profa. Fulana de Tal"}


def test_campo_deixado_em_branco_volta_o_exemplo(termo):
    campo = termo.locator('[data-campo="caae"]').first
    campo.click()
    termo.wait_for_function("getSelection().toString() === '[número CAAE]'")
    termo.keyboard.press("Backspace")  # apaga o exemplo selecionado
    expect(campo).to_have_text("")
    termo.locator("h2").first.click()  # sai do campo sem escrever
    expect(termo.locator('[data-campo="caae"]')).to_have_text(["[número CAAE]"] * 2)


# Itens que um termo precisa ter (Resolução CNS 510/2016): se alguém tirar um, o teste avisa
ITENS_OBRIGATORIOS = {
    "justificativa e objetivos": "Por que esta pesquisa?",
    "procedimentos": "O que vou fazer, se aceitar?",
    "riscos": "Tem algum risco ou incômodo?",
    "benefícios": "O que eu ganho?",
    "liberdade de recusar e desistir": "desistir a qualquer momento",
    "retirada dos dados": "retirar as suas respostas",
    "sigilo": "nunca de uma pessoa",
    "ressarcimento": "ressarcido",
    "indenização": "indenização",
    "acesso aos resultados": "conta os resultados",
    "contato do pesquisador": 'data-campo="pesquisador_contato"',
    "contato do CEP": 'data-campo="cep_contato"',
    "aprovação (CAAE)": 'data-campo="caae"',
    "via para o participante": "Recebi uma via",
    "quem não sabe assinar": "digital",
}


@pytest.mark.parametrize("item", ITENS_OBRIGATORIOS)
def test_termo_tem_os_itens_obrigatorios(item):
    assert ITENS_OBRIGATORIOS[item] in TERMO, f"o termo perdeu o item: {item}"


def test_termo_descreve_o_teste_como_ele_e(termo):
    # Se o teste ou o questionário mudarem de tamanho, o termo precisa mudar junto
    expect(termo.locator("article.via").first).to_contain_text(f"{len(OFICINA['teste'])} mensagens")
    expect(termo.locator("article.via").first).to_contain_text(f"{len(OFICINA['sus'])} perguntas")


def test_impressao_esconde_as_instrucoes(termo):
    termo.emulate_media(media="print")
    expect(termo.locator(".instrucoes")).to_be_hidden()
    expect(termo.locator("article.via")).to_have_count(2)


def test_termo_sem_problemas_de_acessibilidade(termo):
    verificar(termo, "termo de consentimento")


def test_roteiro_do_mediador_aponta_para_o_termo():
    roteiro = (RAIZ / "mediador.html").read_text(encoding="utf-8")
    assert 'href="docs/etica/termo-de-consentimento.html"' in roteiro
