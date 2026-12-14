"""Exemplos de classificação nas instruções do Gemini (few-shot)."""

import difflib
import json

import pytest

import main
import privacidade
from avaliacao import avaliar_detetive as av

EXEMPLOS = main.carregar_exemplos()


def test_arquivo_tem_os_tres_niveis():
    niveis = [ex["nivel_risco"] for ex in EXEMPLOS]
    assert {"ALTO", "MEDIO", "BAIXO"} <= set(niveis)
    # Mensagens seguras também: elas ensinam a NÃO dar alarme falso
    assert niveis.count("BAIXO") >= 3


def test_exemplos_vao_nas_instrucoes(client, fake_models):
    client.post("/analisar", json={"text": "Oi, tudo bem?"})
    instrucoes = fake_models.calls[0]["config"].system_instruction
    assert instrucoes.startswith(main.PROMPT_BASE.rstrip())
    assert "EXEMPLOS DE CLASSIFICAÇÃO" in instrucoes
    for ex in EXEMPLOS:
        assert ex["mensagem"] in instrucoes
    # O formato da resposta continua pedido
    assert '"nivel_risco": "ALTO" | "MEDIO" | "BAIXO"' in instrucoes


def test_sem_exemplos_volta_ao_prompt_original():
    assert main.montar_prompt([]) == main.PROMPT_BASE


def test_arquivo_ausente_ou_invalido(tmp_path):
    assert main.carregar_exemplos(str(tmp_path / "nao-existe.json")) == []
    ruim = tmp_path / "ruim.json"
    ruim.write_text(json.dumps({"exemplos": [{"mensagem": "oi", "nivel_risco": "TALVEZ", "motivo": "x"}]}),
                    encoding="utf-8")
    with pytest.raises(ValueError, match="exemplo 1"):
        main.carregar_exemplos(str(ruim))


def test_exemplos_ja_estao_como_a_ia_recebe():
    # O app esconde dados pessoais antes de mandar à IA; os exemplos não podem trazer CPF,
    # telefone, e-mail ou chave Pix de verdade
    for ex in EXEMPLOS:
        assert privacidade.esconder_dados_pessoais(ex["mensagem"]) == ex["mensagem"], ex["mensagem"]


def test_exemplos_nao_copiam_o_conjunto_de_avaliacao():
    # Exemplo igual a uma mensagem da medição seria "ver a resposta antes da prova"
    for ex in EXEMPLOS:
        for m in av.carregar_conjunto():
            parecido = difflib.SequenceMatcher(None, ex["mensagem"].lower(), m["texto"].lower()).ratio()
            assert parecido < 0.6, f"exemplo parecido demais com {m['id']} ({parecido:.0%})"


def test_avaliacao_compara_com_e_sem_exemplos(fake_models, monkeypatch):
    monkeypatch.setattr(main, "SYSTEM_PROMPT", main.SYSTEM_PROMPT)  # restaura no fim
    analisar, info = av.analisador_local(sem_exemplos=True)
    analisar("Oi, tudo bem?")
    assert info["exemplos"] == 0
    assert "EXEMPLOS DE CLASSIFICAÇÃO" not in fake_models.calls[-1]["config"].system_instruction

    analisar, info_com = av.analisador_local()
    analisar("Oi, tudo bem?")
    assert info_com["exemplos"] == len(EXEMPLOS)
    assert "EXEMPLOS DE CLASSIFICAÇÃO" in fake_models.calls[-1]["config"].system_instruction
    assert info["prompt_hash"] != info_com["prompt_hash"]
