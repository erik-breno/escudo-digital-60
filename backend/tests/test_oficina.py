import json

import pytest

import main
import oficina as ofc
from conftest import APP_ORIGIN

TOKEN = "senha-do-relatorio-123"
H = {"Origin": APP_ORIGIN}
MATERIAL = json.load(open(ofc.CAMINHO_PADRAO, encoding="utf-8"))
ITENS = [i["id"] for i in MATERIAL["teste"]]
GABARITO = {i["id"]: i["golpe"] for i in MATERIAL["teste"]}


def certa(item):
    return "golpe" if GABARITO[item] else "seguro"


def errada(item):
    return "seguro" if GABARITO[item] else "golpe"


def responder(client, item, resposta, fase="pre", participante=7, oficina="TESTE-1"):
    return client.post("/oficina/resposta", headers=H, json={
        "oficina": oficina, "participante": participante, "fase": fase, "item": item, "resposta": resposta,
    })


def relatorio(client, monkeypatch, **params):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    return client.get("/oficina/relatorio", params={"token": TOKEN, **params})


# ---------------------------------------------------------------------------
# Material e conta do SUS
# ---------------------------------------------------------------------------

def test_material_do_teste_esta_completo():
    assert len(ITENS) == len(set(ITENS)) >= 6, "ids repetidos ou teste curto demais"
    assert any(GABARITO.values()) and not all(GABARITO.values()), "precisa ter golpes E mensagens seguras"
    for item in MATERIAL["teste"]:
        for campo in ("id", "canal", "remetente", "detalhe", "mensagem"):
            assert isinstance(item[campo], str) and item[campo].strip(), f"{item.get('id')}: '{campo}' vazio"
        assert isinstance(item["golpe"], bool), f"{item['id']}: 'golpe' deve ser true ou false"
        assert len(item["id"]) <= 40
    assert len(MATERIAL["sus"]) == 10, "o SUS tem exatamente 10 perguntas"
    for item in MATERIAL["teste"]:
        if "link" in item:
            assert item["link"] in item["mensagem"], f"{item['id']}: o 'link' precisa estar escrito igual na mensagem"
    assert any("link" in item for item in MATERIAL["teste"]), "o teste precisa de ao menos uma mensagem com link"


@pytest.mark.parametrize("notas, esperado", [
    ([5, 1, 5, 1, 5, 1, 5, 1, 5, 1], 100.0),   # melhor resposta possível
    ([1, 5, 1, 5, 1, 5, 1, 5, 1, 5], 0.0),     # pior
    ([3] * 10, 50.0),                          # tudo neutro
    ([4, 2, 4, 2, 4, 2, 4, 2, 4, 2], 75.0),
])
def test_pontuacao_sus(notas, esperado):
    assert ofc.pontuacao_sus(notas) == esperado


def test_pontuacao_sus_recusa_respostas_invalidas():
    with pytest.raises(ValueError):
        ofc.pontuacao_sus([3] * 9)
    with pytest.raises(ValueError):
        ofc.pontuacao_sus([0] + [3] * 9)


# ---------------------------------------------------------------------------
# Entrar na oficina
# ---------------------------------------------------------------------------

def test_entrar_com_codigo_cadastrado(client):
    r = client.post("/oficina/entrar", headers=H, json={"oficina": " teste-1 "})
    assert r.status_code == 200
    assert r.json() == {"oficina": "TESTE-1", "itens": len(ITENS)}


@pytest.mark.parametrize("codigo", ["NAO-EXISTE", "", "x", "TESTE 1", "TESTE-1;drop"])
def test_codigo_desconhecido_ou_invalido(client, codigo):
    r = client.post("/oficina/entrar", headers=H, json={"oficina": codigo})
    assert r.status_code == 404
    assert "Código de oficina não encontrado" in r.json()["detail"]


def test_entrar_tem_limite_contra_adivinhacao(client):
    codigos = [client.post("/oficina/entrar", headers=H, json={"oficina": f"CHUTE-{i}"}).status_code for i in range(31)]
    assert codigos[:30] == [404] * 30
    assert codigos[30] == 429


def test_oficina_desligada_sem_material(client, monkeypatch):
    monkeypatch.setattr(main, "material_oficina", None)
    assert client.post("/oficina/entrar", headers=H, json={"oficina": "TESTE-1"}).status_code == 503


# ---------------------------------------------------------------------------
# Respostas do teste
# ---------------------------------------------------------------------------

def test_resposta_e_corrigida_no_servidor(client):
    item = ITENS[0]
    assert responder(client, item, certa(item)).status_code == 204
    assert responder(client, ITENS[1], errada(ITENS[1])).status_code == 204
    assert responder(client, ITENS[2], "nao_sei").status_code == 204
    salvas = main.repo_oficina.respostas
    assert [(r["item"], r["acertou"]) for r in salvas] == [(ITENS[0], True), (ITENS[1], False), (ITENS[2], False)]
    assert salvas[0]["oficina"] == "TESTE-1" and salvas[0]["participante"] == 7 and salvas[0]["fase"] == "pre"


