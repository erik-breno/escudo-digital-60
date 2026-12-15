"""Painel do PET (painel/): relatório de uso e das oficinas em gráficos.

O servidor é simulado: só responde com a senha certa no cabeçalho
Authorization (nunca no endereço).
"""

import random
import sys
from collections import Counter
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect

from conftest import API, CORS, OFICINA, RAIZ
from test_acessibilidade import verificar

# O cálculo da concordância vem do próprio servidor: se o formato mudar lá, o teste acusa aqui
sys.path.insert(0, str(RAIZ / "backend"))
import estatisticas as estat_servidor  # noqa: E402

SENHA = "senha-de-teste-123"
ITENS = [t["id"] for t in OFICINA["teste"]]


def dados_de_uso(dias=20):
    hoje = date(2027, 3, 20)
    aleatorio = random.Random(7)
    por_dia = {}
    for i in range(dias):
        d = (hoje - timedelta(days=dias - 1 - i)).isoformat()
        if i == 5:
            continue  # um dia sem nenhum uso: o painel completa com zero
        por_dia[d] = {
            "app_aberto": aleatorio.randint(5, 40),
            "analise:alto": aleatorio.randint(0, 6),
            "analise:medio": aleatorio.randint(0, 4),
            "analise:baixo": aleatorio.randint(0, 3),
            "simulador_resposta:certa": aleatorio.randint(5, 30),
            "simulador_resposta:errada": aleatorio.randint(1, 10),
            "simulador_link:tocou": aleatorio.randint(0, 3),
            "simulador_link:nao_tocou": aleatorio.randint(2, 8),
            "avaliacao:certa_alto": aleatorio.randint(0, 3),
            "avaliacao:errada_alto": aleatorio.randint(0, 1),
            "avaliacao:certa_medio": aleatorio.randint(0, 2),
            "avaliacao:errada_medio": aleatorio.randint(0, 1),
            "avaliacao:certa_baixo": aleatorio.randint(0, 1),
            "avaliacao:errada_baixo": aleatorio.randint(0, 1),
        }
    return montar_uso(por_dia)


def montar_uso(por_dia):
    """Resposta de /estatisticas, como o servidor monta (com a concordância)."""
    total = {}
    for contagem in por_dia.values():
        for k, v in contagem.items():
            total[k] = total.get(k, 0) + v
    dias_ord = sorted(por_dia)
    return {"desde": dias_ord[0] if dias_ord else None, "ate": dias_ord[-1] if dias_ord else None,
            "total": total, "por_dia": por_dia,
            "concordancia": estat_servidor.concordancia({d: Counter(c) for d, c in por_dia.items()})}


def pct_br(v):
    """Como o painel escreve uma porcentagem (pt-BR, até 1 casa)."""
    return f"{v:.1f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def relatorio_oficina(n=12):
    aleatorio = random.Random(3)
    participantes = []
    for p in range(1, n + 1):
        pre = aleatorio.choice([25.0, 37.5, 50.0, 62.5])
        pos = min(100.0, pre + aleatorio.choice([0.0, 12.5, 25.0, 37.5]))
        if p == n:
            pos = None  # foi embora antes do teste depois
        participantes.append({
            "oficina": "CRAS-TESTE", "participante": p,
            "pre_respondidas": 8, "pre_acertos": int(pre / 12.5), "pre_links": 1, "pre_pct": pre,
            "pos_respondidas": 0 if pos is None else 8, "pos_acertos": 0 if pos is None else int(pos / 12.5),
            "pos_links": 0, "pos_pct": pos, "ganho_pct": None if pos is None else pos - pre,
            "sus": None if pos is None else aleatorio.choice([55.0, 67.5, 72.5, 80.0, 85.0, 92.5]),
        })
    pares = [p for p in participantes if p["pos_pct"] is not None]
    def media(xs):
        return round(sum(xs) / len(xs), 1) if xs else None
    return {
        "itens_no_teste": len(ITENS), "itens_com_link": 3,
        "resumo": {
            "participantes": n, "pre_completos": n, "pos_completos": len(pares), "pre_e_pos_completos": len(pares),
            "media_pre_pct": media([p["pre_pct"] for p in participantes]),
            "media_pos_pct": media([p["pos_pct"] for p in pares]),
            "ganho_medio_pct": media([p["ganho_pct"] for p in pares]),
            "sus_respondidos": len(pares), "media_sus": media([p["sus"] for p in pares]),
            "pre_taxa_cliques_link_pct": 33.3, "pos_taxa_cliques_link_pct": 8.3,
        },
        "participantes": participantes,
        "itens": [{"item": it, "golpe": True, "pre_respostas": n, "pos_respostas": n - 1,
                   "pre_acerto_pct": 30.0 + 5 * i, "pos_acerto_pct": 70.0 + 3 * i,
                   "pre_nao_sei": 2, "pos_nao_sei": 0} for i, it in enumerate(ITENS)],
    }


