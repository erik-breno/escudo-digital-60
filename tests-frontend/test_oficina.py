"""Modo Oficina: teste antes/depois e questionário SUS."""

from playwright.sync_api import expect

from conftest import OFICINA, preparar_pagina

ITENS = OFICINA["teste"]
TOTAL = len(ITENS)


def certa(item):
    return "🚨 É golpe" if item["golpe"] else "✅ É seguro"


def errada(item):
    return "✅ É seguro" if item["golpe"] else "🚨 É golpe"


def aceitar_se_perguntar(app):
    """A pergunta de consentimento aparece só na 1ª vez da pessoa neste celular."""
    app.locator("#screen-consentimento:visible, #screen-teste:visible, "
                "#screen-oficina-fim:visible, #oficina-erro:visible").first.wait_for()
    if app.locator("#screen-consentimento").is_visible():
        app.get_by_role("button", name="✅ Sim, aceitei participar").click()


def entrar(app, fase="pre", codigo="teste-1", numero="7", aceitar=True):
    app.get_by_role("button", name="👩‍🏫 Participo de uma oficina do PET").click()
    expect(app.locator("#screen-oficina")).to_be_visible()
    app.locator("#oficina-codigo").fill(codigo)
    app.locator("#oficina-participante").fill(numero)
    nome = "📝 Teste ANTES da oficina" if fase == "pre" else "🎓 Teste DEPOIS da oficina"
    app.get_by_role("button", name=nome).click()
    if aceitar:
        aceitar_se_perguntar(app)


def responder_tudo(app, escolha):
    for n, item in enumerate(ITENS):
        expect(app.locator("#teste-progresso")).to_have_text(f"Pergunta {n + 1} de {TOTAL}")
        expect(app.locator("#teste-mensagem")).to_have_text(item["mensagem"])
        app.locator(".teste-opcoes").get_by_role("button", name=escolha(item)).click()


def esperar_fila_vazia(app):
    app.wait_for_function("!(loadState().oficinaFila || []).length")


def test_codigo_e_numero_sao_conferidos(app, api):
    entrar(app, codigo="x", numero="7")
    expect(app.locator("#oficina-erro")).to_contain_text("código da oficina")
    app.locator("#oficina-codigo").fill("TESTE-1")
    app.locator("#oficina-participante").fill("Maria")
    app.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    expect(app.locator("#oficina-erro")).to_contain_text("seu número")
    app.locator("#oficina-codigo").fill("OUTRA-9")
    app.locator("#oficina-participante").fill("7")
    app.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    expect(app.locator("#oficina-erro")).to_contain_text("Código de oficina não encontrado")
    expect(app.locator("#screen-oficina")).to_be_visible()


def test_teste_antes_da_oficina(app, api):
    entrar(app)
    expect(app.locator("#screen-teste")).to_be_visible()
    expect(app.locator("#teste-fase")).to_have_text("Teste antes da oficina")
    responder_tudo(app, errada)

    expect(app.locator("#screen-oficina-fim")).to_be_visible()
    expect(app.locator("#oficina-fim-titulo")).to_have_text("✅ Teste concluído!")
    expect(app.locator("#oficina-placar")).to_be_hidden()  # no teste inicial não mostra nota
    expect(app.locator("#btn-ir-sus")).to_be_hidden()

    esperar_fila_vazia(app)
    enviados = api.corpos("/oficina/resposta")
    assert len(enviados) == TOTAL
    assert enviados[0] == {"oficina": "TESTE-1", "participante": 7, "fase": "pre",
                           "item": ITENS[0]["id"], "resposta": "seguro" if ITENS[0]["golpe"] else "golpe"}
    assert [e["item"] for e in enviados] == [i["id"] for i in ITENS]


def test_nao_deixa_refazer_o_mesmo_teste(app, api):
    entrar(app)
    responder_tudo(app, certa)
    esperar_fila_vazia(app)
    app.get_by_role("button", name="🏠 Voltar ao Início").click()
    entrar(app)
    expect(app.locator("#oficina-fim-titulo")).to_have_text("✅ Você já fez este teste")
    assert len(api.corpos("/oficina/resposta")) == TOTAL


def test_continua_de_onde_parou_se_o_app_fechar(app, api):
    entrar(app)
    for item in ITENS[:3]:
        app.locator(".teste-opcoes").get_by_role("button", name=certa(item)).click()
    app.reload()
    app.wait_for_function("scenarios.length > 0")
    entrar(app)  # o código e o número já vêm preenchidos, mas preenchemos de novo
    expect(app.locator("#teste-progresso")).to_have_text(f"Pergunta 4 de {TOTAL}")
    expect(app.locator("#teste-mensagem")).to_have_text(ITENS[3]["mensagem"])


