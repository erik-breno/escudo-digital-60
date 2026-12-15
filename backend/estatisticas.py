"""Contagem anônima de uso, para o relatório do PET.

O que é guardado: só contadores por dia, por exemplo
    {"2026-12-14": {"analise:alto": 3, "ligacao:190": 1}}

O que NÃO é guardado: IP, mensagens, prints, horário exato, identificador do
aparelho ou qualquer coisa que permita saber QUEM usou o app.

Onde ficam os contadores:
- com o Supabase configurado (SUPABASE_URL e SUPABASE_SERVICE_KEY): na tabela
  uso_diario do banco, de forma permanente. O servidor junta as contagens e
  envia a cada 30 segundos;
- sem o Supabase: num arquivo JSON (variável STATS_FILE). No plano gratuito do
  Render esse arquivo é apagado a cada nova publicação (deploy).
"""

import csv
import io
import json
import logging
import math
import os
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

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
    "simulador_link": frozenset({"tocou", "nao_tocou"}),  # tocou no link falso do cenário?
    "simulador_revisao": frozenset({"iniciada", "concluida"}),  # "treinar só os que errei"
    "certificado": None,
    "golpe_semana": frozenset({"aberto", "treino", "entendido"}),  # aviso "Golpe da semana" do início
    "instalacao": frozenset({"tela", "instalado"}),  # abriu "Como instalar" / instalou o app
    "print_tarja": frozenset({"com", "sem"}),  # print enviado com ou sem tarja nos dados
    "emergencia_aberta": None,
    "ligacao": frozenset({"190", "135", "145", "procon", "contato"}),
    # familiar/contato: mandou o resultado; print: mandou o print com tarja;
    # cadastrar_contato: foi cadastrar alguém de confiança a partir do resultado
    "resultado_compartilhado": frozenset({"familiar", "contato", "print", "cadastrar_contato"}),
    "avaliacao": frozenset(f"{r}_{n}" for r in ("certa", "errada") for n in NIVEIS),
    # Detetive sem internet: conferência básica no celular (contada quando a
    # internet volta) e análise completa feita sozinha depois ("retomada")
    "analise_offline": frozenset({"com_sinais", "sem_sinais", "so_print", "retomada"}),
    "versao_nova": frozenset({"aviso", "atualizou"}),  # aviso de "Há uma versão nova do app"
    # contados pelo próprio servidor
    "analise": frozenset(NIVEIS),
    "analise_tipo": frozenset({"texto", "print", "texto_e_print"}),
    "analise_elevada": None,
    "analise_falhou": None,
}

# Eventos que o navegador pode enviar (os de análise só o servidor conta)
EVENTOS_DO_APP = frozenset(
    {"app_aberto", "simulador_resposta", "simulador_concluido", "simulador_link", "simulador_revisao", "certificado", "golpe_semana", "instalacao", "print_tarja",
     "emergencia_aberta",
     "ligacao", "resultado_compartilhado", "avaliacao", "analise_offline", "versao_nova"}
)

DIAS_GUARDADOS = 400
INTERVALO_GRAVACAO_S = 30


# ---------------------------------------------------------------------------
# Precisão do Detetive no uso real: respostas de "A análise estava certa?"
# ---------------------------------------------------------------------------
def wilson(acertos: int, n: int, z: float = 1.96) -> Optional[List[float]]:
    """Intervalo de confiança de 95% de uma proporção (método de Wilson), em %."""
    if n == 0:
        return None
    p = acertos / n
    base = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / base
    margem = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / base
    return [round(100 * max(0.0, centro - margem), 1), round(100 * min(1.0, centro + margem), 1)]


def _linha_de_concordancia(contagem: Counter, niveis) -> dict:
    certa = sum(contagem.get(f"avaliacao:certa_{n}", 0) for n in niveis)
    errada = sum(contagem.get(f"avaliacao:errada_{n}", 0) for n in niveis)
    analises = sum(contagem.get(f"analise:{n}", 0) for n in niveis)
    avaliacoes = certa + errada
    return {
        "analises": analises,
        "avaliacoes": avaliacoes,
        "certa": certa,
        "errada": errada,
        # das pessoas que responderam, quantas disseram que a análise estava certa
        "concordancia_pct": round(100 * certa / avaliacoes, 1) if avaliacoes else None,
        "ic95_pct": wilson(certa, avaliacoes),
        # quantas análises receberam resposta (quem responde pode não representar todos)
        "taxa_resposta_pct": round(100 * avaliacoes / analises, 1) if analises else None,
    }


def _bloco_de_concordancia(contagem: Counter) -> dict:
    return {
        **_linha_de_concordancia(contagem, NIVEIS),
        "por_nivel": {n: _linha_de_concordancia(contagem, (n,)) for n in NIVEIS},
    }


def concordancia(por_dia: Dict[str, Counter]) -> dict:
    """Concordância geral, por nível de risco e por mês (o mês é o do horário de Santarém)."""
    total: Counter = Counter()
    por_mes: Dict[str, Counter] = {}
    for dia, contagens in por_dia.items():
        total.update(contagens)
        por_mes.setdefault(dia[:7], Counter()).update(contagens)
    return {
        **_bloco_de_concordancia(total),
        "por_mes": [{"mes": mes, **_bloco_de_concordancia(por_mes[mes])} for mes in sorted(por_mes)],
    }