def diagnostico_pronto():
    return {"banco": "supabase", "pronto": True, "oficinas_ativas": ["CRAS-NOVA-2027", "UBS-CENTRO"], "verificacoes": [
        {"id": "endereco", "situacao": "ok", "titulo": "Endereço do projeto", "detalhe": "abcdefgh.supabase.co"},
        {"id": "chave", "situacao": "ok", "titulo": "Chave do Supabase", "detalhe": "É a chave secreta, como deve ser."},
        {"id": "oficinas", "situacao": "ok", "titulo": "Oficinas ativas", "detalhe": "CRAS-NOVA-2027, UBS-CENTRO"},
    ]}


def diagnostico_com_problemas():
    return {"banco": "supabase", "pronto": False, "oficinas_ativas": [], "verificacoes": [
        {"id": "endereco", "situacao": "ok", "titulo": "Endereço do projeto", "detalhe": "abcdefgh.supabase.co"},
        {"id": "chave", "situacao": "erro", "titulo": "Chave do Supabase",
         "detalhe": "SUPABASE_SERVICE_KEY é a chave PÚBLICA (publishable ou anon). Troque pela chave SECRETA."},
        {"id": "tabela_oficina_sus", "situacao": "erro", "titulo": "Tabela oficina_sus",
         "detalhe": "A tabela oficina_sus não existe no banco. Rode o arquivo backend/supabase/schema.sql inteiro."},
        {"id": "oficinas", "situacao": "aviso", "titulo": "Oficinas ativas", "detalhe": "Nenhuma oficina ativa."},
    ]}


class ServidorDoPainel:
    def __init__(self):
        self.uso = dados_de_uso()
        self.oficina = relatorio_oficina()
        self.oficina_status = 200
        self.diagnostico = diagnostico_pronto()  # None = servidor antigo, sem /diagnostico
        self.pedidos = []

    def atender(self, route):
        req = route.request
        if req.method == "OPTIONS":
            return route.fulfill(status=204, headers={**CORS, "Access-Control-Allow-Headers": "Content-Type, Authorization"})
        self.pedidos.append((req.url, req.headers.get("authorization")))
        if req.headers.get("authorization") != f"Bearer {SENHA}" or "token=" in req.url:
            return route.fulfill(status=404, json={"detail": "Not Found"}, headers=CORS)
        caminho = req.url[len(API):]
        if caminho.startswith("/oficina/relatorio?formato="):
            return route.fulfill(status=200, body="\ufeffoficina;participante\n", headers={**CORS, "Content-Type": "text/csv"})
        if caminho.startswith("/estatisticas?formato=concordancia"):
            return route.fulfill(status=200, body="\ufeffmes;nivel\n", headers={**CORS, "Content-Type": "text/csv"})
        if caminho.startswith("/estatisticas?formato=csv"):
            return route.fulfill(status=200, body="\ufeffdia;app_aberto\n2027-03-20;5\n",
                                 headers={**CORS, "Content-Type": "text/csv; charset=utf-8",
                                          # como no servidor real: o navegador não pode ler este cabeçalho
                                          "Content-Disposition": 'attachment; filename="escudo-digital-uso.csv"'})
        if caminho.startswith("/estatisticas"):
            return route.fulfill(status=200, json=self.uso, headers=CORS)
        if caminho == "/diagnostico" and self.diagnostico is not None:
            return route.fulfill(status=200, json=self.diagnostico, headers=CORS)
        if caminho.startswith("/oficina/relatorio"):
            if self.oficina_status != 200:
                return route.fulfill(status=self.oficina_status, json={"detail": "O Modo Oficina não está disponível neste servidor."}, headers=CORS)
            return route.fulfill(status=200, json=self.oficina, headers=CORS)
        return route.fulfill(status=404, json={"detail": "Not Found"}, headers=CORS)


@pytest.fixture
def servidor():
    return ServidorDoPainel()