def test_teste_depois_com_comparacao_e_sus(app, api):
    entrar(app, "pre")
    responder_tudo(app, errada)
    app.get_by_role("button", name="🏠 Voltar ao Início").click()

    entrar(app, "pos")
    expect(app.locator("#teste-fase")).to_have_text("Teste depois da oficina")
    responder_tudo(app, certa)
    expect(app.locator("#oficina-placar-numero")).to_have_text(f"Você acertou {TOTAL} de {TOTAL}")
    expect(app.locator("#oficina-placar-texto")).to_have_text("Antes da oficina foram 0. Você melhorou! 👏")

    # Questionário SUS, com uma volta para corrigir
    app.get_by_role("button", name="💬 Responder 10 perguntas sobre o app").click()
    expect(app.locator("#screen-sus")).to_be_visible()
    expect(app.locator("#btn-sus-voltar")).to_be_hidden()
    notas = [5, 1, 4, 2, 5, 1, 4, 2, 5, 1]
    rotulos = {5: "Concordo totalmente", 4: "Concordo", 3: "Nem concordo, nem discordo", 2: "Discordo", 1: "Discordo totalmente"}
    for n, nota in enumerate(notas):
        expect(app.locator("#sus-progresso")).to_have_text(f"Pergunta {n + 1} de 10")
        expect(app.locator("#sus-pergunta")).to_have_text(OFICINA["sus"][n])
        if n == 2:  # responde 3, volta e corrige
            app.locator(".sus-opcoes").get_by_role("button", name=rotulos[3], exact=True).click()
            app.get_by_role("button", name="⬅️ Pergunta anterior").click()
            expect(app.locator("#sus-progresso")).to_have_text("Pergunta 3 de 10")
        app.locator(".sus-opcoes").get_by_role("button", name=rotulos[nota], exact=True).click()

    expect(app.locator("#oficina-fim-titulo")).to_have_text("💙 Muito obrigado!")
    esperar_fila_vazia(app)
    assert api.corpos("/oficina/sus") == [{"oficina": "TESTE-1", "participante": 7, "respostas": notas}]
    assert len(api.corpos("/oficina/resposta")) == 2 * TOTAL


def test_respostas_esperam_a_internet_voltar(app, api):
    entrar(app)
    expect(app.locator("#screen-teste")).to_be_visible()
    app.context.set_offline(True)
    responder_tudo(app, certa)
    expect(app.locator("#oficina-envio")).to_contain_text(f"{TOTAL} faltam")
    assert api.corpos("/oficina/resposta") == []
    assert app.evaluate("loadState().oficinaFila.length") == TOTAL

    app.context.set_offline(False)  # o evento "online" dispara o reenvio
    esperar_fila_vazia(app)
    expect(app.locator("#oficina-envio")).to_be_hidden()
    assert len(api.corpos("/oficina/resposta")) == TOTAL


def test_servidor_fora_do_ar_nao_perde_respostas(app, api):
    entrar(app)
    expect(app.locator("#screen-teste")).to_be_visible()
    api.oficina_status = 503
    app.locator(".teste-opcoes").get_by_role("button", name=certa(ITENS[0])).click()
    app.wait_for_timeout(500)
    assert app.evaluate("loadState().oficinaFila.length") == 1
    api.oficina_status = 200
    app.evaluate("enviarFila()")
    esperar_fila_vazia(app)
    assert api.corpos("/oficina/resposta")[-1]["item"] == ITENS[0]["id"]


def test_link_com_codigo_da_oficina(page, site, api):
    erros = preparar_pagina(page, api)
    page.goto(f"{site}/index.html?oficina=teste-1")
    expect(page.locator("#screen-oficina")).to_be_visible()
    expect(page.locator("#oficina-codigo")).to_have_value("TESTE-1")
    assert erros == []


def test_qr_do_cartao_traz_codigo_e_numero(page, site, api):
    erros = preparar_pagina(page, api)
    page.goto(f"{site}/index.html?oficina=TESTE-1&participante=12")
    expect(page.locator("#oficina-codigo")).to_have_value("TESTE-1")
    expect(page.locator("#oficina-participante")).to_have_value("12")
    page.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    aceitar_se_perguntar(page)
    expect(page.locator("#screen-teste")).to_be_visible()
    assert erros == []


def test_numero_estranho_no_endereco_e_ignorado(page, site, api):
    preparar_pagina(page, api)
    page.goto(f"{site}/index.html?oficina=TESTE-1&participante=<b>1</b>")
    expect(page.locator("#oficina-codigo")).to_have_value("TESTE-1")
    expect(page.locator("#oficina-participante")).to_have_value("")


