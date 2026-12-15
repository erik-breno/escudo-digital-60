"""Mantém o servidor do Render acordado (usado pelo GitHub Actions).

No plano gratuito do Render, o servidor "dorme" depois de ~15 minutos sem uso,
e o primeiro acesso depois disso leva até 1 minuto. Numa oficina com 20 pessoas
entrando juntas, isso atrapalha. Este programa:

- com --horas N (botão "Run workflow" no GitHub): toca no servidor a cada
  4 minutos durante N horas, a partir de agora;
- sem --horas: confere a agenda (dados/agenda-oficinas.json). Se há oficina
  começando em até 45 minutos ou acontecendo agora, toca no servidor a cada
  4 minutos até o fim dela. Se não há, toca uma vez só e termina.

Só usa a biblioteca padrão do Python (roda no GitHub sem instalar nada):

    python ferramentas/manter_acordado.py              # agenda
    python ferramentas/manter_acordado.py --horas 3    # 3 horas a partir de agora
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

RAIZ = Path(__file__).resolve().parent.parent
AGENDA = RAIZ / "dados" / "agenda-oficinas.json"
SERVIDOR = "https://escudo-digital-60.onrender.com/"

# Santarém e Belém: UTC-3 o ano todo (sem horário de verão)
FUSO = timezone(timedelta(hours=-3), "Santarém")
ACORDAR_ANTES = timedelta(minutes=45)
INTERVALO = timedelta(minutes=4)
HORAS_MAXIMAS = 6  # limite de uma execução no GitHub Actions
HORA_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class AgendaInvalida(ValueError):
    pass


def ler_agenda(caminho: Path = AGENDA) -> list[tuple[datetime, datetime]]:
    """Devolve as oficinas como (início, fim) no horário de Santarém."""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as erro:
        raise AgendaInvalida(f"{caminho.name} não é um JSON válido: {erro}") from erro

    if not isinstance(dados, dict) or not isinstance(dados.get("oficinas"), list):
        raise AgendaInvalida('o arquivo deve ser { "oficinas": [ ... ] }')

    oficinas = []
    for n, item in enumerate(dados["oficinas"], 1):
        onde = f"oficina {n} da agenda"
        if not isinstance(item, dict) or set(item) != {"data", "inicio", "fim"}:
            raise AgendaInvalida(f'{onde}: use só "data", "inicio" e "fim" (sem local nem nomes)')
        try:
            dia = date.fromisoformat(item["data"])
        except (TypeError, ValueError):
            raise AgendaInvalida(f'{onde}: "data" deve ser ano-mês-dia, ex.: "2027-03-15"') from None
        for campo in ("inicio", "fim"):
            if not isinstance(item[campo], str) or not HORA_RE.match(item[campo]):
                raise AgendaInvalida(f'{onde}: "{campo}" deve ser hora:minuto, ex.: "14:00"')
        inicio = datetime.combine(dia, datetime.strptime(item["inicio"], "%H:%M").time(), FUSO)
        fim = datetime.combine(dia, datetime.strptime(item["fim"], "%H:%M").time(), FUSO)
        if fim <= inicio:
            raise AgendaInvalida(f'{onde}: "fim" deve ser depois do "inicio"')
        if fim - inicio > timedelta(hours=HORAS_MAXIMAS) - ACORDAR_ANTES:
            raise AgendaInvalida(f"{onde}: oficina muito longa (até {HORAS_MAXIMAS} horas contando a preparação)")
        oficinas.append((inicio, fim))
    return oficinas


def acordado_ate(agora: datetime, horas: Optional[float], oficinas: list[tuple[datetime, datetime]]) -> Optional[datetime]:
    """Até quando manter o servidor acordado (None: só um toque)."""
    if horas is not None:
        return agora + timedelta(hours=horas)
    fins = [fim for inicio, fim in oficinas if inicio - ACORDAR_ANTES <= agora < fim]
    return max(fins) if fins else None


def tocar(url: str = SERVIDOR, tentativas: int = 3) -> str:
    """Acessa o servidor e devolve uma linha para o registro (log)."""
    for tentativa in range(1, tentativas + 1):
        comeco = time.monotonic()
        try:
            with urllib.request.urlopen(url, timeout=90) as resposta:
                segundos = time.monotonic() - comeco
                return f"servidor respondeu ({resposta.status}) em {segundos:.1f} s"
        except (urllib.error.URLError, TimeoutError, OSError) as erro:
            if tentativa == tentativas:
                return f"servidor não respondeu: {erro}"
            time.sleep(10)
    return "servidor não respondeu"


def main(argv: Optional[list[str]] = None, *, agora: Optional[datetime] = None,
         tocar_fn: Callable[[], str] = tocar, dormir: Callable[[float], None] = time.sleep,
         relogio: Callable[[], datetime] = lambda: datetime.now(FUSO)) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--horas", type=float, help=f"manter acordado por N horas (1 a {HORAS_MAXIMAS})")
    parser.add_argument("--agenda", type=Path, default=AGENDA)
    args = parser.parse_args(argv)

    if args.horas is not None and not 0 < args.horas <= HORAS_MAXIMAS:
        print(f"--horas deve ser de 1 a {HORAS_MAXIMAS}", file=sys.stderr)
        return 2
    try:
        oficinas = ler_agenda(args.agenda)
    except AgendaInvalida as erro:
        print(f"Agenda com problema: {erro}", file=sys.stderr)
        oficinas = []  # mesmo assim, toca no servidor

    agora = agora or relogio()
    fim = acordado_ate(agora, args.horas, oficinas)
    if fim is None:
        print(f"{agora:%d/%m %H:%M} sem oficina agora: um toque só. {tocar_fn()}")
        return 0

    motivo = f"por {args.horas:g} hora(s)" if args.horas is not None else "oficina na agenda"
    print(f"{agora:%d/%m %H:%M} mantendo acordado até {fim:%H:%M} ({motivo})")
    while True:
        print(f"{relogio():%H:%M} {tocar_fn()}", flush=True)
        restante = (fim - relogio()).total_seconds()
        if restante <= 0:
            break
        dormir(min(INTERVALO.total_seconds(), restante))
    print("Fim.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