@pytest.fixture
def painel(page, site, servidor):
    erros = []
    page.on("pageerror", lambda exc: erros.append(str(exc)))
    page.route(f"{API}/**", servidor.atender)
    page.goto(f"{site}/painel/")
    yield page
    assert erros == [], f"Erro de JavaScript: {erros}"


def entrar(page, senha=SENHA):
    # O Chrome instalado no computador trava o Playwright ao digitar em campo de
    # senha (gerenciador de senhas); o valor é posto direto no campo.
    page.locator("#senha").evaluate("(campo, valor) => { campo.value = valor; }", senha)
    page.locator("#entrar").evaluate("(form) => form.requestSubmit()")


def test_senha_errada_nao_mostra_nada(painel, servidor):
    entrar(painel, "senha-errada")
    expect(painel.locator("#erro")).to_contain_text("Senha errada")
    expect(painel.locator("#painel")).to_be_hidden()
    expect(painel.locator("#entrar")).to_be_visible()


def test_senha_vai_no_cabecalho_nunca_no_endereco(painel, servidor):
    entrar(painel)
    expect(painel.locator("#painel")).to_be_visible()
    assert servidor.pedidos
    for url, auth in servidor.pedidos:
        assert SENHA not in url and "token" not in url
        assert auth == f"Bearer {SENHA}"


def test_numeros_do_uso(painel, servidor):
    entrar(painel)
    t = servidor.uso["total"]
    numeros = painel.locator("#uso-numeros .numero")
    expect(numeros.nth(0)).to_contain_text(f"{t['app_aberto']}Aberturas do app")
    analises = t["analise:alto"] + t["analise:medio"] + t["analise:baixo"]
    expect(numeros.nth(1)).to_contain_text(f"{analises}Análises no Detetive")
    expect(painel.locator("#uso-periodo")).to_have_text("De 01/03/2027 a 20/03/2027.")


def test_dia_sem_uso_entra_com_zero_na_tabela(painel):
    entrar(painel)
    fig = painel.locator("#fig-uso-dia")
    fig.get_by_text("Ver os números em tabela").click()
    linhas = fig.locator("tbody tr")
    expect(linhas).to_have_count(20)
    expect(linhas.nth(5)).to_have_text("06/03/202700")


def test_graficos_da_oficina(painel, servidor):
    entrar(painel)
    expect(painel.locator("#oficina-numeros .numero").nth(0)).to_contain_text("12Participantes")
    expect(painel.locator("#oficina-numeros")).to_contain_text("+22,7 pts")
    expect(painel.locator("#fig-perguntas svg")).to_be_visible()
    # Quem não fez o teste depois fica fora do gráfico antes → depois
    painel.locator("#fig-participantes").get_by_text("Ver os números em tabela").click()
    expect(painel.locator("#fig-participantes tbody tr")).to_have_count(11)
    expect(painel.locator("#fig-sus svg")).to_contain_text("referência 68")


def test_dica_ao_passar_o_mouse(painel):
    entrar(painel)
    barra = painel.locator("#fig-perguntas svg path[data-dica]").first
    barra.scroll_into_view_if_needed()
    barra.hover()
    dica = painel.locator("#dica")
    expect(dica).to_be_visible()
    expect(dica).to_contain_text("Antes: 30%")


def test_baixar_imagem_png(painel):
    entrar(painel)
    with painel.expect_download() as baixado:
        painel.locator("#fig-uso-dia").get_by_role("button", name="🖼️ Baixar imagem (PNG)").click()
    arquivo = baixado.value
    assert arquivo.suggested_filename == "uso-por-dia.png"
    dados = open(arquivo.path(), "rb").read()
    assert dados[:8] == b"\x89PNG\r\n\x1a\n"
    largura = int.from_bytes(dados[16:20], "big")
    assert largura == 760 * 2  # o dobro do tamanho, para slides


def test_baixar_planilhas(painel, servidor):
    entrar(painel)
    with painel.expect_download() as baixado:
        painel.get_by_role("button", name="⬇️ Planilha do uso por dia (CSV)").click()
    assert baixado.value.suggested_filename == "escudo-digital-uso.csv"
    painel.locator("#filtro-oficina").fill("cras-teste")
    painel.get_by_role("button", name="Filtrar").click()
    with painel.expect_download() as baixado:
        painel.get_by_role("button", name="⬇️ Participantes (CSV)").click()
    assert baixado.value.suggested_filename == "oficina-participantes-CRAS-TESTE.csv"
    assert any("formato=csv&oficina=CRAS-TESTE" in url for url, _ in servidor.pedidos)


