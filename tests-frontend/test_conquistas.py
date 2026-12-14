"""Link clicável no simulador e conquistas: selos, níveis e certificado."""

import math
import re

from playwright.sync_api import expect

from conftest import CENARIOS

TOTAL = len(CENARIOS)
COM_LINK = [n for n, sc in enumerate(CENARIOS) if re.search(r"https?://", sc["message"])]
SEM_LINK = [n for n in range(TOTAL) if n not in COM_LINK]
# Níveis proporcionais: um terço dos selos para Atento, dois terços para Protetor
ATENTO = math.ceil(TOTAL / 3)
PROTETOR = math.ceil(2 * TOTAL / 3)


def _opcao(cenario, segura):
    return next(i for i, op in enumerate(cenario["options"]) if op["isSafe"] == segura)


def _abrir_cenario(app, n):
    app.wait_for_function("scenarios.length > 0")
    app.evaluate(f"startSimulator({n})")
    expect(app.locator("#sim-progress")).to_have_text(f"Cenário {n + 1} de {TOTAL}")


def _responder(app, n, segura=True):
    app.locator("#sim-options .btn-option").nth(_opcao(CENARIOS[n], segura)).click()
    expect(app.locator("#screen-feedback")).to_be_visible()


def _treino_completo(app, erros=()):
    app.get_by_role("button", name="1. Simulador de Golpes").click()
    for n in range(TOTAL):
        _responder(app, n, segura=n not in erros)
        if n < TOTAL - 1:
            app.locator("#btn-next-scenario").click()


# ---------- Link do golpe no simulador ----------

def test_mensagens_com_link_mostram_link_sublinhado(app):
    assert COM_LINK, "nenhum cenário com link"
    for n in range(TOTAL):
        _abrir_cenario(app, n)
        expect(app.locator("#sim-message")).to_have_text(CENARIOS[n]["message"])
        expect(app.locator("#sim-message a.msg-link")).to_have_count(1 if n in COM_LINK else 0)


def test_tocar_no_link_e_cair_no_golpe(app, api):
    n = COM_LINK[0]
    sc = CENARIOS[n]
    _abrir_cenario(app, n)
    app.locator("#sim-message a.msg-link").click()
    expect(app.locator("#screen-feedback")).to_be_visible()
    expect(app.locator("#feedback-box")).to_have_class("alert-box alert-danger")
    expect(app.locator("#feedback-heading")).to_have_text("⚠️ Você tocou no link do golpe!")
    expect(app.locator("#feedback-summary")).to_have_text(sc["linkDica"])
    expect(app.locator("#novo-selo")).to_be_hidden()  # errou: sem selo
    assert app.evaluate(f"loadState().answers[{n}]") is False
    app.wait_for_timeout(200)
    assert ("simulador_link", "tocou") in api.eventos()
    assert ("simulador_resposta", "errada") in api.eventos()
    assert ("simulador_link", "nao_tocou") not in api.eventos()
    # O link não abre outra página
    assert app.url.endswith("/index.html")


def test_responder_sem_tocar_no_link_conta_nao_tocou(app, api):
    _abrir_cenario(app, COM_LINK[0])
    _responder(app, COM_LINK[0], segura=True)
    _abrir_cenario(app, SEM_LINK[0])
    _responder(app, SEM_LINK[0], segura=True)
    app.wait_for_timeout(200)
    assert api.eventos().count(("simulador_link", "nao_tocou")) == 1  # só o cenário com link
    assert ("simulador_link", "tocou") not in api.eventos()


# ---------- Selos e níveis ----------

def test_acertar_ganha_selo_uma_vez(app, api):
    sc = CENARIOS[0]
    _abrir_cenario(app, 0)
    _responder(app, 0, segura=True)
    expect(app.locator("#novo-selo")).to_be_visible()
    expect(app.locator("#novo-selo")).to_contain_text(f"Novo selo: {sc['selo']['nome']}!")
    assert app.evaluate("loadState().selos") == {sc["id"]: True}
    assert sc["selo"]["nome"] in app.evaluate("lastFeedbackSpeech")

    # Acertar de novo o mesmo cenário não repete o aviso
    _abrir_cenario(app, 0)
    _responder(app, 0, segura=True)
    expect(app.locator("#novo-selo")).to_be_hidden()


def test_niveis_proporcionais_ao_total(app):
    def nivel(ganhos, total):
        return app.evaluate(f"nivelPara({ganhos}, {total}).nome")
    # Com 9 cenários: 3, 6 e 9 selos (como no começo do projeto)
    assert [nivel(g, 9) for g in (0, 2, 3, 5, 6, 8, 9)] == [
        "Iniciante", "Iniciante", "Atento", "Atento", "Protetor", "Protetor", "Guardião Digital"]
    # Com 14: 5, 10 e 14
    assert [nivel(g, 14) for g in (4, 5, 9, 10, 13, 14)] == [
        "Iniciante", "Atento", "Atento", "Protetor", "Protetor", "Guardião Digital"]
    assert nivel(0, 0) == "Iniciante"


def test_sobe_de_nivel(app):
    for n in range(ATENTO - 1):
        _abrir_cenario(app, n)
        _responder(app, n)
    expect(app.locator("#novo-selo")).not_to_contain_text("subiu")
    _abrir_cenario(app, ATENTO - 1)
    _responder(app, ATENTO - 1)
    expect(app.locator("#novo-selo")).to_contain_text("Você subiu para o nível 👀 Atento.")


