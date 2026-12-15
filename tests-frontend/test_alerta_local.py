"""Detetive sem internet: conferência básica feita no próprio celular."""

import pytest
from playwright.sync_api import expect

from conftest import CENARIOS

# (mensagem, sinais esperados) — as mesmas regras do backend/verificacao.py
CASOS = [
    ("Faça um Pix de R$ 200 pra mim", {"pix"}),
    ("Me passa a chave Pix do seu filho", {"pix"}),
    ("Me diga o código que chegou por SMS", {"senha"}),
    ("Baixe o aplicativo de proteção para cancelar", {"app"}),
    ("Me manda uma selfie segurando o RG", {"documento"}),
    ("Oi, sou eu, troquei de número", {"numero_novo"}),
    ("Seu benefício será bloqueado hoje mesmo", {"pressa"}),
    ("Pague o boleto em bb-seguranca.xyz/login", {"link_imitacao", "pix"}),
    ("Veja as fotos em http://fotos-da-festa.top/album", {"link"}),
    ("Acesse http://192.168.10.5/banco", {"link_imitacao"}),
    # Sem alarme falso
    ("O banco nunca pede sua senha. Não informe o código a ninguém.", set()),
    ("Oi vó, tudo bem? Amanhã passo aí para o almoço.", set()),
    ("Acesse https://www.gov.br/inss para ver seu extrato", set()),
    ("Seu pedido foi entregue. Acompanhe em correios.com.br", set()),
    ("Consulta marcada no posto amanhã às 8h.", set()),
]


def _sinais(app, texto):
    return set(app.evaluate("(t) => sinaisLocais(t).map((s) => s.id)", texto))


@pytest.mark.parametrize("texto,esperado", CASOS)
def test_regras(app, texto, esperado):
    assert _sinais(app, texto) == esperado


def test_todo_golpe_do_simulador_tem_algum_sinal(app):
    sem_sinal = [c["id"] for c in CENARIOS if not _sinais(app, c["message"])]
    assert sem_sinal == [], f"cenários sem nenhum sinal na conferência básica: {sem_sinal}"


def _sem_internet(app, texto):
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.context.set_offline(True)
    expect(app.locator("#offline-banner")).to_be_visible()
    app.locator("#suspect-input").fill(texto)
    app.locator("#btn-analyze").click()
    expect(app.locator("#alerta-sem-internet")).to_be_visible()


def test_sinal_grave_vira_alerta_vermelho(app):
    _sem_internet(app, "Mãe, faz um Pix de R$ 850,00 pra mim, é urgente")
    alerta = app.locator("#alerta-sem-internet")
    expect(alerta).to_have_class("alert-box alert-danger")
    expect(alerta.locator("h3")).to_have_text("🚨 Cuidado: esta mensagem tem sinais de golpe")
    expect(alerta.locator("li")).to_have_text(["Pede Pix, transferência ou pagamento.",
                                               "Fala em pressa, bloqueio ou prazo curto."])
    expect(alerta).to_contain_text("não clique em links, não faça Pix e não passe códigos")
    expect(app.locator("#alerta-sem-internet-retomar")).to_contain_text("começa sozinha")
    app.context.set_offline(False)


def test_sem_sinais_avisa_que_nao_e_garantia(app, api):
    _sem_internet(app, "Oi vó, amanhã passo aí para o almoço.")
    alerta = app.locator("#alerta-sem-internet")
    expect(alerta.locator("h3")).to_have_text("📵 Sem internet: conferência básica")
    expect(alerta).to_contain_text("não quer dizer que a mensagem é segura")
    expect(alerta.locator("li")).to_have_count(0)
    app.context.set_offline(False)
    expect(app.locator("#detective-result .risk-badge")).to_be_visible()
    app.wait_for_timeout(300)
    assert ("analise_offline", "sem_sinais") in api.eventos()


def test_so_print_sem_internet(app):
    from test_tarja import PRINT
    app.get_by_role("button", name="2. Detetive de Mensagens").click()
    app.locator("#image-input").set_input_files(
        files=[{"name": "print.png", "mimeType": "image/png", "buffer": PRINT}])
    expect(app.locator("#tarja-canvas")).to_be_visible()
    app.context.set_offline(True)
    app.locator("#btn-analyze").click()
    expect(app.locator("#alerta-sem-internet h3")).to_have_text("📵 Você está sem internet")
    expect(app.locator("#alerta-sem-internet")).to_contain_text("não dá para ler o print")
    app.context.set_offline(False)


def test_saiu_do_detetive_nao_analisa_sozinho(app, api):
    _sem_internet(app, "Faz um Pix pra mim")
    app.evaluate("goHome()")
    app.context.set_offline(False)
    expect(app.locator("#offline-banner")).to_be_hidden()
    app.wait_for_timeout(800)
    assert api.corpos("/analisar") == []


def test_texto_da_mensagem_nao_vira_codigo(app):
    _sem_internet(app, '<img src=x onerror="window.invadiu=1"> faz um Pix')
    app.wait_for_timeout(300)
    assert app.evaluate("window.invadiu") is None
    assert app.locator("#alerta-sem-internet img").count() == 0
    app.context.set_offline(False)