def test_filtro_por_oficina(painel, servidor):
    entrar(painel)
    painel.locator("#filtro-oficina").fill("cras-teste")
    painel.get_by_role("button", name="Filtrar").click()
    expect(painel.locator("#fig-perguntas svg")).to_contain_text("Oficina CRAS-TESTE")
    assert any(url.endswith("/oficina/relatorio?oficina=CRAS-TESTE") for url, _ in servidor.pedidos)


def test_sem_supabase_mostra_aviso_e_o_uso_continua(painel, servidor):
    servidor.oficina_status = 503
    entrar(painel)
    expect(painel.locator("#uso-numeros .numero").first).to_be_visible()
    aviso = painel.locator("#oficina-aviso")
    expect(aviso).to_be_visible()
    expect(aviso).to_contain_text("Banco de dados")
    expect(painel.locator("#oficina-conteudo")).to_be_hidden()


def test_banco_pronto_mostra_uma_linha_so(painel, servidor):
    entrar(painel)
    resumo = painel.locator("#banco-resumo")
    expect(resumo).to_have_text("✅ Tudo pronto: Supabase conectado. Oficinas ativas: CRAS-NOVA-2027, UBS-CENTRO.")
    detalhes = painel.locator("#banco-detalhes")
    expect(detalhes).to_be_visible()
    assert detalhes.evaluate("(d) => d.open") is False  # detalhes guardados
    expect(painel.locator("#banco-lista li")).to_have_count(3)


def test_banco_com_problema_diz_o_que_corrigir(painel, servidor):
    servidor.diagnostico = diagnostico_com_problemas()
    entrar(painel)
    expect(painel.locator("#banco-resumo")).to_have_text(
        "❌ Faltam corrigir 2 coisas antes da oficina. Veja abaixo o que fazer.")
    assert painel.locator("#banco-detalhes").evaluate("(d) => d.open") is True  # já aberto
    itens = painel.locator("#banco-lista li")
    expect(itens).to_have_count(4)
    # não depende só do ícone: cada item diz em palavras se está certo ou não
    expect(itens.nth(0)).to_contain_text("Endereço do projeto — Certo")
    expect(itens.nth(1)).to_contain_text("Chave do Supabase — Corrigir")
    expect(itens.nth(1)).to_contain_text("chave PÚBLICA")
    expect(itens.nth(2)).to_contain_text("schema.sql")
    expect(itens.nth(3)).to_contain_text("Oficinas ativas — Atenção")


def test_servidor_antigo_sem_conferencia(painel, servidor):
    servidor.diagnostico = None
    entrar(painel)
    expect(painel.locator("#banco-resumo")).to_contain_text("publique a versão nova no Render")
    expect(painel.locator("#banco-detalhes")).to_be_hidden()
    expect(painel.locator("#uso-numeros .numero").first).to_be_visible()  # o resto do painel funciona


def test_sem_dados_ainda(painel, servidor):
    servidor.uso = montar_uso({})
    servidor.oficina = relatorio_oficina(0)
    entrar(painel)
    expect(painel.locator("#uso-periodo")).to_have_text("Ainda não há contagens guardadas.")
    expect(painel.locator("#fig-uso-dia")).to_have_text("Sem dados por dia ainda.")
    expect(painel.locator("#fig-perguntas")).to_have_text("Ainda não há respostas desta oficina.")


def test_lembrar_so_ate_fechar_a_aba_e_sair(painel):
    painel.locator("#lembrar").check()
    entrar(painel)
    expect(painel.locator("#painel")).to_be_visible()
    assert painel.evaluate("localStorage.length") == 0  # nada fica guardado de vez
    painel.reload()
    expect(painel.locator("#painel")).to_be_visible()
    painel.get_by_role("button", name="Sair").click()
    expect(painel.locator("#entrar")).to_be_visible()
    assert painel.evaluate("sessionStorage.getItem('painel-pet-senha')") is None


def test_sem_lembrar_nao_guarda_a_senha(painel):
    entrar(painel)
    expect(painel.locator("#painel")).to_be_visible()
    assert painel.evaluate("sessionStorage.length") == 0


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_acessibilidade(browser, site, servidor, tema):
    contexto = browser.new_context(color_scheme=tema, viewport={"width": 1000, "height": 900})
    page = contexto.new_page()
    servidor.diagnostico = diagnostico_com_problemas()  # mostra os três tipos de item
    try:
        page.route(f"{API}/**", servidor.atender)
        page.goto(f"{site}/painel/")
        verificar(page, f"painel: entrada ({tema})")
        entrar(page)
        expect(page.locator("#fig-sus svg")).to_be_visible()
        page.locator("details").evaluate_all("(ds) => ds.forEach((d) => { d.open = true; })")
        verificar(page, f"painel com gráficos ({tema})")
    finally:
        contexto.close()