def test_vale_a_primeira_resposta(client):
    item = ITENS[0]
    responder(client, item, errada(item))
    responder(client, item, certa(item))  # tentou de novo: ignorado
    assert len(main.repo_oficina.respostas) == 1
    assert main.repo_oficina.respostas[0]["acertou"] is False
    # Mas no pós-teste o mesmo item conta separado
    responder(client, item, certa(item), fase="pos")
    assert len(main.repo_oficina.respostas) == 2


@pytest.mark.parametrize("mudanca", [
    {"fase": "mei"},
    {"resposta": "talvez"},
    {"item": "item-que-nao-existe"},
])
def test_resposta_invalida(client, mudanca):
    corpo = {"oficina": "TESTE-1", "participante": 7, "fase": "pre", "item": ITENS[0], "resposta": "golpe", **mudanca}
    assert client.post("/oficina/resposta", headers=H, json=corpo).status_code == 400
    assert main.repo_oficina.respostas == []


@pytest.mark.parametrize("participante", [0, 1000, -3])
def test_numero_de_participante_fora_da_faixa(client, participante):
    assert responder(client, ITENS[0], "golpe", participante=participante).status_code == 422


def test_resposta_com_codigo_errado(client):
    assert responder(client, ITENS[0], "golpe", oficina="OUTRA-OFICINA").status_code == 404
    assert main.repo_oficina.respostas == []


def test_nao_aceita_nada_que_identifique_a_pessoa(client):
    corpo = {"oficina": "TESTE-1", "participante": 7, "fase": "pre", "item": ITENS[0],
             "resposta": "golpe", "nome": "Maria da Silva", "telefone": "93991234567"}
    assert client.post("/oficina/resposta", headers=H, json=corpo).status_code == 204
    tudo = json.dumps(main.repo_oficina.respostas, ensure_ascii=False)
    assert "Maria" not in tudo and "9399" not in tudo


# ---------------------------------------------------------------------------
# SUS
# ---------------------------------------------------------------------------

def test_sus_salvo_com_pontuacao(client):
    r = client.post("/oficina/sus", headers=H, json={"oficina": "TESTE-1", "participante": 7,
                                                     "respostas": [4, 2, 4, 2, 4, 2, 4, 2, 4, 2]})
    assert r.status_code == 200
    assert r.json() == {"pontuacao": 75.0}
    assert main.repo_oficina.sus[0]["pontuacao"] == 75.0


@pytest.mark.parametrize("respostas, codigo", [([3] * 9, 422), ([3] * 11, 422), ([6] + [3] * 9, 400)])
def test_sus_invalido(client, respostas, codigo):
    r = client.post("/oficina/sus", headers=H, json={"oficina": "TESTE-1", "participante": 7, "respostas": respostas})
    assert r.status_code == codigo
    assert main.repo_oficina.sus == []


# ---------------------------------------------------------------------------
# Relatório da pesquisa
# ---------------------------------------------------------------------------

def _turma(client):
    """Participante 1: pré 50%, pós 100%, SUS 75. Participante 2: só pré (100%)."""
    for n, item in enumerate(ITENS):
        responder(client, item, certa(item) if n % 2 == 0 else errada(item), participante=1)
        responder(client, item, certa(item), fase="pos", participante=1)
        responder(client, item, certa(item), participante=2)
    client.post("/oficina/sus", headers=H, json={"oficina": "TESTE-1", "participante": 1,
                                                 "respostas": [4, 2, 4, 2, 4, 2, 4, 2, 4, 2]})


def test_relatorio_exige_senha(client, monkeypatch):
    assert client.get("/oficina/relatorio").status_code == 404
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    assert client.get("/oficina/relatorio?token=errada").status_code == 404


def test_relatorio_pre_e_pos(client, monkeypatch):
    _turma(client)
    r = relatorio(client, monkeypatch)
    assert r.status_code == 200
    dados = r.json()
    res = dados["resumo"]
    assert res["participantes"] == 2
    assert res["pre_completos"] == 2 and res["pos_completos"] == 1 and res["pre_e_pos_completos"] == 1
    assert res["media_pre_pct"] == 75.0           # (50 + 100) / 2
    assert res["media_pos_pct"] == 100.0
    assert res["ganho_medio_pct"] == 50.0         # só quem fez os dois
    assert res["media_sus"] == 75.0 and res["sus_respondidos"] == 1

    p1 = dados["participantes"][0]
    assert (p1["participante"], p1["pre_pct"], p1["pos_pct"], p1["ganho_pct"], p1["sus"]) == (1, 50.0, 100.0, 50.0, 75.0)
    assert dados["participantes"][1]["ganho_pct"] is None

    primeiro = dados["itens"][0]
    assert primeiro["item"] == ITENS[0] and primeiro["pre_respostas"] == 2 and primeiro["pre_acerto_pct"] == 100.0


def test_relatorio_conta_nao_sei(client, monkeypatch):
    responder(client, ITENS[0], "nao_sei")
    item = relatorio(client, monkeypatch).json()["itens"][0]
    assert item["pre_nao_sei"] == 1 and item["pre_acerto_pct"] == 0.0


