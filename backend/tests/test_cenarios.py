"""Confere o arquivo dados/cenarios.json (cenários do simulador).

Se alguém da equipe editar o arquivo e esquecer uma vírgula ou um campo,
este teste falha no GitHub e mostra qual cenário tem o problema.
"""

import json
import re
from pathlib import Path

import pytest

ARQUIVO = Path(__file__).resolve().parents[2] / "dados" / "cenarios.json"

CAMPOS_CENARIO = {"id", "title", "context", "avatar", "sender", "subsender", "message", "options", "highlights",
                  "tips", "selo"}
CAMPOS_OPCIONAIS = {"linkDica", "regiao", "ligacao"}
VOZES = {"padrao", "masculina"}  # as mesmas do /falar/preparar
URL_RE = re.compile(r"https?://\S+")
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
    sobrando = sc.keys() - CAMPOS_CENARIO - CAMPOS_OPCIONAIS
    assert not sobrando, f"{nome}: campos desconhecidos {sorted(sobrando)} (erro de digitação?)"

    assert re.fullmatch(r"[a-z0-9-]{3,40}", sc["id"]), f"{nome}: 'id' só com letras minúsculas, números e hífen"
    selo = sc["selo"]
    assert isinstance(selo, dict) and selo.get("emoji", "").strip() and selo.get("nome", "").strip(), (
        f"{nome}: 'selo' precisa de 'emoji' e 'nome'"
    )
    # Link na mensagem: a pessoa pode tocar nele, então precisa da explicação
    if URL_RE.search(sc["message"]):
        assert sc.get("linkDica", "").strip(), f"{nome}: a mensagem tem link; escreva o 'linkDica'"

    if "regiao" in sc:
        assert isinstance(sc["regiao"], str) and 2 <= len(sc["regiao"].strip()) <= 30, (
            f"{nome}: 'regiao' é o nome curto do lugar, ex.: \"Pará\""
        )

    # Cenário de ligação: a "message" é o que a pessoa fala (lido em voz alta)
    if "ligacao" in sc:
        lig = sc["ligacao"]
        assert isinstance(lig, dict) and set(lig) <= {"voz"}, f"{nome}: 'ligacao' é algo como {{\"voz\": \"masculina\"}}"
        assert lig.get("voz", "padrao") in VOZES, f"{nome}: 'voz' da ligação deve ser uma de {sorted(VOZES)}"
        assert not URL_RE.search(sc["message"]), f"{nome}: ligação não tem link; tire o endereço da fala"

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


def test_ids_e_selos_nao_se_repetem():
    cenarios = _cenarios()
    ids = [c["id"] for c in cenarios]
    assert len(ids) == len(set(ids)), "há 'id' repetido"
    nomes = [c["selo"]["nome"] for c in cenarios]
    assert len(nomes) == len(set(nomes)), "há selo com nome repetido"


def test_vozes_iguais_as_do_servidor():
    import main
    assert VOZES == set(main.VOZES)
