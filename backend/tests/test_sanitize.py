import pytest

from main import sanitize_pii


@pytest.mark.parametrize(
    "texto, marcador",
    [
        ("Meu CPF é 123.456.789-09", "[CPF_OCULTO]"),
        ("CPF 12345678909 para cadastro", "[CPF_OCULTO]"),
        ("Liga no (93) 99123-4567 agora", "[TELEFONE_OCULTO]"),
        ("Meu número: +55 93 99123-4567", "[TELEFONE_OCULTO]"),
        ("Fixo 3522-1234", "[TELEFONE_OCULTO]"),
        ("Escreva para maria.silva@email.com.br", "[EMAIL_OCULTO]"),
        ("Cartão 4111111111111111 bloqueado", "[NUMERO_CONTA_OCULTO]"),
    ],
)
def test_esconde_dados_pessoais(texto, marcador):
    resultado = sanitize_pii(texto)
    assert marcador in resultado


def test_dado_original_nao_sobra_no_texto():
    texto = "CPF 123.456.789-09, tel (93) 99123-4567, email joao@teste.com"
    resultado = sanitize_pii(texto)
    for original in ("123.456.789-09", "99123-4567", "joao@teste.com"):
        assert original not in resultado


def test_mantem_o_resto_da_mensagem():
    texto = "Clique no link http://golpe.com e confirme sua senha"
    assert sanitize_pii(texto) == texto


def test_mantem_valores_em_reais():
    # Valores em dinheiro são importantes para a análise e não são dados pessoais
    texto = "Faça um Pix de R$ 850,00 hoje"
    assert sanitize_pii(texto) == texto


@pytest.mark.parametrize("vazio", ["", None])
def test_texto_vazio(vazio):
    assert sanitize_pii(vazio) == ""
