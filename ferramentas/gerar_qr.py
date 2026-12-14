"""Gera os QR codes do Escudo Digital 60+.

    pip install -r ferramentas/requirements.txt
    python ferramentas/gerar_qr.py                          # QR do app (icons/qr-app.svg)
    python ferramentas/gerar_qr.py --oficina CRAS-NOVA-2027  # QR que já abre o Modo Oficina com o código

O QR do app aparece na tela "Como instalar" e pode ser projetado na oficina.
O QR de oficina é salvo na pasta atual, em SVG (para imprimir em qualquer
tamanho) e PNG (para colar em slides ou mandar no WhatsApp).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import segno

RAIZ = Path(__file__).resolve().parent.parent
ENDERECO_APP = "https://erik-breno.github.io/escudo-digital-60/"
ARQUIVO_QR_APP = RAIZ / "icons" / "qr-app.svg"
CODIGO_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{2,19}$")  # igual ao backend/oficina.py


def qr(endereco: str) -> segno.QRCode:
    # Correção de erro "M": aguenta projetor fraco ou papel amassado
    return segno.make(endereco, error="m", micro=False)


def svg_do_qr(endereco: str) -> str:
    """SVG com fundo branco e margem: o celular lê melhor."""
    import io

    saida = io.BytesIO()
    qr(endereco).save(saida, kind="svg", scale=10, border=4, dark="#000000", light="#ffffff",
                      xmldecl=False, svgns=True, title="QR code do Escudo Digital 60+", nl=True,
                      omitsize=True)  # só viewBox: a imagem cresce até o tamanho da tela
    return saida.getvalue().decode("utf-8")


def endereco_oficina(codigo: str) -> str:
    codigo = codigo.strip().upper()
    if not CODIGO_RE.match(codigo):
        raise ValueError("Código de oficina: letras maiúsculas, números e hífen, de 3 a 20 caracteres.")
    return f"{ENDERECO_APP}?oficina={codigo}"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--oficina", help="código da oficina (ex.: CRAS-NOVA-2027)")
    args = p.parse_args(argv)

    if args.oficina:
        endereco = endereco_oficina(args.oficina)
        nome = f"qr-oficina-{args.oficina.strip().upper()}"
        Path(f"{nome}.svg").write_text(svg_do_qr(endereco), encoding="utf-8")
        qr(endereco).save(f"{nome}.png", scale=12, border=4)
        print(f"Salvos {nome}.svg e {nome}.png ({endereco})")
        return

    ARQUIVO_QR_APP.write_text(svg_do_qr(ENDERECO_APP), encoding="utf-8")
    print(f"Salvo {ARQUIVO_QR_APP} ({ENDERECO_APP})")


if __name__ == "__main__":
    sys.exit(main())
