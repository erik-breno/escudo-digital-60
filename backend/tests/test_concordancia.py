"""Precisão do Detetive no uso real: respostas de "A análise estava certa?"."""

from collections import Counter

import pytest

import estatisticas as estat
import main

TOKEN = "senha-da-equipe-123"


def dias():
    return {
        "2027-03-10": Counter({"analise:alto": 30, "analise:medio": 10, "analise:baixo": 20,
                               "avaliacao:certa_alto": 9, "avaliacao:errada_alto": 1,
                               "avaliacao:certa_baixo": 3, "avaliacao:errada_baixo": 2,
                               "app_aberto": 50}),
        "2027-03-28": Counter({"analise:alto": 10, "avaliacao:certa_alto": 5}),
        "2027-04-02": Counter({"analise:medio": 8, "avaliacao:certa_medio": 2, "avaliacao:errada_medio": 2}),
    }


def test_wilson_bate_com_valores_conhecidos():
    # 8 de 10: intervalo de Wilson de 95% = 49,0% a 94,3%
    assert estat.wilson(8, 10) == [49.0, 94.3]
    assert estat.wilson(0, 0) is None
    inf, sup = estat.wilson(10, 10)
    assert sup == 100.0 and inf < 100.0  # nunca passa de 100%


def test_concordancia_geral_e_por_nivel():
    c = estat.concordancia(dias())
    assert (c["certa"], c["errada"], c["avaliacoes"], c["analises"]) == (19, 5, 24, 78)
    assert c["concordancia_pct"] == round(100 * 19 / 24, 1)
    assert c["taxa_resposta_pct"] == round(100 * 24 / 78, 1)
    inf, sup = c["ic95_pct"]
    assert inf < c["concordancia_pct"] < sup
    alto = c["por_nivel"]["alto"]
    assert (alto["certa"], alto["errada"], alto["analises"]) == (14, 1, 40)
    baixo = c["por_nivel"]["baixo"]
    assert baixo["concordancia_pct"] == 60.0  # 3 de 5


def test_concordancia_por_mes():
    c = estat.concordancia(dias())
    assert [m["mes"] for m in c["por_mes"]] == ["2027-03", "2027-04"]
    marco, abril = c["por_mes"]
    assert (marco["certa"], marco["errada"]) == (17, 3)  # soma os dois dias de março
    assert abril["concordancia_pct"] == 50.0
    assert abril["por_nivel"]["alto"]["concordancia_pct"] is None  # ninguém respondeu: sem número
    assert abril["por_nivel"]["alto"]["ic95_pct"] is None


def test_sem_respostas_nao_inventa_numero():
    c = estat.concordancia({"2027-03-10": Counter({"analise:alto": 4})})
    assert c["avaliacoes"] == 0
    assert c["concordancia_pct"] is None and c["ic95_pct"] is None
    assert c["taxa_resposta_pct"] == 0.0
    vazio = estat.concordancia({})
    assert vazio["analises"] == 0 and vazio["taxa_resposta_pct"] is None and vazio["por_mes"] == []


def test_planilha_da_concordancia():
    linhas = estat.csv_concordancia(estat.concordancia(dias())).strip().splitlines()
    assert linhas[0] == ("mes;nivel;analises;avaliacoes;certa;errada;"
                         "concordancia_pct;ic95_inf_pct;ic95_sup_pct;taxa_resposta_pct")
    assert len(linhas) == 1 + 4 * 3  # total + 2 meses, cada um com "todos" + 3 níveis
    assert linhas[1].startswith("total;todos;78;24;19;5;79,2;")
    assert "2027-04;alto;0;0;0;0;;;;" in linhas  # sem respostas: células vazias


def test_resumo_traz_a_concordancia():
    e = estat.Estatisticas(None)
    e.registrar("analise", "alto")
    e.registrar("avaliacao", "certa_alto")
    c = e.resumo()["concordancia"]
    assert c["concordancia_pct"] == 100.0
    assert c["por_mes"][0]["mes"] == estat.Estatisticas.hoje()[:7]


@pytest.fixture
def com_dados(monkeypatch):
    monkeypatch.setenv("STATS_TOKEN", TOKEN)
    monkeypatch.setattr(main.estatisticas, "por_dia", dias())


def test_endereco_da_planilha(client, com_dados):
    r = client.get("/estatisticas?formato=concordancia", headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert 'filename="detetive-concordancia.csv"' in r.headers["content-disposition"]
    assert r.content.decode("utf-8-sig").startswith("mes;nivel;")


def test_json_do_relatorio_traz_a_concordancia(client, com_dados):
    dados = client.get("/estatisticas", headers={"Authorization": f"Bearer {TOKEN}"}).json()
    assert dados["concordancia"]["avaliacoes"] == 24


def test_planilha_exige_senha(client, com_dados):
    assert client.get("/estatisticas?formato=concordancia").status_code == 404
