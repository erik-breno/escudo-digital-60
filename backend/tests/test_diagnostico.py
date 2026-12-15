"""Conferência da configuração do Supabase (/diagnostico), com um Supabase falso."""

import asyncio
import base64
import json
from collections import Counter

import httpx
import pytest

import diagnostico as diag
import estatisticas as estat
import main
from supabase_db import ClienteSupabase

URL = "https://abcdefghijklmnop.supabase.co"
CHAVE = "sb_secret_NAO_PODE_APARECER_123"
TOKEN = "senha-da-equipe-123"


def jwt(papel):
    meio = base64.urlsafe_b64encode(json.dumps({"role": papel}).encode()).decode().rstrip("=")
    return f"eyJhbGciOiJIUzI1NiJ9.{meio}.assinatura"


class Falso:
    """Supabase de mentira: cada caminho pode responder com um erro programado."""

    def __init__(self):
        self.oficinas = [{"codigo": "CRAS-NOVA-2027", "ativa": True}]
        self.erros = {}  # caminho -> httpx.Response ou Exception
        self.pedidos = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        caminho = request.url.path.removeprefix("/rest/v1/")
        self.pedidos.append((request.method, request.url.path, request.url.params.get("limit")))
        erro = self.erros.get(caminho, self.erros.get("*"))
        if isinstance(erro, Exception):
            raise erro
        if erro is not None:
            return erro
        if caminho.startswith("rpc/"):
            return httpx.Response(204)
        if caminho == "oficinas":
            return httpx.Response(200, json=self.oficinas)
        return httpx.Response(200, json=[])


@pytest.fixture
def falso():
    return Falso()


def conferir(falso, url=URL, chave=CHAVE, estatisticas=None, material_ok=True):
    cliente = ClienteSupabase(url, chave, transport=httpx.MockTransport(falso))
    return asyncio.run(diag.diagnosticar(
        url=url, chave=chave, cliente=cliente,
        estatisticas=estatisticas or estat.Estatisticas(None, remoto=cliente),
        material_ok=material_ok,
    ))


def por_id(resultado):
    return {i["id"]: i for i in resultado["verificacoes"]}


def test_tudo_certo(falso):
    r = conferir(falso)
    assert r["banco"] == "supabase"
    assert r["pronto"] is True
    assert r["oficinas_ativas"] == ["CRAS-NOVA-2027"]
    assert {i["situacao"] for i in r["verificacoes"]} == {"ok"}
    itens = por_id(r)
    assert itens["endereco"]["detalhe"] == "abcdefghijklmnop.supabase.co"
    assert set(itens) >= {"endereco", "chave", "tabelas", "gravacao", "contagem", "oficinas", "material"}


def test_nunca_devolve_a_chave(falso):
    assert "NAO_PODE_APARECER" not in json.dumps(conferir(falso))


def test_confere_as_tabelas_com_uma_linha_so_e_grava_lista_vazia(falso):
    conferir(falso)
    amostras = [p for p in falso.pedidos if p[0] == "GET" and p[2] == "1"]
    assert [p[1] for p in amostras] == [f"/rest/v1/{t}" for t in diag.TABELAS]
    assert ("POST", "/rest/v1/rpc/registrar_uso", None) in falso.pedidos


@pytest.mark.parametrize("chave, tipo", [
    ("sb_secret_abc", "secreta"),
    ("sb_publishable_abc", "publica"),
    (jwt("service_role"), "secreta"),
    (jwt("anon"), "publica"),
    ("qualquer-coisa", "desconhecida"),
    ("a.%%%.c", "desconhecida"),
])
def test_tipo_da_chave(chave, tipo):
    assert diag.tipo_da_chave(chave) == tipo


def test_chave_publica_no_lugar_da_secreta(falso):
    falso.erros["rpc/registrar_uso"] = httpx.Response(401, json={"code": "42501", "message": "permission denied"})
    r = conferir(falso, chave="sb_publishable_xyz")
    itens = por_id(r)
    assert r["pronto"] is False
    assert itens["chave"]["situacao"] == "erro"
    assert "PÚBLICA" in itens["chave"]["detalhe"]
    assert "recusou a chave" in itens["gravacao"]["detalhe"]


def test_tabelas_nao_criadas_pede_o_schema(falso):
    falso.erros["oficina_sus"] = httpx.Response(404, json={"code": "PGRST205", "message": "Could not find the table"})
    falso.erros["rpc/registrar_uso"] = httpx.Response(404, json={"code": "PGRST202"})
    r = conferir(falso)
    itens = por_id(r)
    assert r["pronto"] is False
    assert "tabelas" not in itens  # nem todas existem
    assert "schema.sql" in itens["tabela_oficina_sus"]["detalhe"]
    assert "registrar_uso" in itens["gravacao"]["detalhe"] and "schema.sql" in itens["gravacao"]["detalhe"]
    assert itens["oficinas"]["detalhe"] == "CRAS-NOVA-2027"  # as outras tabelas continuam conferidas


