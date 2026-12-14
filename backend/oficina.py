"""Modo Oficina: teste antes/depois da oficina e questionário SUS.

Cada idoso participa com um CÓDIGO DE OFICINA (criado pela equipe) e um
NÚMERO DE PARTICIPANTE (escrito num cartão). Nada de nome, CPF ou telefone:
quem guarda a ligação "número → pessoa", se precisar, é o mediador, no papel.

O que é guardado:
- respostas do teste: oficina, participante, fase (pre/pos), item, resposta
  (golpe / seguro / nao_sei / link) e se acertou. "link" = a pessoa TOCOU no
  link falso da mensagem (mede a "taxa de cliques em elementos fraudulentos");
- SUS: oficina, participante, as 10 notas (1 a 5) e a pontuação (0 a 100).

O conteúdo do teste e as perguntas do SUS ficam em dados/oficina.json.
"""

import csv
import io
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Dict, Iterable, List, Optional

logger = logging.getLogger("escudo.oficina")

CODIGO_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,19}$")
FASES = ("pre", "pos")
RESPOSTAS = ("golpe", "seguro", "nao_sei", "link")
NOTAS_SUS = range(1, 6)
PARTICIPANTE_MAX = 999


def normalizar_codigo(codigo: str) -> str:
    return (codigo or "").strip().upper()


def codigo_valido(codigo: str) -> bool:
    return bool(CODIGO_RE.match(codigo))


# ---------------------------------------------------------------------------
# Material (dados/oficina.json)
# ---------------------------------------------------------------------------
class Material:
    def __init__(self, gabarito: Dict[str, bool], perguntas_sus: List[str], com_link: Optional[set] = None):
        self.gabarito = gabarito          # item -> True se é golpe
        self.ordem = list(gabarito)       # ordem dos itens no arquivo
        self.perguntas_sus = perguntas_sus
        self.com_link = com_link or set()  # itens cuja mensagem tem um link que pode ser tocado

    def resposta_valida(self, item: str, resposta: str) -> bool:
        if item not in self.gabarito or resposta not in RESPOSTAS:
            return False
        return resposta != "link" or item in self.com_link

    @property
    def total_itens(self) -> int:
        return len(self.gabarito)

    def acertou(self, item: str, resposta: str) -> bool:
        if resposta in ("nao_sei", "link"):
            return False
        return (resposta == "golpe") == self.gabarito[item]


def carregar_material(caminho: Optional[str]) -> Optional[Material]:
    if not caminho or not os.path.exists(caminho):
        logger.warning("Material da oficina não encontrado em %s: Modo Oficina desligado.", caminho)
        return None
    with open(caminho, encoding="utf-8") as f:
        dados = json.load(f)
    gabarito = {item["id"]: bool(item["golpe"]) for item in dados["teste"]}
    com_link = {item["id"] for item in dados["teste"] if item.get("link")}
    return Material(gabarito, list(dados["sus"]), com_link)


def pontuacao_sus(notas: List[int]) -> float:
    """Pontuação SUS (0 a 100): ímpares valem nota-1, pares valem 5-nota; soma × 2,5."""
    if len(notas) != 10 or any(n not in NOTAS_SUS for n in notas):
        raise ValueError("O SUS tem 10 respostas de 1 a 5.")
    soma = sum((n - 1) if i % 2 == 0 else (5 - n) for i, n in enumerate(notas))
    return soma * 2.5


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Onde guardar: arquivo local (testes, computador) ou Supabase (produção)
# ---------------------------------------------------------------------------
class OficinaLocal:
    """Guarda num arquivo JSON (ou só na memória, se arquivo=None).

    Os códigos de oficina vêm da variável CODIGOS_OFICINA (separados por vírgula).
    """

    def __init__(self, arquivo: Optional[str], codigos: Iterable[str]):
        self.arquivo = arquivo
        self.codigos = {normalizar_codigo(c) for c in codigos if c.strip()}
        self.respostas: List[dict] = []
        self.sus: List[dict] = []
        if arquivo and os.path.exists(arquivo):
            try:
                with open(arquivo, encoding="utf-8") as f:
                    dados = json.load(f)
                self.respostas = dados.get("respostas", [])
                self.sus = dados.get("sus", [])
            except Exception as e:
                logger.warning("Não foi possível ler %s (%s); começando do zero.", arquivo, e)

    def _gravar(self) -> None:
        if not self.arquivo:
            return
        temp = self.arquivo + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump({"respostas": self.respostas, "sus": self.sus}, f, ensure_ascii=False, indent=1)
        os.replace(temp, self.arquivo)

    async def oficina_existe(self, codigo: str) -> bool:
        return codigo in self.codigos

    async def salvar_resposta(self, linha: dict) -> None:
        chave = (linha["oficina"], linha["participante"], linha["fase"], linha["item"])
        if any((r["oficina"], r["participante"], r["fase"], r["item"]) == chave for r in self.respostas):
            return  # vale a primeira resposta
        self.respostas.append({**linha, "criado_em": _agora()})
        self._gravar()

    async def salvar_sus(self, linha: dict) -> None:
        if any((s["oficina"], s["participante"]) == (linha["oficina"], linha["participante"]) for s in self.sus):
            return
        self.sus.append({**linha, "criado_em": _agora()})
        self._gravar()

    async def listar(self, oficina: Optional[str] = None):
        filtrar = (lambda ls: [x for x in ls if x["oficina"] == oficina]) if oficina else list
        return filtrar(self.respostas), filtrar(self.sus)


