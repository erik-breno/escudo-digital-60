"""Gera os cartões dos participantes de uma oficina, prontos para imprimir.

    pip install -r ferramentas/requirements.txt
    python ferramentas/gerar_cartoes.py --oficina CRAS-NOVA-2027 --quantidade 25
    python ferramentas/gerar_cartoes.py --oficina CRAS-NOVA-2027 --quantidade 10 --inicio 26

Sai o arquivo cartoes-CRAS-NOVA-2027.html. Abra no navegador e imprima
(Ctrl+P, papel A4): são 8 cartões por folha, com linhas para recortar.

Cada cartão tem o código da oficina, o número do participante e um QR code
que abre o Modo Oficina com o código e o número já preenchidos. O cartão NÃO
tem nome: o número é a única ligação entre o teste antes e o teste depois.
"""

from __future__ import annotations

import argparse
import html
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gerar_qr import endereco_oficina, qr  # noqa: E402

POR_FOLHA = 8
MAXIMO = 200
NUMERO_MAXIMO = 999  # igual ao app (o número tem de 1 a 3 algarismos)


def endereco_do_cartao(codigo: str, numero: int) -> str:
    return f"{endereco_oficina(codigo)}&participante={numero}"


def svg_inline(endereco: str) -> str:
    saida = io.BytesIO()
    qr(endereco).save(saida, kind="svg", scale=4, border=2, dark="#000000", light="#ffffff",
                      xmldecl=False, svgns=True, omitsize=True, svgclass="qr", lineclass=None,
                      title=None)
    return saida.getvalue().decode("utf-8")


def cartao(codigo: str, numero: int) -> str:
    return f"""
      <div class="cartao">
        <div class="qr-caixa" aria-hidden="true">{svg_inline(endereco_do_cartao(codigo, numero))}</div>
        <div class="texto">
          <p class="app">🛡️ Escudo Digital 60+</p>
          <p class="rotulo">Oficina do PET · código</p>
          <p class="codigo">{html.escape(codigo)}</p>
          <p class="rotulo">Seu número</p>
          <p class="numero">{numero}</p>
        </div>
        <p class="dica">Aponte a câmera do celular para o quadrado. <strong>Guarde este cartão até o fim da oficina.</strong></p>
      </div>"""


def pagina(codigo: str, inicio: int, quantidade: int) -> str:
    numeros = list(range(inicio, inicio + quantidade))
    folhas = [numeros[i:i + POR_FOLHA] for i in range(0, len(numeros), POR_FOLHA)]
    corpo = "\n".join(
        f'    <section class="folha">{"".join(cartao(codigo, n) for n in folha)}\n    </section>'
        for folha in folhas
    )
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>Cartões da oficina {html.escape(codigo)} ({numeros[0]} a {numeros[-1]})</title>
  <style>
    @page {{ size: A4; margin: 8mm; }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: Arial, Helvetica, sans-serif; color: #000; margin: 0; }}
    .instrucoes {{ max-width: 194mm; margin: 12px auto; padding: 12px 16px; background: #fef3c7;
                   border: 2px solid #b45309; border-radius: 8px; font-size: 16px; }}
    .folha {{ width: 194mm; height: 280mm; margin: 0 auto; display: grid;
              grid-template-columns: 1fr 1fr; grid-template-rows: repeat(4, 1fr);
              page-break-after: always; break-after: page; }}
    .folha:last-child {{ page-break-after: auto; break-after: auto; }}
    .cartao {{ border: 1px dashed #666; padding: 4mm; display: grid;
               grid-template-columns: 34mm 1fr; grid-template-rows: 1fr auto; gap: 2mm 4mm; }}
    .qr-caixa {{ align-self: center; }}
    .qr {{ width: 34mm; height: 34mm; display: block; }}
    .texto p {{ margin: 0; }}
    .app {{ font-weight: bold; font-size: 11pt; margin-bottom: 1.5mm !important; }}
    .rotulo {{ font-size: 9pt; color: #333; }}
    .codigo {{ font-size: 13pt; font-weight: bold; letter-spacing: 0.5px; margin-bottom: 1.5mm !important;
               word-break: break-all; }}
    .numero {{ font-size: 36pt; font-weight: bold; line-height: 1; }}
    .dica {{ grid-column: 1 / -1; margin: 0; font-size: 9pt; }}
    @media print {{ .instrucoes {{ display: none; }} }}
  </style>
</head>
<body>
  <div class="instrucoes">
    <strong>Para imprimir:</strong> Ctrl+P (ou Imprimir no menu) → papel <strong>A4</strong> →
    margens <strong>padrão</strong> → desligue "cabeçalhos e rodapés". São {quantidade} cartões
    ({numeros[0]} a {numeros[-1]}) em {len(folhas)} folha(s). Recorte nas linhas tracejadas.
    Este aviso não sai na impressão.
  </div>
{corpo}
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--oficina", required=True, help="código da oficina (ex.: CRAS-NOVA-2027)")
    p.add_argument("--quantidade", type=int, default=25, help=f"quantos cartões (1 a {MAXIMO}; padrão 25)")
    p.add_argument("--inicio", type=int, default=1, help="primeiro número (padrão 1)")
    p.add_argument("--saida", type=Path, help="arquivo de saída (padrão: cartoes-CODIGO.html)")
    args = p.parse_args(argv)

    codigo = args.oficina.strip().upper()
    try:
        endereco_oficina(codigo)
    except ValueError as erro:
        print(erro, file=sys.stderr)
        return 2
    if not 1 <= args.quantidade <= MAXIMO:
        print(f"--quantidade deve ser de 1 a {MAXIMO}.", file=sys.stderr)
        return 2
    if args.inicio < 1 or args.inicio + args.quantidade - 1 > NUMERO_MAXIMO:
        print(f"Os números vão de 1 a {NUMERO_MAXIMO} (o app não aceita mais que isso).", file=sys.stderr)
        return 2

    saida = args.saida or Path(f"cartoes-{codigo}.html")
    saida.write_text(pagina(codigo, args.inicio, args.quantidade), encoding="utf-8")
    fim = args.inicio + args.quantidade - 1
    print(f"Salvo {saida}: {args.quantidade} cartões ({args.inicio} a {fim}). Abra no navegador e imprima em A4.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
