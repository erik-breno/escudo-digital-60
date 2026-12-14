"""Confere o arquivo dados/cenarios.json (cenários do simulador).

Se alguém da equipe editar o arquivo e esquecer uma vírgula ou um campo,
este teste falha no GitHub e mostra qual cenário tem o problema.
"""

import json
from pathlib import Path

import pytest

ARQUIVO = Path(__file__).resolve().parents[2] / "dados" / "cenarios.json"

CAMPOS_CENARIO = {"title", "context", "avatar", "sender", "subsender", "message", "options", "highlights", "tips"}
CAMPOS_OPCAO = {"text", "isSafe", "resultTitle", "resultSummary"}


def _cenarios():
    with open(ARQUIVO, encoding="utf-8") as f:
        return json.load(f)


def test_arquivo_e_json_valido_com_cenarios():
    cenarios = _cenarios()
    assert isinstance(cenarios, list)
    assert len(cenarios) >= 1


@pytest.mark.parametrize("n", range(len(_cenarios())))
def test_cenario_completo(n):
    sc = _cenarios()[n]
    nome = f"Cenário na posição {n + 1} ({sc.get('title', 'sem título')!r})"

    faltando = CAMPOS_CENARIO - sc.keys()
    assert not faltando, f"{nome}: faltam os campos {sorted(faltando)}"
    sobrando = sc.keys() - CAMPOS_CENARIO
    assert not sobrando, f"{nome}: campos desconhecidos {sorted(sobrando)} (erro de digitação?)"

    for campo in ("title", "context", "avatar", "sender", "message"):
        assert isinstance(sc[campo], str) and sc[campo].strip(), f"{nome}: '{campo}' está vazio"

    opcoes = sc["options"]
    assert isinstance(opcoes, list) and len(opcoes) >= 2, f"{nome}: precisa de pelo menos 2 opções"
    for i, op in enumerate(opcoes, 1):
        assert set(op.keys()) == CAMPOS_OPCAO, f"{nome}, opção {i}: campos devem ser {sorted(CAMPOS_OPCAO)}"
        assert isinstance(op["isSafe"], bool), f"{nome}, opção {i}: 'isSafe' deve ser true ou false (sem aspas)"
        for campo in ("text", "resultTitle", "resultSummary"):
            assert isinstance(op[campo], str) and op[campo].strip(), f"{nome}, opção {i}: '{campo}' está vazio"
    assert any(op["isSafe"] for op in opcoes), f"{nome}: nenhuma opção segura (isSafe: true)"
    assert not all(op["isSafe"] for op in opcoes), f"{nome}: todas as opções são seguras"

    assert isinstance(sc["tips"], list) and sc["tips"], f"{nome}: precisa de pelo menos 1 dica"
    assert all(isinstance(t, str) and t.strip() for t in sc["tips"]), f"{nome}: há dica vazia"

    # Cada trecho marcado em amarelo precisa estar escrito IGUAL na mensagem
    for trecho in sc["highlights"]:
        assert trecho in sc["message"], (
            f"{nome}: o destaque {trecho!r} não aparece na mensagem "
            "(confira acentos, maiúsculas e espaços)"
        )
