# Cenários do simulador

Os cenários do **Simulador de Golpes** ficam no arquivo [`cenarios.json`](cenarios.json). Para incluir, mudar ou tirar um cenário, basta editar esse arquivo: não precisa mexer no código do app.

## Como incluir um cenário novo

1. Copie um cenário inteiro, desde o `{` até o `}` correspondente.
2. Cole depois do último cenário. Coloque uma **vírgula** entre o `}` do cenário anterior e o `{` do novo.
3. Troque os textos.
4. Envie para o GitHub. Os testes automáticos conferem o arquivo e avisam se algo estiver errado.

O número do cenário ("Cenário 10 de 10") é calculado pelo app. O título (`title`) é só o texto que aparece no topo da tela.

## Campos de cada cenário

| Campo | O que é |
|---|---|
| `id` | Nome curto e único do cenário, com letras minúsculas, números e hífen. Ex.: `"falso-sorteio"`. **Não mude depois de publicado**: é ele que guarda os selos já ganhos |
| `title` | Título que aparece no topo. Ex.: `"Cenário 10: Falso sorteio"` |
| `context` | Explica a situação. Ex.: `"Você recebeu este SMS..."` |
| `avatar` | Letra ou emoji que aparece na bolinha do remetente |
| `sender` | Nome ou número de quem mandou a mensagem |
| `subsender` | Texto pequeno embaixo do remetente. Ex.: `"Número desconhecido"` |
| `message` | A mensagem do golpista, do jeito que chega no celular. Endereços que começam com `http://` ou `https://` aparecem sublinhados e podem ser tocados: tocar conta como cair no golpe |
| `linkDica` | Obrigatório se a `message` tiver link. Explicação que aparece quando a pessoa toca no link. Ex.: `"Esse endereço não é do banco..."` |
| `ligacao` | Opcional. Transforma o cenário numa **ligação**: aparece a tela de chamada com o botão "📞 Atender e ouvir a ligação", e a `message` passa a ser **o que o golpista fala** (lida em voz alta e também mostrada escrita). Ex.: `{ "voz": "masculina" }`. Vozes: `"padrao"` (feminina, a mesma do app) ou `"masculina"`. Fala de ligação não tem link. No `sender`, ponha o nome que aparece na tela (ex.: `"Central de Segurança"`); no `subsender`, o número |
| `regiao` | Opcional. Para golpes do mapeamento regional: aparece a etiqueta "📍 Golpe comum no ..." Ex.: `"Pará"` |
| `selo` | O selo ganho ao acertar o cenário: `{ "emoji": "🎁", "nome": "Imune a Prêmio Falso" }`. Cada cenário precisa de um nome de selo diferente |
| `options` | As respostas que a pessoa pode escolher (veja abaixo). Mínimo de 2 |
| `highlights` | Trechos da mensagem que ficam marcados em amarelo depois da resposta. **Cada trecho precisa estar escrito igual na `message`**, com os mesmos acentos, maiúsculas e espaços |
| `tips` | Dicas que aparecem depois da resposta |

## Campos de cada opção (`options`)

| Campo | O que é |
|---|---|
| `text` | Texto do botão |
| `isSafe` | `true` se a atitude é segura, `false` se cairia no golpe. Vai **sem aspas** |
| `resultTitle` | Título do resultado. Ex.: `"✅ Muito bem!"` ou `"⚠️ Atenção!"` |
| `resultSummary` | Explicação do resultado |

Cada cenário precisa ter pelo menos uma opção segura e uma insegura.

## Cuidados com o formato (JSON)

- Os textos ficam entre **aspas duplas** `"assim"`. Para usar aspas dentro do texto, escreva `\"`. Também dá para usar aspas simples `'assim'` dentro do texto.
- Não deixe vírgula depois do **último** item de uma lista.
- Use números e nomes **inventados**. Para telefones, siga o padrão `(93) 99123-4567`.

# Golpe da semana

O aviso **"📢 Golpe da semana"** da tela inicial vem do arquivo [`golpe-da-semana.json`](golpe-da-semana.json). A ideia é trocar o golpe a cada semana (ou a cada quinze dias), escolhendo um que está circulando, com base no mapeamento de golpes do projeto.

| Campo | O que é |
|---|---|
| `id` | Nome curto e **novo a cada golpe**, com letras minúsculas, números e hífen. Ex.: `"2027-01-falso-consignado"`. Quem tocou em "Já entendi" só volta a ver o aviso quando o `id` muda |
| `titulo` | Nome do golpe, curto (até 80 letras) |
| `resumo` | Como o golpe chega e o que o golpista quer, em 2 ou 3 frases |
| `sinais` | Lista de 1 a 5 sinais de alerta |
| `oQueFazer` | O que a pessoa deve fazer |
| `cenario` | Opcional. O `id` de um cenário do simulador parecido. Aparece o botão "🎯 Treinar com um exemplo" |
| `publicadoEm` e `validoAte` | Datas no formato ano-mês-dia, ex.: `"2026-12-14"`. O aviso só aparece entre essas duas datas (no máximo 2 meses). Passou da data, o aviso some sozinho |

Não escreva endereços com `http://` no aviso. Os testes automáticos conferem o arquivo quando ele é enviado ao GitHub.