# --- precisão do Detetive no uso real ------------------------------------------

def test_precisao_do_detetive(painel, servidor):
    entrar(painel)
    c = servidor.uso["concordancia"]
    assert c["avaliacoes"] > 0
    numeros = painel.locator("#precisao-numeros .numero")
    expect(numeros.nth(0)).to_contain_text(f"{pct_br(c['concordancia_pct'])}Disseram que estava certa")
    expect(numeros.nth(0)).to_contain_text(f"intervalo de 95%: {pct_br(c['ic95_pct'][0])} a {pct_br(c['ic95_pct'][1])}")
    expect(numeros.nth(1)).to_contain_text(f"{c['avaliacoes']}Pessoas que responderam")
    expect(numeros.nth(2)).to_contain_text(f"{c['por_nivel']['baixo']['errada']}Risco baixo, mas discordaram")

    fig = painel.locator("#fig-concordancia-nivel")
    expect(fig.locator("svg")).to_be_visible()
    expect(fig.locator("svg line.intervalo")).to_have_count(3)  # um intervalo por nível
    expect(fig.locator("svg")).to_contain_text(f"Risco alto (n={c['por_nivel']['alto']['avaliacoes']})")
    linhas = fig.locator("tbody tr")
    expect(linhas).to_have_count(4)  # 3 níveis + todos
    expect(linhas.nth(3)).to_contain_text("Todos")
    expect(linhas.nth(3)).to_contain_text(pct_br(c["concordancia_pct"]))
    # um mês só (março de 2027)
    expect(painel.locator("#fig-concordancia-mes tbody tr")).to_have_count(1)
    expect(painel.locator("#fig-concordancia-mes tbody tr").first).to_contain_text("mar/2027")


def test_precisao_mes_a_mes(painel, servidor):
    servidor.uso = montar_uso({
        "2027-01-15": {"analise:alto": 10, "avaliacao:certa_alto": 4, "avaliacao:errada_alto": 1},
        "2027-02-03": {"analise:baixo": 4},  # sem respostas neste mês
        "2027-03-10": {"analise:medio": 6, "avaliacao:certa_medio": 3, "avaliacao:errada_medio": 3},
    })
    entrar(painel)
    linhas = painel.locator("#fig-concordancia-mes tbody tr")
    expect(linhas).to_have_count(3)
    expect(linhas.nth(0)).to_contain_text("jan/2027")
    expect(linhas.nth(0)).to_contain_text("80%")
    expect(linhas.nth(1)).to_contain_text("fev/2027")
    expect(linhas.nth(1)).to_contain_text("—")  # sem número inventado
    expect(linhas.nth(2)).to_contain_text("50%")
    # o mês sem respostas não ganha linha de intervalo
    expect(painel.locator("#fig-concordancia-mes svg line.intervalo")).to_have_count(2)


def test_precisao_sem_respostas(painel, servidor):
    servidor.uso = montar_uso({"2027-03-10": {"analise:alto": 3, "app_aberto": 9}})
    entrar(painel)
    expect(painel.locator("#fig-concordancia-nivel")).to_have_text('Ninguém respondeu "A análise estava certa?" ainda.')
    expect(painel.locator("#precisao-numeros .numero").nth(0)).to_contain_text("ninguém respondeu ainda")


def test_precisao_com_servidor_antigo(painel, servidor):
    del servidor.uso["concordancia"]
    entrar(painel)
    expect(painel.locator("#precisao-aviso")).to_contain_text("publique a versão nova no Render")
    expect(painel.locator("#precisao-conteudo")).to_be_hidden()
    expect(painel.locator("#uso-numeros .numero").first).to_be_visible()


def test_planilha_da_concordancia(painel, servidor):
    entrar(painel)
    with painel.expect_download() as baixado:
        painel.get_by_role("button", name="⬇️ Concordância por mês e nível (CSV)").click()
    assert baixado.value.suggested_filename == "detetive-concordancia.csv"
    assert any(url.endswith("/estatisticas?formato=concordancia") for url, _ in servidor.pedidos)