def test_sem_internet_nao_comeca(app, api):
    app.get_by_role("button", name="👩‍🏫 Participo de uma oficina do PET").click()
    app.locator("#oficina-codigo").fill("TESTE-1")
    app.locator("#oficina-participante").fill("3")
    app.context.set_offline(True)
    app.get_by_role("button", name="📝 Teste ANTES da oficina").click()
    expect(app.locator("#oficina-erro")).to_contain_text("é preciso internet")
    app.context.set_offline(False)


def test_tocar_no_link_conta_como_resposta_link(app, api):
    entrar(app)
    expect(app.locator("#screen-teste")).to_be_visible()
    for n, item in enumerate(ITENS):
        expect(app.locator("#teste-progresso")).to_have_text(f"Pergunta {n + 1} de {TOTAL}")
        # O texto continua igual; só o endereço vira link
        expect(app.locator("#teste-mensagem")).to_have_text(item["mensagem"])
        links = app.locator("#teste-mensagem a.msg-link")
        if item.get("link"):
            expect(links).to_have_count(1)
            expect(links).to_have_text(item["link"])
            links.click()
            if n < TOTAL - 1:
                expect(app.locator("#teste-aviso")).to_contain_text("Você tocou no link")
                # Aviso neutro: não diz se acertou ou errou
                expect(app.locator("#teste-aviso")).not_to_contain_text("errou")
        else:
            expect(links).to_have_count(0)
            app.locator(".teste-opcoes").get_by_role("button", name=certa(item)).click()
            if n < TOTAL - 1:
                expect(app.locator("#teste-aviso")).to_be_hidden()

    expect(app.locator("#screen-oficina-fim")).to_be_visible()
    esperar_fila_vazia(app)
    enviados = {e["item"]: e["resposta"] for e in api.corpos("/oficina/resposta")}
    for item in ITENS:
        assert enviados[item["id"]] == ("link" if item.get("link") else ("golpe" if item["golpe"] else "seguro"))


def test_link_no_teste_depois_nao_conta_acerto(app, api):
    entrar(app, "pos")
    for item in ITENS:
        if item.get("link"):
            app.locator("#teste-mensagem a.msg-link").click()
        else:
            app.locator(".teste-opcoes").get_by_role("button", name=certa(item)).click()
    com_link = sum(1 for i in ITENS if i.get("link"))
    expect(app.locator("#oficina-placar-numero")).to_have_text(f"Você acertou {TOTAL - com_link} de {TOTAL}")


# --- consentimento ---------------------------------------------------------------

def test_pergunta_o_consentimento_antes_do_primeiro_teste(app, api):
    entrar(app, aceitar=False)
    expect(app.locator("#screen-consentimento")).to_be_visible()
    expect(app.locator("#screen-consentimento")).to_contain_text("sem o seu nome")
    assert api.corpos("/oficina/resposta") == []  # nada enviado antes de aceitar
    app.get_by_role("button", name="✅ Sim, aceitei participar").click()
    expect(app.locator("#screen-teste")).to_be_visible()
    expect(app.locator("#teste-fase")).to_have_text("Teste antes da oficina")
    # guardado para esta pessoa: o teste DEPOIS não pergunta de novo
    assert app.evaluate("loadState().oficinaAceite")["TESTE-1#7"] is True
    app.evaluate("goHome()")
    entrar(app, fase="pos", aceitar=False)
    expect(app.locator("#screen-teste")).to_be_visible()


def test_outra_pessoa_no_mesmo_celular_e_perguntada(app, api):
    entrar(app, numero="7")
    expect(app.locator("#screen-teste")).to_be_visible()
    app.evaluate("goHome()")
    entrar(app, numero="8", aceitar=False)
    expect(app.locator("#screen-consentimento")).to_be_visible()


def test_quem_nao_quer_participar_nao_envia_nada(app, api):
    entrar(app, aceitar=False)
    app.get_by_role("button", name="Não quero participar").click()
    expect(app.locator("#screen-oficina-fim")).to_be_visible()
    expect(app.locator("#oficina-fim-titulo")).to_have_text("👍 Tudo bem!")
    expect(app.locator("#oficina-fim-texto")).to_contain_text("Nenhuma resposta foi enviada")
    expect(app.locator("#btn-ir-sus")).to_be_hidden()
    expect(app.locator("#oficina-placar")).to_be_hidden()
    assert not (app.evaluate("loadState().oficinaAceite") or {}).get("TESTE-1#7")
    assert api.corpos("/oficina/resposta") == [] and app.evaluate("(loadState().oficinaFila || []).length") == 0
    # se mudar de ideia, a pergunta aparece de novo
    app.evaluate("goHome()")
    entrar(app, aceitar=False)
    expect(app.locator("#screen-consentimento")).to_be_visible()


def test_consentimento_pode_ser_ouvido(app, api):
    entrar(app, aceitar=False)
    app.locator("#screen-consentimento").get_by_role("button", name="🔊 Ouvir").click()
    expect(app.locator("#screen-consentimento")).to_be_visible()