class OficinaSupabase:
    """Guarda nas tabelas oficinas, oficina_respostas e oficina_sus do Supabase."""

    CACHE_CODIGOS_S = 60

    def __init__(self, cliente):
        self.cliente = cliente
        self._codigos: set = set()
        self._codigos_em = -1e9

    async def oficina_existe(self, codigo: str) -> bool:
        # Lista de oficinas guardada por 60 s: cadastrar uma nova no Supabase vale em até 1 minuto
        agora = time.monotonic()
        if agora - self._codigos_em > self.CACHE_CODIGOS_S or codigo not in self._codigos:
            linhas = await self.cliente.selecionar("oficinas", {"ativa": "is.true"})
            self._codigos = {normalizar_codigo(l["codigo"]) for l in linhas}
            self._codigos_em = agora
        return codigo in self._codigos

    async def salvar_resposta(self, linha: dict) -> None:
        await self.cliente.inserir("oficina_respostas", [linha], conflito="oficina,participante,fase,item")

    async def salvar_sus(self, linha: dict) -> None:
        await self.cliente.inserir("oficina_sus", [linha], conflito="oficina,participante")

    async def listar(self, oficina: Optional[str] = None):
        filtros = {"oficina": f"eq.{oficina}"} if oficina else None
        respostas = await self.cliente.selecionar("oficina_respostas", filtros, ordem="id")
        sus = await self.cliente.selecionar("oficina_sus", filtros, ordem="id")
        return respostas, sus


# ---------------------------------------------------------------------------
# Relatório para a pesquisa (pré-teste × pós-teste e SUS)
# ---------------------------------------------------------------------------
def _pct(acertos: int, total: int) -> Optional[float]:
    return round(100 * acertos / total, 1) if total else None


def _media(valores: List[float]) -> Optional[float]:
    return round(mean(valores), 1) if valores else None


