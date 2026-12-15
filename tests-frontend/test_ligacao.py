"""Cenários de ligação do simulador (falsa central e voz clonada)."""

import pytest
from playwright.sync_api import expect

from conftest import CENARIOS

LIGACOES = [i for i, c in enumerate(CENARIOS) if "ligacao" in c]
MENSAGEM = next(i for i, c in enumerate(CENARIOS) if "ligacao" not in c)


def test_ha_ligacoes_de_banco_e_de_voz_clonada():
    ids = {CENARIOS[i]["id"] for i in LIGACOES}
    assert {"ligacao-falsa-central", "voz-clonada-neto"} <= ids


@pytest.mark.parametrize("idx", LIGACOES)
def test_tela_de_ligacao_com_a_fala_escrita(app, idx):
    sc = CENARIOS[idx]
    app.evaluate(f"startSimulator({idx})")
    expect(app.locator("#sim-ligacao")).to_be_visible()
    expect(app.locator("#sim-ligacao")).to_contain_text("Ligação recebida")
    expect(app.locator("#sim-phone")).to_have_attribute("aria-label", "Simulação de ligação no celular")
    expect(app.locator("#sim-hora")).to_be_hidden()
    expect(app.locator("#sim-sender")).to_have_text(sc["sender"])
    expect(app.locator("#sim-subsender")).to_have_text(sc["subsender"])
    # A fala aparece escrita, para quem não ouve bem ou está sem som
    expect(app.locator("#sim-message")).to_have_text(sc["message"])
    expect(app.locator("#sim-audio-btn")).to_have_text("🔊 Ouvir a explicação desta tela")


def test_atender_toca_a_fala_na_voz_do_golpista(app, api):
    idx = LIGACOES[0]
    app.evaluate(f"startSimulator({idx})")
    app.get_by_role("button", name="📞 Atender e ouvir a ligação").click()
    app.wait_for_timeout(500)
    # A fala vai na voz do golpista (já pedida ao abrir a tela, para tocar logo)
    falas = [c for c in api.corpos("/falar/preparar") if "Ricardo" in c["text"]]
    assert falas and all(c.get("voz") == CENARIOS[idx]["ligacao"]["voz"] for c in falas)


def test_explicacao_da_tela_usa_a_voz_normal_e_nao_le_a_fala(app, api):
    app.evaluate(f"startSimulator({LIGACOES[0]})")
    app.locator("#sim-audio-btn").click()
    app.wait_for_timeout(500)
    explicacao = [c for c in api.corpos("/falar/preparar") if "Toque em Atender" in c["text"]]
    assert explicacao and all("voz" not in c for c in explicacao)
    assert all("Ricardo" not in c["text"] for c in explicacao)


def test_volta_ao_modo_mensagem_no_cenario_seguinte(app):
    app.evaluate(f"startSimulator({LIGACOES[0]})")
    expect(app.locator("#sim-ligacao")).to_be_visible()
    app.evaluate(f"startSimulator({MENSAGEM})")
    expect(app.locator("#sim-ligacao")).to_be_hidden()
    expect(app.locator("#sim-hora")).to_be_visible()
    expect(app.locator("#sim-phone")).to_have_attribute("aria-label", "Simulação de mensagem no celular")
    expect(app.locator("#sim-audio-btn")).to_have_text("🔊 Ouvir esta mensagem em voz alta")


@pytest.mark.parametrize("idx", LIGACOES)
def test_responder_a_ligacao_marca_os_sinais(app, idx):
    sc = CENARIOS[idx]
    app.evaluate(f"startSimulator({idx})")
    certa = next(i for i, op in enumerate(sc["options"]) if op["isSafe"])
    app.locator("#sim-options .btn-option").nth(certa).click()
    expect(app.locator("#screen-feedback")).to_be_visible()
    expect(app.locator("#feedback-box")).to_have_class("alert-box alert-success")
    marcas = app.locator("#feedback-signals-text mark.signal")
    expect(marcas).to_have_count(len(sc["highlights"]))