def csv_concordancia(dados: dict) -> str:
    """Planilha: uma linha por mês e nível (mais o total), com o intervalo de confiança."""
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";")
    w.writerow(["mes", "nivel", "analises", "avaliacoes", "certa", "errada",
                "concordancia_pct", "ic95_inf_pct", "ic95_sup_pct", "taxa_resposta_pct"])

    def numero(v):
        return "" if v is None else str(v).replace(".", ",")  # vírgula: Excel em português

    def linha(mes, nivel, d):
        ic = d["ic95_pct"] or [None, None]
        w.writerow([mes, nivel, d["analises"], d["avaliacoes"], d["certa"], d["errada"],
                    numero(d["concordancia_pct"]), numero(ic[0]), numero(ic[1]), numero(d["taxa_resposta_pct"])])

    for bloco, mes in [(dados, "total")] + [(m, m["mes"]) for m in dados["por_mes"]]:
        linha(mes, "todos", bloco)
        for nivel in NIVEIS:
            linha(mes, nivel, bloco["por_nivel"][nivel])
    return saida.getvalue()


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
    def __init__(self, arquivo: Optional[str], remoto=None):
        """remoto: ClienteSupabase (ou None para usar só o arquivo/memória)."""
        self.remoto = remoto
        self.ultimo_erro: Optional[str] = None  # último envio ao Supabase que falhou (para o diagnóstico)
        self.arquivo = None if remoto else arquivo
        self.por_dia: Dict[str, Counter] = {}
        self.pendentes: Counter = Counter()  # (dia, chave) ainda não enviados ao Supabase
        self._alterado = False
        # None = ainda não gravou. (Não usar 0: o relógio monotonic do Linux conta
        # desde que a máquina ligou; numa máquina recém-ligada, 0 parece "agora há pouco".)
        self._ultima_gravacao: Optional[float] = None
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
        if self.remoto:
            self.pendentes[(self.hoje(), chave)] += 1
            return True
        self.por_dia.setdefault(self.hoje(), Counter())[chave] += 1
        self._alterado = True
        self.gravar()
        return True

    async def enviar(self) -> None:
        """Manda ao Supabase as contagens acumuladas (uma chamada para todas)."""
        if not self.remoto or not self.pendentes:
            return
        lote, self.pendentes = self.pendentes, Counter()
        itens = [{"dia": dia, "chave": chave, "qtd": qtd} for (dia, chave), qtd in sorted(lote.items())]
        try:
            await self.remoto.rpc("registrar_uso", {"itens": itens})
            self.ultimo_erro = None
        except Exception as e:
            # Sem conexão com o banco: guarda de volta e tenta na próxima vez
            self.pendentes.update(lote)
            self.ultimo_erro = type(e).__name__
            logger.warning("Não foi possível enviar a contagem de uso ao Supabase: %s", e)

    async def salvar(self) -> None:
        """Chamado a cada 30 s e ao desligar o servidor."""
        if self.remoto:
            await self.enviar()
        else:
            self.gravar(forcar=True)

    async def dados_por_dia(self) -> Dict[str, Counter]:
        """Contagens de todos os dias (do banco, se houver, mais o que ainda não foi enviado)."""
        if not self.remoto:
            return self.por_dia
        por_dia: Dict[str, Counter] = {}
        for linha in await self.remoto.selecionar("uso_diario", ordem="dia"):
            por_dia.setdefault(str(linha["dia"]), Counter())[linha["chave"]] += int(linha["total"])
        for (dia, chave), qtd in self.pendentes.items():
            por_dia.setdefault(dia, Counter())[chave] += qtd
        return por_dia

    def gravar(self, forcar: bool = False) -> None:
        """Grava no máximo a cada 30 s (ou já, se forcar=True)."""
        if not self.arquivo or not self._alterado:
            return
        agora = time.monotonic()
        recente = self._ultima_gravacao is not None and agora - self._ultima_gravacao < INTERVALO_GRAVACAO_S
        if not forcar and recente:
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

    def resumo(self, por_dia: Optional[Dict[str, Counter]] = None) -> dict:
        por_dia = self.por_dia if por_dia is None else por_dia
        total: Counter = Counter()
        for contagens in por_dia.values():
            total.update(contagens)
        dias = sorted(por_dia)
        return {
            "desde": dias[0] if dias else None,
            "ate": dias[-1] if dias else None,
            "total": dict(sorted(total.items())),
            "por_dia": {dia: dict(sorted(por_dia[dia].items())) for dia in dias},
            "concordancia": concordancia(por_dia),
        }

    def csv(self, por_dia: Optional[Dict[str, Counter]] = None) -> str:
        """Tabela para planilha: uma linha por dia, uma coluna por contador."""
        por_dia = self.por_dia if por_dia is None else por_dia
        dias = sorted(por_dia)
        colunas = sorted({k for c in por_dia.values() for k in c})
        saida = io.StringIO()
        w = csv.writer(saida, delimiter=";")  # ";" abre certo no Excel em português
        w.writerow(["dia"] + colunas)
        for dia in dias:
            w.writerow([dia] + [por_dia[dia].get(c, 0) for c in colunas])
        return saida.getvalue()