def test_relatorio_csv_para_planilha(client, monkeypatch):
    _turma(client)
    r = relatorio(client, monkeypatch, formato="csv")
    assert r.headers["content-type"].startswith("text/csv")
    linhas = r.content.decode("utf-8-sig").strip().splitlines()
    assert linhas[0] == ("oficina;participante;pre_acertos;pre_respondidas;pre_pct;pre_links;"
                         "pos_acertos;pos_respondidas;pos_pct;pos_links;ganho_pct;sus")
    total = len(ITENS)
    assert linhas[1] == f"TESTE-1;1;{total // 2};{total};50,0;0;{total};{total};100,0;0;50,0;75,0"


def test_relatorio_dados_brutos(client, monkeypatch):
    _turma(client)
    respostas = relatorio(client, monkeypatch, formato="respostas").content.decode("utf-8-sig").strip().splitlines()
    assert respostas[0] == "oficina;participante;fase;item;resposta;acertou;criado_em"
    assert len(respostas) == 1 + 3 * len(ITENS)
    sus = relatorio(client, monkeypatch, formato="sus").content.decode("utf-8-sig").strip().splitlines()
    assert sus[0].startswith("oficina;participante;q1;q2;")
    assert sus[1].startswith("TESTE-1;1;4;2;4;2;4;2;4;2;4;2;75,0;")


def test_relatorio_filtra_por_oficina(client, monkeypatch):
    main.repo_oficina.codigos.add("OUTRA-2")
    responder(client, ITENS[0], "golpe", oficina="OUTRA-2")
    responder(client, ITENS[0], "golpe")
    assert relatorio(client, monkeypatch, oficina="outra-2").json()["resumo"]["participantes"] == 1
    assert relatorio(client, monkeypatch).json()["resumo"]["participantes"] == 2


# ---------------------------------------------------------------------------
# Arquivo local (quando não há Supabase)
# ---------------------------------------------------------------------------

def test_arquivo_local_sobrevive_a_reinicio(tmp_path):
    import asyncio
    arquivo = str(tmp_path / "oficina.json")
    repo = ofc.OficinaLocal(arquivo, ["TESTE-1"])
    asyncio.run(repo.salvar_resposta({"oficina": "TESTE-1", "participante": 1, "fase": "pre",
                                      "item": ITENS[0], "resposta": "golpe", "acertou": True}))
    asyncio.run(repo.salvar_sus({"oficina": "TESTE-1", "participante": 1, "respostas": [3] * 10, "pontuacao": 50.0}))
    novo = ofc.OficinaLocal(arquivo, ["TESTE-1"])
    respostas, sus = asyncio.run(novo.listar())
    assert len(respostas) == 1 and len(sus) == 1


def test_codigos_vem_da_variavel_de_ambiente():
    import asyncio
    repo = ofc.OficinaLocal(None, " cras-1 , ,UBS-2".split(","))
    assert asyncio.run(repo.oficina_existe("CRAS-1"))
    assert asyncio.run(repo.oficina_existe("UBS-2"))
    assert not asyncio.run(repo.oficina_existe(""))


# ---------------------------------------------------------------------------
# Toque no link falso ("taxa de cliques em elementos fraudulentos")
# ---------------------------------------------------------------------------
COM_LINK = [i["id"] for i in MATERIAL["teste"] if i.get("link")]
SEM_LINK = [i["id"] for i in MATERIAL["teste"] if not i.get("link")]


def test_tocar_no_link_conta_como_erro(client):
    assert responder(client, COM_LINK[0], "link").status_code == 204
    assert main.repo_oficina.respostas[0]["resposta"] == "link"
    assert main.repo_oficina.respostas[0]["acertou"] is False


def test_nao_aceita_link_em_mensagem_sem_link(client):
    assert responder(client, SEM_LINK[0], "link").status_code == 400
    assert main.repo_oficina.respostas == []


def test_relatorio_mostra_a_taxa_de_cliques_antes_e_depois(client, monkeypatch):
    # Antes: tocou em todos os links. Depois: não tocou em nenhum.
    for item in COM_LINK:
        responder(client, item, "link", fase="pre")
        responder(client, item, "golpe", fase="pos")
    dados = relatorio(client, monkeypatch).json()
    assert dados["itens_com_link"] == len(COM_LINK)
    assert dados["resumo"]["pre_taxa_cliques_link_pct"] == 100.0
    assert dados["resumo"]["pos_taxa_cliques_link_pct"] == 0.0
    assert dados["participantes"][0]["pre_links"] == len(COM_LINK)
    item = next(i for i in dados["itens"] if i["item"] == COM_LINK[0])
    assert item["pre_toques_no_link"] == 1 and item["pos_toques_no_link"] == 0
    sem = next(i for i in dados["itens"] if i["item"] == SEM_LINK[0])
    assert "pre_toques_no_link" not in sem


def test_taxa_de_cliques_vazia_sem_respostas(client, monkeypatch):
    assert relatorio(client, monkeypatch).json()["resumo"]["pre_taxa_cliques_link_pct"] is None
