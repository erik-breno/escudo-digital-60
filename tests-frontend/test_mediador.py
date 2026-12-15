"""Material do mediador: roteiro (mediador.html) e cartões dos participantes."""

import re
import sys

import pytest
from playwright.sync_api import expect

from conftest import RAIZ
from test_acessibilidade import verificar

sys.path.insert(0, str(RAIZ / "ferramentas"))
import gerar_cartoes  # noqa: E402

APP = (RAIZ / "index.html").read_text(encoding="utf-8") + "".join(
    p.read_text(encoding="utf-8") for p in (RAIZ / "js").glob("*.js"))
ROTEIRO = (RAIZ / "mediador.html").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Roteiro
# ---------------------------------------------------------------------------
def test_tempos_somam_certo(page, site):
    page.goto(f"{site}/mediador.html")
    partes = page.locator("section.parte")
    minutos = [int(m) for m in partes.evaluate_all("(ps) => ps.map((p) => p.dataset.minutos)")]
    rotulos = partes.locator(".tempo").all_text_contents()
    assert rotulos == [f"{m} min" for m in minutos], "o tempo escrito na parte difere do data-minutos"
    tabela = [int(t) for t in page.locator("#tabela-tempos td.min").all_text_contents()]
    assert tabela == minutos, "a tabela de resumo difere das partes"
    total = sum(minutos)
    expect(page.locator("#minutos-total")).to_have_text(str(total))
    horas, resto = divmod(total, 60)
    expect(page.locator("#tempo-total")).to_have_text(f"{horas} hora e {resto} minutos")


def test_roteiro_sem_problemas_de_acessibilidade(page, site):
    page.goto(f"{site}/mediador.html")
    verificar(page, "roteiro do mediador")


# Botões citados no roteiro: se mudarem no app, o roteiro precisa mudar junto
BOTOES_CITADOS = [
    "Participo de uma oficina do PET", "📝 Teste ANTES da oficina", "🎓 Teste DEPOIS da oficina",
    "1. Simulador de Golpes", "3. Emergência e Telefones", "📋 Testar com um exemplo de golpe",
    "Atender e ouvir a ligação", "🎯 Treinar só os que errei", "Gerar meu certificado",
    "📢 Golpe da semana", "Como instalar", "✅ Sim, aceitei participar", "Não quero participar",
]


@pytest.mark.parametrize("texto", BOTOES_CITADOS)
def test_botoes_citados_existem_no_app(texto):
    assert texto in ROTEIRO, f"{texto!r} não está mais no roteiro: tire da lista do teste"
    assert texto in APP, f"o roteiro cita {texto!r}, que não existe mais no app"


def test_comando_dos_cartoes_no_roteiro_funciona(tmp_path):
    comando = re.search(r"python ferramentas/gerar_cartoes\.py ([^<]+)</code>", ROTEIRO).group(1).split()
    assert gerar_cartoes.main([*comando, "--saida", str(tmp_path / "c.html")]) == 0


# ---------------------------------------------------------------------------
# Cartões
# ---------------------------------------------------------------------------
def gerar(tmp_path, *args):
    saida = tmp_path / "cartoes.html"
    codigo = gerar_cartoes.main([*args, "--saida", str(saida)])
    return codigo, saida


def test_endereco_do_qr_traz_codigo_e_numero():
    assert gerar_cartoes.endereco_do_cartao("cras-nova-2027", 7) == (
        "https://erik-breno.github.io/escudo-digital-60/?oficina=CRAS-NOVA-2027&participante=7")


def test_cartoes_numerados_oito_por_folha(tmp_path, page):
    codigo, saida = gerar(tmp_path, "--oficina", "cras-nova-2027", "--quantidade", "10", "--inicio", "5")
    assert codigo == 0
    page.goto(saida.as_uri())
    expect(page.locator(".folha")).to_have_count(2)
    expect(page.locator(".folha").first.locator(".cartao")).to_have_count(8)
    expect(page.locator(".cartao .numero")).to_have_text([str(n) for n in range(5, 15)])
    expect(page.locator(".cartao .codigo").first).to_have_text("CRAS-NOVA-2027")
    expect(page.locator(".cartao svg.qr")).to_have_count(10)
    # Os cartões não têm espaço para nome
    assert "nome" not in page.locator(".folha").first.inner_text().lower()
    # O aviso "Para imprimir" não sai no papel
    page.emulate_media(media="print")
    expect(page.locator(".instrucoes")).to_be_hidden()


@pytest.mark.parametrize("args", [
    ["--oficina", "x"],                                   # código curto demais
    ["--oficina", "CRAS NOVA"],                           # espaço
    ["--oficina", "CRAS-1", "--quantidade", "0"],
    ["--oficina", "CRAS-1", "--quantidade", "201"],
    ["--oficina", "CRAS-1", "--quantidade", "10", "--inicio", "995"],  # passaria de 999
])
def test_entradas_invalidas(tmp_path, args):
    codigo, saida = gerar(tmp_path, *args)
    assert codigo == 2 and not saida.exists()