def test_endereco_errado_para_logo_e_explica(falso):
    falso.erros["*"] = httpx.ConnectError("nome não encontrado")
    r = conferir(falso)
    erros = [i for i in r["verificacoes"] if i["situacao"] == "erro"]
    assert [i["id"] for i in erros] == ["tabela_uso_diario"]  # não repete a mesma falha 4 vezes
    assert "SUPABASE_URL" in erros[0]["detalhe"] and "Restore project" in erros[0]["detalhe"]
    assert "gravacao" not in por_id(r)
    assert len(falso.pedidos) == 1


def test_projeto_pausado_ou_fora_do_ar(falso):
    falso.erros["*"] = httpx.Response(503, json={"message": "fora do ar"})
    detalhe = por_id(conferir(falso))["tabela_uso_diario"]["detalhe"]
    assert "Restore project" in detalhe


def test_endereco_do_painel_do_site(falso):
    r = conferir(falso, url="https://supabase.com/dashboard/project/abcdefghijklmnop")
    assert por_id(r)["endereco"]["situacao"] == "erro"
    assert "Project URL" in por_id(r)["endereco"]["detalhe"]


def test_endereco_copiado_com_rest_v1_funciona(falso):
    r = conferir(falso, url=URL + "/rest/v1/")
    assert por_id(r)["endereco"]["situacao"] == "ok"
    assert all(p[1].count("/rest/v1") == 1 for p in falso.pedidos)


def test_nenhuma_oficina_e_so_aviso(falso):
    falso.oficinas = []
    r = conferir(falso)
    assert r["pronto"] is True
    assert por_id(r)["oficinas"]["situacao"] == "aviso"


def test_envio_da_contagem_falhou(falso):
    cliente = ClienteSupabase(URL, CHAVE, transport=httpx.MockTransport(lambda req: httpx.Response(503)))
    contagem = estat.Estatisticas(None, remoto=cliente)
    contagem.registrar("app_aberto")
    asyncio.run(contagem.enviar())
    assert contagem.ultimo_erro
    r = conferir(falso, estatisticas=contagem)
    assert por_id(r)["contagem"]["situacao"] == "erro"
    assert "1 contagens" in por_id(r)["contagem"]["detalhe"]
    # quando o envio volta a funcionar, o erro some
    contagem.remoto = ClienteSupabase(URL, CHAVE, transport=httpx.MockTransport(falso))
    asyncio.run(contagem.enviar())
    assert contagem.ultimo_erro is None


def test_sem_supabase_diz_o_que_falta():
    r = asyncio.run(diag.diagnosticar(
        url="https://x.supabase.co", chave="", cliente=None,
        estatisticas=estat.Estatisticas(None), material_ok=False, codigos_locais=["OF-B", "OF-A"],
    ))
    itens = por_id(r)
    assert r["banco"] == "arquivo" and r["pronto"] is False
    assert "SUPABASE_SERVICE_KEY" in itens["configuracao"]["detalhe"]
    assert "SUPABASE_URL" not in itens["configuracao"]["detalhe"]
    assert r["oficinas_ativas"] == ["OF-A", "OF-B"]
    assert itens["material"]["situacao"] == "erro"


# --- o endereço /diagnostico -------------------------------------------------

def test_diagnostico_exige_a_senha(client, monkeypatch):
    assert client.get("/diagnostico").status_code == 404  # sem STATS_TOKEN: desligado
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    assert client.get("/diagnostico", headers={"Authorization": "Bearer errada"}).status_code == 404


def test_diagnostico_sem_supabase(client, monkeypatch):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    r = client.get("/diagnostico", headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-store"
    corpo = r.json()
    assert corpo["banco"] == "arquivo" and corpo["pronto"] is False
    assert por_id(corpo)["material"]["situacao"] == "ok"


def test_diagnostico_com_supabase(client, monkeypatch, falso):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    cliente = ClienteSupabase(URL, CHAVE, transport=httpx.MockTransport(falso))
    monkeypatch.setattr(main, "banco", cliente)
    monkeypatch.setattr(main, "SUPABASE_URL", URL)
    monkeypatch.setattr(main, "SUPABASE_SERVICE_KEY", CHAVE)
    monkeypatch.setattr(main, "estatisticas", estat.Estatisticas(None, remoto=cliente))
    corpo = client.get("/diagnostico", headers={"Authorization": f"Bearer {TOKEN}"}).json()
    assert corpo["pronto"] is True
    assert corpo["oficinas_ativas"] == ["CRAS-NOVA-2027"]
    assert "NAO_PODE_APARECER" not in json.dumps(corpo)


def test_diagnostico_tem_limite_de_pedidos(client, monkeypatch):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    codigos = [client.get("/diagnostico", headers={"Authorization": f"Bearer {TOKEN}"}).status_code for _ in range(11)]
    assert codigos[:10] == [200] * 10 and codigos[10] == 429


def test_cors_libera_o_diagnostico_para_o_painel(client):
    r = client.options("/diagnostico", headers={
        "Origin": "https://erik-breno.github.io",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "https://erik-breno.github.io"


def test_contagem_pendente_aparece(falso):
    cliente = ClienteSupabase(URL, CHAVE, transport=httpx.MockTransport(falso))
    contagem = estat.Estatisticas(None, remoto=cliente)
    contagem.pendentes = Counter({("2026-12-15", "app_aberto"): 3})
    assert "3 contagens" in por_id(conferir(falso, estatisticas=contagem))["contagem"]["detalhe"]