def test_tela_de_conquistas(app):
    expect(app.locator("#btn-conquistas")).to_have_text(f"🏅 Minhas conquistas: 🌱 Iniciante (0 de {TOTAL} selos)")
    for n in range(ATENTO):
        _abrir_cenario(app, n)
        _responder(app, n)
    app.get_by_role("button", name="🏠 Voltar ao Início").click()
    expect(app.locator("#btn-conquistas")).to_have_text(f"🏅 Minhas conquistas: 👀 Atento ({ATENTO} de {TOTAL} selos)")

    app.locator("#btn-conquistas").click()
    expect(app.locator("#screen-conquistas")).to_be_visible()
    expect(app.locator("#nivel-nome")).to_have_text("Atento")
    expect(app.locator("#nivel-contagem")).to_have_text(f"{ATENTO} de {TOTAL} selos")
    expect(app.locator("#nivel-proximo")).to_have_text(f"Faltam {PROTETOR - ATENTO} selos para o nível 🛡️ Protetor.")
    expect(app.locator("#selos-grade li")).to_have_count(TOTAL)
    expect(app.locator("#selos-grade li.selo-ganho")).to_have_count(ATENTO)
    expect(app.locator("#selos-grade li").nth(0)).to_contain_text(CENARIOS[0]["selo"]["nome"])
    expect(app.locator("#selos-grade li").nth(ATENTO)).to_contain_text("🔒 Ainda não")
    # Certificado só depois do treino completo
    expect(app.locator("#btn-abrir-certificado")).to_be_hidden()
    expect(app.locator("#certificado-dica")).to_be_visible()


def test_selo_de_cenario_apagado_nao_conta(app):
    app.evaluate("saveState({ selos: { 'cenario-que-saiu': true, '%s': true } })" % CENARIOS[0]["id"])
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    expect(app.locator("#btn-conquistas")).to_contain_text(f"(1 de {TOTAL} selos)")


# ---------- Fim do treino e certificado ----------

def test_treino_completo_guardiao_e_certificado(app, api):
    _treino_completo(app)
    expect(app.locator("#score-number")).to_have_text(f"Você acertou {TOTAL} de {TOTAL}")
    expect(app.locator("#score-nivel")).to_have_text(f"Seu nível: 🏆 Guardião Digital ({TOTAL} de {TOTAL} selos)")
    assert app.evaluate("loadState().treinoConcluido") is True

    app.get_by_role("button", name="🎓 Gerar meu certificado").click()
    expect(app.locator("#screen-certificado")).to_be_visible()
    app.locator("#cert-nome").fill("  Maria   da Silva  ")
    app.get_by_role("button", name="🎓 Criar certificado").click()
    expect(app.locator("#cert-resultado")).to_be_visible(timeout=30_000)  # desenhar a imagem é lento em máquina ocupada
    app.wait_for_function("document.getElementById('cert-imagem').naturalWidth === 1200", timeout=30_000)
    expect(app.locator("#cert-baixar")).to_have_attribute("href", re.compile(r"^blob:"))
    expect(app.locator("#cert-baixar")).to_have_attribute("download", "certificado-escudo-digital.png")
    assert app.evaluate("loadState().certNome") == "Maria da Silva"
    app.wait_for_timeout(200)
    assert ("certificado", None) in api.eventos()
    # O nome não vai para o servidor
    assert all("Maria" not in str(corpo) for _, corpo in api.pedidos)

    # Na próxima vez o nome já vem preenchido
    app.get_by_role("button", name="🏅 Ver minhas conquistas").click()
    expect(app.locator("#btn-abrir-certificado")).to_be_visible()
    app.locator("#btn-abrir-certificado").click()
    expect(app.locator("#cert-nome")).to_have_value("Maria da Silva")
    expect(app.locator("#cert-resultado")).to_be_hidden()


def test_certificado_sem_nome_e_com_erros(app):
    ganhos = PROTETOR - 1  # um selo antes de Protetor
    _treino_completo(app, erros=set(range(TOTAL - ganhos)))
    expect(app.locator("#score-nivel")).to_have_text(f"Seu nível: 👀 Atento ({ganhos} de {TOTAL} selos)")
    app.get_by_role("button", name="🎓 Gerar meu certificado").click()
    app.get_by_role("button", name="🎓 Criar certificado").click()
    app.wait_for_function("document.getElementById('cert-imagem').naturalWidth === 1200", timeout=30_000)
    assert app.evaluate("loadState().certNome") == ""


def test_desenho_do_certificado_tem_os_textos(app):
    app.evaluate("saveState({ treinoConcluido: true })")
    textos = app.evaluate("""() => {
        const escritos = [];
        const original = CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText = function (t, ...r) { escritos.push(t); return original.call(this, t, ...r); };
        desenharCertificado('Ana');
        CanvasRenderingContext2D.prototype.fillText = original;
        return escritos;
    }""")
    assert "CERTIFICADO" in textos
    assert "Ana" in textos
    assert any(t.startswith("Nível: 🌱 Iniciante") for t in textos)
    assert any("PET-IEG / UFOPA" in t for t in textos)
    assert any(t.startswith("Santarém-PA, ") for t in textos)
