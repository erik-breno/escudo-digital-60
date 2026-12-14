"""Contagem anônima de uso, para o relatório do PET.

O que é guardado: só contadores por dia, por exemplo
    {"2026-12-14": {"analise:alto": 3, "ligacao:190": 1}}

O que NÃO é guardado: IP, mensagens, prints, horário exato, identificador do
aparelho ou qualquer coisa que permita saber QUEM usou o app.

Os contadores ficam num arquivo JSON (variável STATS_FILE). Atenção: no plano
gratuito do Render o disco é apagado a cada nova publicação (deploy) ou
reinício; baixe o relatório (/estatisticas?formato=csv) antes de publicar.
"""

import csv
import io
import json
import logging
import os
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

logger = logging.getLogger("escudo.estatisticas")

# Horário de Santarém (UTC-3, sem horário de verão): o "dia" do relatório é o dia local
FUSO_SANTAREM = timezone(timedelta(hours=-3))

# Eventos aceitos e, para cada um, os detalhes permitidos (None = sem detalhe).
# Lista fechada: nada que o navegador mande fora daqui é contado.
NIVEIS = ("alto", "medio", "baixo")
EVENTOS: Dict[str, Optional[frozenset]] = {
    # enviados pelo app
    "app_aberto": None,
    "simulador_resposta": frozenset({"certa", "errada"}),
    "simulador_concluido": None,
    "emergencia_aberta": None,
    "ligacao": frozenset({"190", "135", "145", "procon", "contato"}),
    "resultado_compartilhado": frozenset({"familiar", "contato"}),
    "avaliacao": frozenset(f"{r}_{n}" for r in ("certa", "errada") for n in NIVEIS),
    # contados pelo próprio servidor
    "analise": frozenset(NIVEIS),
    "analise_tipo": frozenset({"texto", "print", "texto_e_print"}),
    "analise_elevada": None,
    "analise_falhou": None,
}

# Eventos que o navegador pode enviar (os de análise só o servidor conta)
EVENTOS_DO_APP = frozenset(
    {"app_aberto", "simulador_resposta", "simulador_concluido", "emergencia_aberta",
     "ligacao", "resultado_compartilhado", "avaliacao"}
)

DIAS_GUARDADOS = 400
INTERVALO_GRAVACAO_S = 30


def chave_valida(evento: str, detalhe: Optional[str]) -> Optional[str]:
    """Devolve a chave do contador ("evento" ou "evento:detalhe") ou None se não for aceita."""
    if evento not in EVENTOS:
        return None
    permitidos = EVENTOS[evento]
    if permitidos is None:
        return evento if not detalhe else None
    if detalhe not in permitidos:
        return None
    return f"{evento}:{detalhe}"


class Estatisticas:
    def __init__(self, arquivo: Optional[str]):
        self.arquivo = arquivo
        self.por_dia: Dict[str, Counter] = {}
        self._alterado = False
        self._ultima_gravacao = 0.0
        self._carregar()

    @staticmethod
    def hoje() -> str:
        return datetime.now(FUSO_SANTAREM).strftime("%Y-%m-%d")

    def _carregar(self) -> None:
        if not self.arquivo or not os.path.exists(self.arquivo):
            return
        try:
            with open(self.arquivo, encoding="utf-8") as f:
                dados = json.load(f)
            self.por_dia = {
                dia: Counter({k: int(v) for k, v in contagens.items()})
                for dia, contagens in dados.get("por_dia", {}).items()
            }
        except Exception as e:  # arquivo corrompido não pode derrubar o servidor
            logger.warning("Não foi possível ler as estatísticas (%s); começando do zero.", e)
            self.por_dia = {}

    def registrar(self, evento: str, detalhe: Optional[str] = None) -> bool:
        chave = chave_valida(evento, detalhe)
        if chave is None:
            return False
        self.por_dia.setdefault(self.hoje(), Counter())[chave] += 1
        self._alterado = True
        self.gravar()
        return True

    def gravar(self, forcar: bool = False) -> None:
        """Grava no máximo a cada 30 s (ou já, se forcar=True)."""
        if not self.arquivo or not self._alterado:
            return
        agora = time.monotonic()
        if not forcar and agora - self._ultima_gravacao < INTERVALO_GRAVACAO_S:
            return
        dias = sorted(self.por_dia)
        for dia in dias[:-DIAS_GUARDADOS]:
            del self.por_dia[dia]
        try:
            pasta = os.path.dirname(os.path.abspath(self.arquivo))
            os.makedirs(pasta, exist_ok=True)
            temp = self.arquivo + ".tmp"
            with open(temp, "w", encoding="utf-8") as f:
                json.dump({"por_dia": self.por_dia}, f, ensure_ascii=False, indent=1, sort_keys=True)
            os.replace(temp, self.arquivo)  # troca de uma vez: nunca fica arquivo pela metade
            self._alterado = False
            self._ultima_gravacao = agora
        except Exception as e:
            logger.warning("Não foi possível gravar as estatísticas: %s", e)

    def resumo(self) -> dict:
        total: Counter = Counter()
        for contagens in self.por_dia.values():
            total.update(contagens)
        dias = sorted(self.por_dia)
        return {
            "desde": dias[0] if dias else None,
            "ate": dias[-1] if dias else None,
            "total": dict(sorted(total.items())),
            "por_dia": {dia: dict(sorted(self.por_dia[dia].items())) for dia in dias},
        }

    def csv(self) -> str:
        """Tabela para planilha: uma linha por dia, uma coluna por contador."""
        dias = sorted(self.por_dia)
        colunas = sorted({k for c in self.por_dia.values() for k in c})
        saida = io.StringIO()
        w = csv.writer(saida, delimiter=";")  # ";" abre certo no Excel em português
        w.writerow(["dia"] + colunas)
        for dia in dias:
            w.writerow([dia] + [self.por_dia[dia].get(c, 0) for c in colunas])
        return saida.getvalue()
