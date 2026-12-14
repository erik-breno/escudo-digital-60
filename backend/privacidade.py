"""Esconde dados pessoais do TEXTO antes de enviá-lo à IA (LGPD).

O que é escondido:
- CPF, CNPJ, telefone, e-mail, números de conta/cartão;
- chaves Pix: aleatórias (formato 123e4567-e89b-...), e as de CPF, CNPJ,
  telefone e e-mail (pelas regras acima);
- código "Pix copia e cola" (traz nome e cidade de quem recebe);
- nomes de pessoas em situações comuns: "meu nome é Ana", "Sr. João",
  "Dona Maria", "Oi Maria,", "Favorecido: JOÃO DA SILVA".

Limite (importante dizer no relatório): nomes soltos no meio do texto, sem
nenhuma dessas pistas, não são reconhecidos. Detectar todo nome exigiria um
modelo de linguagem, e mandar o texto para ele já seria o problema.

Nomes de bancos, órgãos e empresas NÃO são escondidos: são justamente o que
o golpista imita, e a IA precisa deles para a análise.
"""

import re

# Primeiras palavras que indicam instituição/empresa ou tratamento (não são nomes)
INSTITUICOES = {
    "sr", "sra", "srta", "dr", "dra", "dona", "seu",
    "banco", "caixa", "central", "itaú", "itau", "bradesco", "nubank", "santander", "inter", "sicredi",
    "sicoob", "banpará", "banpara", "basa", "c6", "picpay", "mercado", "pagbank", "pagseguro",
    "correios", "governo", "gov", "receita", "polícia", "policia", "inss", "detran", "serasa", "procon",
    "prefeitura", "ministério", "ministerio", "tribunal", "justiça", "justica", "cartório", "cartorio",
    "equatorial", "cosanpa", "claro", "vivo", "tim", "oi", "magazine", "shopee", "amazon", "netflix",
    "atendimento", "suporte", "equipe", "setor", "serviço", "servico", "sistema", "departamento",
    "segurança", "seguranca", "central", "cliente", "senhor", "senhora", "família", "familia",
    "whatsapp", "facebook", "instagram", "google", "apple", "microsoft",
}

# Nome próprio: palavras com inicial maiúscula, podendo ter "da/de/do/dos/das/e" no meio
_NOME = r"[A-ZÀ-Ý][a-zà-ÿ]+(?:\s+(?:(?:d[aeo]s?|e)\s+)?[A-ZÀ-Ý][a-zà-ÿ]+){0,4}"

_APRESENTACAO_RE = re.compile(
    r"\b((?i:meu\s+nome\s+[ée]|me\s+chamo|aqui\s+(?:quem\s+fala\s+)?[ée]\s+[oa]|"
    r"quem\s+fala\s+[ée]\s+[oa]|eu\s+sou\s+[oa]|sou\s+[oa]|falo\s+com\s+[oa]))\s+(" + _NOME + ")"
)
_TRATAMENTO_RE = re.compile(
    r"\b((?i:sr|sra|srta|dr|dra)\.?|(?i:senhor|senhora|dona))\s+(" + _NOME + ")"
)
_SAUDACAO_RE = re.compile(
    r"\b((?i:ol[aá]|oi|prezad[oa]s?|car[oa]|bom\s+dia|boa\s+tarde|boa\s+noite)\s*,?)\s+(" + _NOME + ")"
)
_CAMPO_RE = re.compile(
    r"\b((?i:nome(?:\s+completo)?|titular|favorecido|benefici[aá]rio|destinat[aá]rio|pagador|recebedor)\s*:)"
    r"[ \t]*([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' ]{1,59}?)(?=\s*(?:$|[\n,;|.]|\s{2}|\s+(?i:cpf|cnpj|chave|banco|ag[eê]ncia|conta)\b))",
    re.MULTILINE,
)

# Pix copia e cola (BR Code): começa com 000201 e termina no CRC "6304XXXX"
_PIX_COPIA_E_COLA_RE = re.compile(r"000201[\s\S]{20,}?6304[0-9A-Fa-f]{4}")
_CHAVE_ALEATORIA_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
_CNPJ_RE = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
_CPF_RE = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_TELEFONE_RE = re.compile(r"\b(?:\+?55\s?)?(?:\(?\d{2}\)?\s?)?(?:9\d{4}|\d{4})-?\d{4}\b")
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_CONTA_RE = re.compile(r"\b\d{13,19}\b")


def _e_instituicao(nome: str) -> bool:
    return nome.split()[0].lower() in INSTITUICOES


def _esconder_nome(m: "re.Match") -> str:
    gatilho, nome = m.group(1), m.group(2)
    if _e_instituicao(nome):
        return m.group(0)
    # Mantém o espaço/pontuação entre o gatilho e o nome
    meio = m.group(0)[len(gatilho):m.start(2) - m.start(0)]
    return f"{gatilho}{meio}[NOME_OCULTO]"


def _esconder_campo(m: "re.Match") -> str:
    rotulo, valor = m.group(1), m.group(2)
    if not valor.strip() or _e_instituicao(valor.strip()):
        return m.group(0)
    meio = m.group(0)[len(rotulo):m.start(2) - m.start(0)]
    return f"{rotulo}{meio}[NOME_OCULTO]"


def esconder_dados_pessoais(texto: str) -> str:
    if not texto:
        return ""
    # A ordem importa: primeiro os blocos maiores, depois os números soltos
    texto = _PIX_COPIA_E_COLA_RE.sub("[PIX_COPIA_E_COLA_OCULTO]", texto)
    texto = _CHAVE_ALEATORIA_RE.sub("[CHAVE_PIX_OCULTA]", texto)
    texto = _CNPJ_RE.sub("[CNPJ_OCULTO]", texto)
    texto = _CPF_RE.sub("[CPF_OCULTO]", texto)
    texto = _TELEFONE_RE.sub("[TELEFONE_OCULTO]", texto)
    texto = _EMAIL_RE.sub("[EMAIL_OCULTO]", texto)
    texto = _CONTA_RE.sub("[NUMERO_CONTA_OCULTO]", texto)
    texto = _CAMPO_RE.sub(_esconder_campo, texto)
    texto = _APRESENTACAO_RE.sub(_esconder_nome, texto)
    texto = _TRATAMENTO_RE.sub(_esconder_nome, texto)
    texto = _SAUDACAO_RE.sub(_esconder_nome, texto)
    return texto
