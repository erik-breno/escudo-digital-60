"""Medição da precisão do Detetive (avaliacao/avaliar_detetive.py), sem chamar o Gemini de verdade."""

import json

import pytest

import main
from avaliacao import avaliar_detetive as av

MENSAGENS = av.carregar_conjunto()


# ---------- Conjunto de mensagens ----------

def test_conjunto_tem_golpes_e_mensagens_seguras():
    golpes = [m for m in MENSAGENS if m["golpe"]]
    seguras = [m for m in MENSAGENS if not m["golpe"]]
    assert len(golpes) >= 15 and len(seguras) >= 15
    # Equilibrado: um lado não pode ter mais que o dobro do outro
    assert max(len(golpes), len(seguras)) <= 2 * min(len(golpes), len(seguras))


def test_conjunto_campos():
    for m in MENSAGENS:
        assert m["categoria"].strip(), m["id"]
        assert m["origem"] in av.ORIGENS
        assert len(m["texto"]) <= main.MAX_TEXT_CHARS


def test_conjunto_recusa_erros(tmp_path):
    arquivo = tmp_path / "m.json"
    arquivo.write_text(json.dumps({"mensagens": [
        {"id": "a", "golpe": True, "texto": "x"},
        {"id": "a", "golpe": False, "texto": "y"},
    ]}), encoding="utf-8")
    with pytest.raises(ValueError, match="repetido"):
        av.carregar_conjunto(arquivo)
    arquivo.write_text(json.dumps({"mensagens": [{"id": "a", "golpe": "sim", "texto": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError, match="true ou false"):
        av.carregar_conjunto(arquivo)


# ---------- Contas ----------

def _linha(id_, golpe, nivel, categoria="c", rep=1):
    return {"id": id_, "categoria": categoria, "origem": "exemplo-escrito", "golpe": golpe,
            "repeticao": rep, "nivel": nivel, "verificacao_extra": False, "titulo": "t",
            "segundos": 1.0, "erro": None if nivel else "falhou"}


LINHAS = [
    _linha("g1", True, "ALTO"), _linha("g2", True, "ALTO"), _linha("g3", True, "MEDIO"),
    _linha("g4", True, "BAIXO"),                                   # golpe que passou
    _linha("s1", False, "BAIXO"), _linha("s2", False, "BAIXO"), _linha("s3", False, "BAIXO"),
    _linha("s4", False, "MEDIO"),                                  # alarme falso na leitura cautelosa
    _linha("s5", False, None),                                     # falha: fica fora da conta
]


def test_metricas_leitura_cautelosa():
    m = av.metricas(LINHAS, "cautelosa")
    assert (m["vp"], m["fn"], m["vn"], m["fp"]) == (3, 1, 3, 1)
    assert m["analises"] == 8 and m["falhas"] == 1
    assert m["acuracia"] == pytest.approx(6 / 8)
    assert m["sensibilidade"] == pytest.approx(3 / 4)
    assert m["especificidade"] == pytest.approx(3 / 4)
    assert m["precisao"] == pytest.approx(3 / 4)
    assert m["f1"] == pytest.approx(3 / 4)


def test_metricas_leitura_estrita():
    m = av.metricas(LINHAS, "estrita")
    assert (m["vp"], m["fn"], m["vn"], m["fp"]) == (2, 2, 4, 0)
    assert m["precisao"] == 1.0
    assert m["sensibilidade"] == pytest.approx(0.5)


def test_metricas_sem_dados_nao_quebram():
    m = av.metricas([], "cautelosa")
    assert m["acuracia"] is None and m["f1"] is None and m["acuracia_ic95"] is None


def test_intervalo_de_wilson():
    lo, hi = av.wilson(8, 10)
    assert lo == pytest.approx(0.4902, abs=1e-3)
    assert hi == pytest.approx(0.9433, abs=1e-3)
    assert av.wilson(0, 0) == (0.0, 0.0)
    assert av.wilson(10, 10)[1] == pytest.approx(1.0)


def test_niveis_categorias_e_consistencia():
    assert av.matriz_por_nivel(LINHAS) == {
        "golpe": {"ALTO": 2, "MEDIO": 1, "BAIXO": 1},
        "seguro": {"ALTO": 0, "MEDIO": 1, "BAIXO": 3},
    }
    repetidas = [_linha("a", True, "ALTO", rep=1), _linha("a", True, "ALTO", rep=2),
                 _linha("b", False, "BAIXO", rep=1), _linha("b", False, "MEDIO", rep=2)]
    assert av.consistencia(repetidas) == 0.5
    assert av.consistencia(LINHAS) is None


def test_normaliza_nivel():
    assert av.normalizar_nivel("Médio") == "MEDIO"
    assert av.normalizar_nivel(" alto ") == "ALTO"
    assert av.normalizar_nivel("talvez") is None


# ---------- Avaliação ----------

def test_avaliar_tenta_de_novo_e_registra_falhas():
    chamadas = []

    def analisar(texto):
        chamadas.append(texto)
        if texto == "quebra":
            raise RuntimeError("cota esgotada")
        if texto == "instavel" and chamadas.count("instavel") == 1:
            raise RuntimeError("falha passageira")
        return {"nivel_risco": "ALTO", "titulo_alerta": "Golpe", "verificacao_extra": True}

    mensagens = [{"id": "1", "golpe": True, "texto": "ok"},
                 {"id": "2", "golpe": True, "texto": "instavel"},
                 {"id": "3", "golpe": False, "texto": "quebra"}]
    pausas = []
    linhas = av.avaliar(mensagens, analisar, pausa=2, tentativas=2, dormir=pausas.append, espera_falha=5)
    assert [l["nivel"] for l in linhas] == ["ALTO", "ALTO", None]
    assert "cota esgotada" in linhas[2]["erro"]
    assert linhas[0]["verificacao_extra"] is True
    assert chamadas.count("quebra") == 2      # tentou de novo antes de desistir
    assert 2 in pausas                        # respeitou a pausa entre mensagens
    assert 5 in pausas                        # esperou antes de tentar de novo


def test_relatorio_e_csv():
    resumo = av.resumir(LINHAS, {"data": "14/12/2026 10:00", "conjunto": "m.json", "conjunto_hash": "abc",
                                 "prompt_hash": "def", "modelos": ["gemini-x"], "mensagens": 9, "repeticoes": 1})
    texto = av.relatorio_markdown(LINHAS, resumo)
    assert "| Acurácia | 75,0% (IC 95%:" in texto
    assert "| Era golpe | 3 | 1 (golpe que passou) |" in texto
    assert "Todas as mensagens foram escritas pela equipe" in texto
    assert "| g4 | golpe | BAIXO |" in texto
    assert "- s5: falhou" in texto

    csv = av.resultados_csv(LINHAS)
    assert csv.startswith("﻿id;categoria;origem;golpe;repeticao;nivel;acertou")
    assert "g4;c;exemplo-escrito;1;1;BAIXO;0;" in csv
    assert "s5;c;exemplo-escrito;0;1;;;" in csv


def test_programa_completo_usa_o_caminho_do_app(fake_models, tmp_path, capsys):
    # Gemini falso sempre diz ALTO: pega todos os golpes e erra todas as seguras
    analisar, info = av.analisador_local()
    assert info["prompt_hash"] and info["modelos"] == main.MODELOS_IA
    saida = tmp_path / "res"
    resumo = av.main(["--limite", "3", "--pausa", "0", "--saida", str(saida)], analisador=lambda: (analisar, info))

    m = resumo["metricas"]["cautelosa"]
    assert (m["vp"], m["fn"], m["vn"], m["fp"]) == (3, 0, 0, 3)
    assert len(fake_models.calls) == 6
    # O texto passou pela máscara de dados pessoais antes de chegar ao "Gemini"
    enviados = " ".join(str(c["contents"]) for c in fake_models.calls)
    assert "lucas.ajuda2026@gmail.com" not in enviados
    for nome in ("relatorio.md", "resultados.csv", "resumo.json"):
        assert (saida / nome).exists()
    assert json.loads((saida / "resumo.json").read_text(encoding="utf-8"))["info"]["mensagens"] == 6
    assert "[6/6]" in capsys.readouterr().out
    # A avaliação não deixa o limite do app "gasto"
    assert main.rate_limiter.allow("analisar:testclient", main.RATE_LIMITS["analisar"])
