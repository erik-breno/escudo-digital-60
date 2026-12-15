"""Confere o arquivo dados/golpe-da-semana.json (aviso "Golpe da semana" do início).

A equipe edita este arquivo a cada golpe novo. Se faltar um campo, a data
estiver escrita errado ou o cenário indicado não existir, o teste falha no
GitHub e diz o que corrigir.
"""

import json
import re
from datetime import date
from pathlib import Path

DADOS = Path(__file__).resolve().parents[2] / "dados"
ARQUIVO = DADOS / "golpe-da-semana.json"

OBRIGATORIOS = {"id", "titulo", "resumo", "sinais", "oQueFazer", "publicadoEm", "validoAte"}
OPCIONAIS = {"cenario"}


def _golpe():
    with open(ARQUIVO, encoding="utf-8") as f:
        return json.load(f)


def _data(g, campo):
    valor = g[campo]
    assert isinstance(valor, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor), (
        f"'{campo}' deve ser uma data no formato ano-mês-dia, ex.: \"2026-12-14\""
    )
    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise AssertionError(f"'{campo}' não é uma data que existe: {valor!r}")


def test_campos():
    g = _golpe()
    assert isinstance(g, dict), "o arquivo deve ser um objeto { ... }"
    faltando = OBRIGATORIOS - g.keys()
    assert not faltando, f"faltam os campos {sorted(faltando)}"
    sobrando = g.keys() - OBRIGATORIOS - OPCIONAIS
    assert not sobrando, f"campos desconhecidos {sorted(sobrando)} (erro de digitação?)"
    assert re.fullmatch(r"[a-z0-9-]{3,60}", g["id"]), "'id' só com letras minúsculas, números e hífen"


def test_textos():
    g = _golpe()
    assert isinstance(g["titulo"], str) and 3 <= len(g["titulo"].strip()) <= 80, "'titulo' curto (até 80 letras)"
    assert isinstance(g["resumo"], str) and 20 <= len(g["resumo"].strip()) <= 600, "'resumo' entre 20 e 600 letras"
    assert isinstance(g["oQueFazer"], str) and g["oQueFazer"].strip(), "'oQueFazer' está vazio"
    sinais = g["sinais"]
    assert isinstance(sinais, list) and 1 <= len(sinais) <= 5, "'sinais' é uma lista de 1 a 5 frases"
    assert all(isinstance(s, str) and s.strip() for s in sinais), "há sinal vazio"
    # Endereço de golpe escrito por extenso vira link para alguém copiar: escreva sem "http"
    for texto in [g["resumo"], g["oQueFazer"], *sinais]:
        assert not re.search(r"https?://", texto), "não ponha links com http:// no aviso"


def test_datas():
    g = _golpe()
    inicio, fim = _data(g, "publicadoEm"), _data(g, "validoAte")
    assert inicio <= fim, "'validoAte' deve ser depois de 'publicadoEm'"
    assert (fim - inicio).days <= 62, "o aviso fica no ar no máximo 2 meses; publique um golpe novo"


def test_cenario_existe():
    g = _golpe()
    if "cenario" not in g:
        return
    with open(DADOS / "cenarios.json", encoding="utf-8") as f:
        ids = {c["id"] for c in json.load(f)}
    assert g["cenario"] in ids, f"'cenario' {g['cenario']!r} não existe em cenarios.json (veja os 'id' de lá)"
