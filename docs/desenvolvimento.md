# Guia de desenvolvimento

[← Voltar ao README](../README.md)

## Arquivos do app

```
index.html            telas do app (só HTML)
css/estilo.css        aparência (cores, letras, modo escuro, alto contraste)
js/versao.js          número da versão do app (troque a cada publicação)
js/base.js            configuração, dados salvos no celular, cenários, contagem de uso
js/voz.js             letra, contraste e leitura em voz alta
js/navegacao.js       troca de telas e início do app
js/simulador.js       simulador de golpes
js/golpe-semana.js    aviso "Golpe da semana" da tela inicial
js/conquistas.js      selos, níveis e certificado do simulador
js/contato.js         contato de confiança
js/alerta-local.js    conferência básica do Detetive sem internet
js/detetive.js        Detetive de Golpes (texto, print, colar, ditar, resultado)
js/tarja.js           tarja preta para cobrir dados pessoais no print
js/oficina.js         Modo Oficina (teste antes/depois e questionário SUS)
js/instalar.js        tela "Como instalar" e QR code em tela cheia
icons/qr-app.svg      QR code do app (gerado por ferramentas/gerar_qr.py)
dados/cenarios.json   cenários do simulador: veja dados/LEIA-ME.md para editar
dados/golpe-da-semana.json  golpe da semana (a equipe atualiza: veja dados/LEIA-ME.md)
dados/oficina.json    perguntas do teste da oficina e do questionário SUS
sw.js                 funcionamento sem internet (PWA)
```

Ao criar um arquivo novo de CSS, JS ou dados, inclua-o também na lista `ASSETS_TO_CACHE` do `sw.js`. Assim ele continua funcionando sem internet.

A cada publicação que muda o app, troque o número em `js/versao.js` (ex.: `'v27'` → `'v28'`). Ele é usado pela página e pelo `sw.js`: o celular guarda a versão nova e, se o app estiver aberto na versão antiga, aparece o aviso "🆕 Há uma versão nova do app" com o botão "Atualizar agora".

## Testes automáticos

A cada envio ao GitHub, o **GitHub Actions** roda dois conjuntos de testes (aba *Actions* do repositório):

- **Testes do backend** (`backend/tests`): API, proteção de dados, verificação de links, voz, contagem de uso, Modo Oficina, o arquivo de cenários e as contas da medição de precisão do Detetive.
- **Testes da página** (`tests-frontend`): abrem o app num navegador de verdade (Playwright + Chromium), com o backend simulado. Cobrem as três telas, o contato de confiança, o Modo Oficina, as conquistas e o funcionamento sem internet.
- **Acessibilidade automática** (`tests-frontend/test_acessibilidade.py`): roda o [axe-core](https://github.com/dequelabs/axe-core) em todas as telas, nos temas claro, escuro e alto contraste, conferindo as regras da WCAG 2.2 (níveis A e AA): contraste, nomes de botões e links, rótulos, estrutura. Qualquer problema faz o teste falhar no GitHub. O axe acha cerca de metade dos problemas de acessibilidade; o teste com pessoas idosas continua necessário.

Se um teste da página falhar, o GitHub guarda uma gravação passo a passo (*gravacoes-dos-testes*, na página da execução). Ela abre em [trace.playwright.dev](https://trace.playwright.dev).

Para rodar no computador:

```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest
cd tests-frontend && pip install -r requirements.txt && python -m playwright install chromium && python -m pytest
```

## Atualizações automáticas (Dependabot)

O [Dependabot](https://docs.github.com/pt/code-security/dependabot) do GitHub confere se as bibliotecas usadas pelo projeto têm versões novas e abre **pedidos de atualização** (aba *Pull requests*), configurados em `.github/dependabot.yml`:

| O quê | Quando |
|---|---|
| Servidor (`backend/requirements.txt`) | toda segunda-feira |
| Testes da página (`tests-frontend/requirements.txt`) e ferramentas (`ferramentas/requirements.txt`) | uma vez por mês |
| Ações do GitHub usadas nos testes (`.github/workflows`) | uma vez por mês |

As atualizações pequenas vêm juntas num pedido só; as grandes, que podem mudar o funcionamento, vêm uma por pedido. **Correções de segurança chegam na hora**, fora desse calendário.

**O que fazer com um pedido do Dependabot:**

1. Espere os testes automáticos terminarem (aparecem no próprio pedido).
2. **Tudo verde ✅:** toque em *Merge pull request*. Se for do servidor, o Render publica a versão nova (sozinho, se o *Auto-Deploy* estiver ligado; senão, em *Manual Deploy*). Depois, abra o app e faça uma análise no Detetive para conferir.
3. **Algo vermelho ❌:** não junte. A atualização quebrou alguma coisa; peça ajuda a quem cuida do código ou feche o pedido (o Dependabot oferece de novo na próxima versão).

Os testes do servidor também rodam o `pip-audit`, que falha se alguma biblioteca tiver uma falha de segurança conhecida.

> Para receber as correções de segurança, quem administra o repositório precisa ligar uma vez, em *Settings → Code security*: **Dependabot alerts** e **Dependabot security updates**.

