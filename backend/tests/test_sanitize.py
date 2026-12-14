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


# ---------------------------------------------------------------------------
# Chaves Pix, CNPJ e "Pix copia e cola"
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "texto, marcador, original",
    [
        ("Faz o Pix na chave 123e4567-e89b-12d3-a456-426614174000 agora",
         "[CHAVE_PIX_OCULTA]", "123e4567-e89b-12d3-a456-426614174000"),
        ("Chave Pix: 12.345.678/0001-90 (empresa)", "[CNPJ_OCULTO]", "12.345.678/0001-90"),
        ("Chave pix maria.golpe@gmail.com", "[EMAIL_OCULTO]", "maria.golpe@gmail.com"),
        ("Pix pra chave (93) 99123-4567", "[TELEFONE_OCULTO]", "99123-4567"),
    ],
)
def test_esconde_chaves_pix(texto, marcador, original):
    resultado = sanitize_pii(texto)
    assert marcador in resultado
    assert original not in resultado


def test_esconde_pix_copia_e_cola_com_nome_de_quem_recebe():
    codigo = ("00020126580014BR.GOV.BCB.PIX0136123e4567-e89b-12d3-a456-426614174000"
              "5204000053039865406850.005802BR5913JOAO DA SILVA6008SANTAREM62070503***6304A1B2")
    resultado = sanitize_pii(f"Pague com este código: {codigo} até hoje")
    assert resultado == "Pague com este código: [PIX_COPIA_E_COLA_OCULTO] até hoje"


# ---------------------------------------------------------------------------
# Nomes de pessoas
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("Olá, meu nome é Carlos Eduardo Souza e sou do banco",
         "Olá, meu nome é [NOME_OCULTO] e sou do banco"),
        ("Aqui é o Roberto, gerente da sua conta", "Aqui é o [NOME_OCULTO], gerente da sua conta"),
        ("Me chamo Ana Paula", "Me chamo [NOME_OCULTO]"),
        ("Prezada Sra. Maria das Graças, seu benefício", "Prezada Sra. [NOME_OCULTO], seu benefício"),
        ("Dona Raimunda, a senhora ganhou", "Dona [NOME_OCULTO], a senhora ganhou"),
        ("Oi Francisca, tudo bem?", "Oi [NOME_OCULTO], tudo bem?"),
        ("Bom dia Antônio, aqui é da loja", "Bom dia [NOME_OCULTO], aqui é da loja"),
        ("Favorecido: JOAO DA SILVA\nValor: R$ 850,00", "Favorecido: [NOME_OCULTO]\nValor: R$ 850,00"),
        ("Titular: Maria Oliveira CPF 123.456.789-09", "Titular: [NOME_OCULTO] CPF [CPF_OCULTO]"),
    ],
)
def test_esconde_nomes_de_pessoas(texto, esperado):
    assert sanitize_pii(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    [
        # O golpista imita instituições: a IA precisa ver esses nomes
        "Aqui é o Banco do Brasil, sua conta foi bloqueada",
        "Sou a Central de Segurança do Itaú",
        "Olá Cliente, seu cartão Nubank foi bloqueado",
        "Favorecido: Caixa Econômica Federal",
        "Prezado Senhor, o INSS informa",
        # Palavras comuns com maiúscula não são nomes
        "Seu Benefício foi liberado. Clique agora",
        "Oi mãe, troquei de número",
        "Bom dia! Promoção imperdível",
        "Faça um Pix de R$ 850,00 hoje",
    ],
)
def test_nao_esconde_o_que_a_ia_precisa(texto):
    assert sanitize_pii(texto) == texto


def test_regras_do_servidor_ainda_veem_o_pedido_de_pix():
    # Mesmo com a chave escondida, a verificação do servidor reconhece o golpe
    import asyncio
    import verificacao

    texto = sanitize_pii("Vovó, faz um Pix pra mim na chave pix 123e4567-e89b-12d3-a456-426614174000, é urgente")
    assert "123e4567" not in texto
    sinais = asyncio.run(verificacao.coletar_sinais(texto, []))
    assert sinais.pede_pix
