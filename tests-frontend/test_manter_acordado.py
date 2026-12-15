"""Programa que mantém o servidor acordado nas oficinas (ferramentas/manter_acordado.py).

Não acessa o servidor de verdade nem espera: o relógio e o "toque" são falsos.
"""

import json
import sys
from datetime import datetime, timedelta

import pytest

from conftest import RAIZ

sys.path.insert(0, str(RAIZ / "ferramentas"))
import manter_acordado as ma  # noqa: E402


def hora(texto):
    """'2027-03-15 13:20' no horário de Santarém."""
    return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=ma.FUSO)


def agenda(tmp_path, *oficinas):
    arquivo = tmp_path / "agenda.json"
    arquivo.write_text(json.dumps({"oficinas": list(oficinas)}), encoding="utf-8")
    return arquivo


class Relogio:
    """Relógio falso: dormir() só avança os ponteiros."""

    def __init__(self, inicio):
        self.agora = inicio
        self.toques = []

    def __call__(self):
        return self.agora

    def dormir(self, segundos):
        self.agora += timedelta(seconds=segundos)

    def tocar(self):
        self.toques.append(self.agora)
        return "servidor respondeu (200) em 0.3 s"


def rodar(argv, inicio, arquivo):
    relogio = Relogio(hora(inicio))
    codigo = ma.main([*argv, "--agenda", str(arquivo)], agora=relogio.agora,
                     tocar_fn=relogio.tocar, dormir=relogio.dormir, relogio=relogio)
    return codigo, relogio.toques


OFICINA = {"data": "2027-03-15", "inicio": "14:00", "fim": "17:00"}


def test_agenda_publicada_e_valida():
    ma.ler_agenda(ma.AGENDA)  # falha com a explicação, se a equipe escrever algo errado


def test_sem_oficina_toca_uma_vez(tmp_path):
    codigo, toques = rodar([], "2027-03-15 09:00", agenda(tmp_path, OFICINA))
    assert codigo == 0 and len(toques) == 1


def test_oficina_acorda_45_minutos_antes_e_vai_ate_o_fim(tmp_path):
    arquivo = agenda(tmp_path, OFICINA)
    assert len(rodar([], "2027-03-15 13:10", arquivo)[1]) == 1  # cedo demais: um toque só
    codigo, toques = rodar([], "2027-03-15 13:20", arquivo)
    assert codigo == 0
    assert toques[0] == hora("2027-03-15 13:20")
    assert toques[-1] == hora("2027-03-15 17:00")
    intervalos = {b - a for a, b in zip(toques, toques[1:])}
    assert max(intervalos) <= ma.INTERVALO  # nunca passa de 4 min sem tocar


def test_execucao_atrasada_no_meio_da_oficina_ainda_vale(tmp_path):
    codigo, toques = rodar([], "2027-03-15 16:30", agenda(tmp_path, OFICINA))
    assert toques[0] == hora("2027-03-15 16:30") and toques[-1] == hora("2027-03-15 17:00")


def test_depois_do_fim_toca_uma_vez(tmp_path):
    assert len(rodar([], "2027-03-15 17:00", agenda(tmp_path, OFICINA))[1]) == 1


def test_botao_run_workflow_mantem_por_n_horas(tmp_path):
    codigo, toques = rodar(["--horas", "2"], "2027-03-20 08:00", agenda(tmp_path))
    assert codigo == 0
    assert toques[-1] == hora("2027-03-20 10:00")
    assert len(toques) == 2 * 60 // 4 + 1


@pytest.mark.parametrize("horas", ["0", "7", "-1"])
def test_horas_fora_do_limite(tmp_path, horas):
    assert rodar(["--horas", horas], "2027-03-20 08:00", agenda(tmp_path))[0] == 2


def test_oficinas_no_mesmo_dia_vai_ate_a_ultima_que_ja_comecou(tmp_path):
    manha = {"data": "2027-03-15", "inicio": "09:00", "fim": "11:00"}
    tarde = {"data": "2027-03-15", "inicio": "11:30", "fim": "13:00"}
    toques = rodar([], "2027-03-15 10:50", agenda(tmp_path, manha, tarde))[1]
    assert toques[-1] == hora("2027-03-15 13:00")  # 10:50 já está a 40 min da oficina da tarde


@pytest.mark.parametrize("item,mensagem", [
    ({"data": "15/03/2027", "inicio": "14:00", "fim": "17:00"}, "ano-mês-dia"),
    ({"data": "2027-03-15", "inicio": "14h", "fim": "17:00"}, "hora:minuto"),
    ({"data": "2027-03-15", "inicio": "17:00", "fim": "14:00"}, "depois do"),
    ({"data": "2027-03-15", "inicio": "08:00", "fim": "17:00"}, "muito longa"),
    ({"data": "2027-03-15", "inicio": "14:00", "fim": "17:00", "local": "CRAS"}, "sem local"),
])
def test_agenda_com_erro_explica_o_problema(tmp_path, item, mensagem):
    with pytest.raises(ma.AgendaInvalida, match=mensagem):
        ma.ler_agenda(agenda(tmp_path, item))


def test_agenda_com_erro_nao_impede_o_toque(tmp_path, capsys):
    arquivo = tmp_path / "agenda.json"
    arquivo.write_text("{ oficinas: [", encoding="utf-8")
    codigo, toques = rodar([], "2027-03-15 14:00", arquivo)
    assert codigo == 0 and len(toques) == 1
    assert "Agenda com problema" in capsys.readouterr().err