def montar_relatorio(respostas: List[dict], sus: List[dict], material: Material) -> dict:
    total = material.total_itens
    pessoas: Dict[tuple, dict] = {}

    def pessoa(oficina, participante):
        return pessoas.setdefault(
            (oficina, int(participante)),
            {"oficina": oficina, "participante": int(participante),
             "pre_respondidas": 0, "pre_acertos": 0, "pre_links": 0,
             "pos_respondidas": 0, "pos_acertos": 0, "pos_links": 0, "sus": None},
        )

    por_item = {item: {f: {"n": 0, "acertos": 0, "nao_sei": 0, "links": 0} for f in FASES} for item in material.ordem}
    for r in respostas:
        if r["item"] not in por_item:
            continue  # item que saiu do teste: fica fora do relatório
        p = pessoa(r["oficina"], r["participante"])
        p[f"{r['fase']}_respondidas"] += 1
        p[f"{r['fase']}_acertos"] += int(bool(r["acertou"]))
        p[f"{r['fase']}_links"] += int(r["resposta"] == "link")
        est = por_item[r["item"]][r["fase"]]
        est["n"] += 1
        est["acertos"] += int(bool(r["acertou"]))
        est["nao_sei"] += int(r["resposta"] == "nao_sei")
        est["links"] += int(r["resposta"] == "link")

    for s in sus:
        pessoa(s["oficina"], s["participante"])["sus"] = float(s["pontuacao"])

    lista = sorted(pessoas.values(), key=lambda p: (p["oficina"], p["participante"]))
    for p in lista:
        p["pre_pct"] = _pct(p["pre_acertos"], p["pre_respondidas"])
        p["pos_pct"] = _pct(p["pos_acertos"], p["pos_respondidas"])
        p["ganho_pct"] = (
            round(p["pos_pct"] - p["pre_pct"], 1) if p["pre_pct"] is not None and p["pos_pct"] is not None else None
        )

    # Só conta quem fez o teste COMPLETO em cada fase
    completos_pre = [p for p in lista if p["pre_respondidas"] == total]
    completos_pos = [p for p in lista if p["pos_respondidas"] == total]
    pares = [p for p in completos_pre if p["pos_respondidas"] == total]

    def taxa_cliques(fase):
        # Entre as vezes em que uma mensagem COM link foi respondida, quantas foram um toque no link
        vistas = sum(por_item[i][fase]["n"] for i in material.com_link if i in por_item)
        toques = sum(por_item[i][fase]["links"] for i in material.com_link if i in por_item)
        return _pct(toques, vistas)

    return {
        "itens_no_teste": total,
        "itens_com_link": len(material.com_link),
        "resumo": {
            "participantes": len(lista),
            "pre_completos": len(completos_pre),
            "pos_completos": len(completos_pos),
            "pre_e_pos_completos": len(pares),
            "media_pre_pct": _media([p["pre_pct"] for p in completos_pre]),
            "media_pos_pct": _media([p["pos_pct"] for p in completos_pos]),
            "ganho_medio_pct": _media([p["ganho_pct"] for p in pares]),
            "sus_respondidos": sum(1 for p in lista if p["sus"] is not None),
            "media_sus": _media([p["sus"] for p in lista if p["sus"] is not None]),
            "pre_taxa_cliques_link_pct": taxa_cliques("pre"),
            "pos_taxa_cliques_link_pct": taxa_cliques("pos"),
        },
        "participantes": lista,
        "itens": [
            {
                "item": item,
                "golpe": material.gabarito[item],
                **{f"{f}_respostas": por_item[item][f]["n"] for f in FASES},
                **{f"{f}_acerto_pct": _pct(por_item[item][f]["acertos"], por_item[item][f]["n"]) for f in FASES},
                **{f"{f}_nao_sei": por_item[item][f]["nao_sei"] for f in FASES},
                **({f"{f}_toques_no_link": por_item[item][f]["links"] for f in FASES} if item in material.com_link else {}),
            }
            for item in material.ordem
        ],
    }


def _csv(linhas: List[list]) -> str:
    saida = io.StringIO()
    w = csv.writer(saida, delimiter=";")  # ";" abre certo no Excel em português
    for linha in linhas:
        w.writerow(["" if v is None else (str(v).replace(".", ",") if isinstance(v, float) else v) for v in linha])
    return saida.getvalue()


def csv_participantes(relatorio: dict) -> str:
    cab = ["oficina", "participante", "pre_acertos", "pre_respondidas", "pre_pct", "pre_links",
           "pos_acertos", "pos_respondidas", "pos_pct", "pos_links", "ganho_pct", "sus"]
    return _csv([cab] + [[p[c] for c in cab] for p in relatorio["participantes"]])


def csv_respostas(respostas: List[dict]) -> str:
    cab = ["oficina", "participante", "fase", "item", "resposta", "acertou", "criado_em"]
    return _csv([cab] + [[r.get(c) for c in cab] for r in respostas])


def csv_sus(sus: List[dict]) -> str:
    cab = ["oficina", "participante"] + [f"q{i}" for i in range(1, 11)] + ["pontuacao", "criado_em"]
    return _csv([cab] + [[s["oficina"], s["participante"], *s["respostas"], float(s["pontuacao"]), s.get("criado_em")]
                         for s in sus])


CAMINHO_PADRAO = str(Path(__file__).resolve().parents[1] / "dados" / "oficina.json")
