"""Conversa com o Supabase, conferida com um servidor falso (sem internet)."""

import asyncio
import json
from collections import Counter

import httpx
import pytest

import estatisticas as estat
import oficina as ofc
from supabase_db import ClienteSupabase

URL = "https://projeto-teste.supabase.co"


class SupabaseFalso:
    """Imita a API REST do Supabase e registra os pedidos."""

    def __init__(self):
        self.pedidos = []
        self.tabelas = {"uso_diario": [], "oficinas": [], "oficina_respostas": [], "oficina_sus": []}
        self.falhar = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        corpo = json.loads(request.content) if request.content else None
        self.pedidos.append((request.method, request.url, dict(request.headers), corpo))
        if self.falhar:
            return httpx.Response(503, json={"message": "fora do ar"})
        caminho = request.url.path.removeprefix("/rest/v1/")
        if caminho == "rpc/registrar_uso":
            for i in corpo["itens"]:
                linha = next((l for l in self.tabelas["uso_diario"] if (l["dia"], l["chave"]) == (i["dia"], i["chave"])), None)
                if linha:
                    linha["total"] += i["qtd"]
                else:
                    self.tabelas["uso_diario"].append({"dia": i["dia"], "chave": i["chave"], "total": i["qtd"]})
            return httpx.Response(204)
        if request.method == "POST":
            self.tabelas[caminho].extend(corpo)
            return httpx.Response(201)
        linhas = list(self.tabelas[caminho])
        if request.url.params.get("ativa") == "is.true":
            linhas = [l for l in linhas if l.get("ativa", True)]
        inicio = int(request.url.params["offset"])
        limite = int(request.url.params["limit"])
        return httpx.Response(200, json=linhas[inicio:inicio + limite])


@pytest.fixture
def falso():
    return SupabaseFalso()


def cliente(falso, chave="sb_secret_abc"):
    return ClienteSupabase(URL, chave, transport=httpx.MockTransport(falso))


def test_chave_nova_vai_so_no_apikey(falso):
    asyncio.run(cliente(falso).selecionar("oficinas"))
    _, url, headers, _ = falso.pedidos[0]
    assert str(url).startswith(f"{URL}/rest/v1/oficinas?")
    assert headers["apikey"] == "sb_secret_abc"
    assert "authorization" not in headers


def test_chave_antiga_jwt_vai_tambem_no_authorization(falso):
    asyncio.run(cliente(falso, chave="eyJhbGciOi.xxx.yyy").selecionar("oficinas"))
    headers = falso.pedidos[0][2]
    assert headers["authorization"] == "Bearer eyJhbGciOi.xxx.yyy"


def test_inserir_ignora_repeticoes(falso):
    asyncio.run(cliente(falso).inserir("oficina_respostas", [{"a": 1}], conflito="oficina,participante,fase,item"))
    metodo, url, headers, corpo = falso.pedidos[0]
    assert metodo == "POST"
    assert url.params["on_conflict"] == "oficina,participante,fase,item"
    assert "resolution=ignore-duplicates" in headers["prefer"]
    assert corpo == [{"a": 1}]


def test_selecionar_busca_todas_as_paginas(falso):
    falso.tabelas["oficina_respostas"] = [{"id": i} for i in range(2500)]
    linhas = asyncio.run(cliente(falso).selecionar("oficina_respostas", ordem="id"))
    assert len(linhas) == 2500
    assert len(falso.pedidos) == 3


def test_erro_do_supabase_vira_excecao(falso):
    falso.falhar = True
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(cliente(falso).selecionar("oficinas"))


# ---------------------------------------------------------------------------
# Contagem de uso no Supabase
# ---------------------------------------------------------------------------

def test_contagem_junta_e_envia_de_uma_vez(falso):
    e = estat.Estatisticas("nao-usado.json", remoto=cliente(falso))
    for _ in range(5):
        e.registrar("app_aberto")
    e.registrar("ligacao", "190")
    assert falso.pedidos == []  # nada enviado ainda: junta para mandar de uma vez
    asyncio.run(e.salvar())
    assert len(falso.pedidos) == 1
    itens = falso.pedidos[0][3]["itens"]
    assert {(i["chave"], i["qtd"]) for i in itens} == {("app_aberto", 5), ("ligacao:190", 1)}
    assert e.pendentes == Counter()
    asyncio.run(e.salvar())  # nada novo: não manda nada
    assert len(falso.pedidos) == 1


def test_contagem_nao_se_perde_se_o_supabase_falhar(falso):
    e = estat.Estatisticas(None, remoto=cliente(falso))
    e.registrar("app_aberto")
    falso.falhar = True
    asyncio.run(e.salvar())
    assert sum(e.pendentes.values()) == 1  # guardou de volta
    falso.falhar = False
    e.registrar("app_aberto")
    asyncio.run(e.salvar())
    assert falso.tabelas["uso_diario"][0]["total"] == 2


def test_relatorio_soma_banco_e_pendentes(falso):
    falso.tabelas["uso_diario"] = [{"dia": "2026-12-01", "chave": "app_aberto", "total": 10}]
    e = estat.Estatisticas(None, remoto=cliente(falso))
    e.registrar("app_aberto")  # ainda não enviado
    resumo = e.resumo(asyncio.run(e.dados_por_dia()))
    assert resumo["por_dia"]["2026-12-01"] == {"app_aberto": 10}
    assert resumo["total"] == {"app_aberto": 11}


def test_com_supabase_nao_grava_arquivo(falso, tmp_path):
    arquivo = tmp_path / "uso.json"
    e = estat.Estatisticas(str(arquivo), remoto=cliente(falso))
    e.registrar("app_aberto")
    asyncio.run(e.salvar())
    assert not arquivo.exists()


# ---------------------------------------------------------------------------
# Oficina no Supabase
# ---------------------------------------------------------------------------

def test_oficina_supabase(falso):
    falso.tabelas["oficinas"] = [{"codigo": "CRAS-1", "ativa": True}, {"codigo": "VELHA", "ativa": False}]
    repo = ofc.OficinaSupabase(cliente(falso))
    assert asyncio.run(repo.oficina_existe("CRAS-1"))
    assert not asyncio.run(repo.oficina_existe("VELHA"))  # oficina encerrada
    linha = {"oficina": "CRAS-1", "participante": 3, "fase": "pre", "item": "x", "resposta": "golpe", "acertou": True}
    asyncio.run(repo.salvar_resposta(linha))
    asyncio.run(repo.salvar_sus({"oficina": "CRAS-1", "participante": 3, "respostas": [3] * 10, "pontuacao": 50.0}))
    respostas, sus = asyncio.run(repo.listar("CRAS-1"))
    assert respostas == [linha] and sus[0]["pontuacao"] == 50.0
    filtro = [p for p in falso.pedidos if p[0] == "GET" and "oficina_respostas" in str(p[1])][0]
    assert filtro[1].params["oficina"] == "eq.CRAS-1"


def test_oficina_nova_vale_sem_esperar_o_cache(falso):
    repo = ofc.OficinaSupabase(cliente(falso))
    assert not asyncio.run(repo.oficina_existe("NOVA-1"))
    falso.tabelas["oficinas"].append({"codigo": "NOVA-1", "ativa": True})
    assert asyncio.run(repo.oficina_existe("NOVA-1"))  # código desconhecido: consulta de novo
