// Escudo Digital 60+ — alerta básico SEM internet (feito no próprio celular)
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).
//
// Sem conexão, a IA não pode analisar. Mesmo assim, dá para procurar os sinais
// mais comuns de golpe com regras fixas, as mesmas da "segunda opinião" do
// servidor (backend/verificacao.py): pedido de Pix, de código ou senha, de
// instalar aplicativo, de foto de documento, links, pressa e "número novo".
// Nada sai do celular. Quando a internet volta, a análise completa começa sozinha.

// Tira acentos e põe em minúsculas: "Faça" vira "faca" (assim as regras ficam simples)
function textoSemAcento(texto) {
  return String(texto || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
}

const LOCAL_PEDE_PIX = /\b(faca|fazer|faz|mande|manda|envie|enviar|transfira|transferir|deposite|depositar|pague|pagar|devolva|devolver|empreste|emprestar|consegue fazer)\b.{0,60}?(\bpix\b|\btransferencia\b|\bdeposito\b|r\$|\breais\b|\btaxa\b|\bboleto\b)/g;
const LOCAL_CHAVE_PIX = /\bchave\s+pix\b/;
const LOCAL_PEDE_SENHA = /\b(informe|informar|digite|digitar|confirme|confirmar|envie|enviar|passe|passar|fale|falar|diga|dizer|mande|mandar|atualize|atualizar|me (passa|fala|diz|manda))\b.{0,40}?\b(senha|codigo|token|cartao)\b/g;
const LOCAL_PEDE_APP = /\b(baixe|baixar|instale|instalar)\b.{0,40}?\b(aplicativo|app|programa|apk)\b/g;
const LOCAL_PEDE_DOCUMENTO = /\b(envie|enviar|mande|mandar|tire|tirar|manda|passe|passar)\b.{0,40}?\b(selfie|foto\s+(do|da|de)\s+(seu\s+|sua\s+)?(documento|rg|cnh|identidade|cartao|rosto))/g;
const LOCAL_NEGACAO_ANTES = /\b(nunca|nao|jamais|nem)\b[^.!?\n]{0,25}$/;
const LOCAL_PRESSA = /\b(urgente|urgencia|imediatamente|ultimo aviso|ultima chance|em 24 ?h(oras)?|hoje mesmo|agora mesmo|bloquead[ao]s?|suspens[ao]|sera (bloquead|suspens|cancelad|devolvid)[ao])\b/;
const LOCAL_NUMERO_NOVO = /\b(numero novo|novo numero|troquei de numero|mudei de numero|celular (caiu|quebrou|foi roubado)|perdi (o|meu) celular|esse (e o )?meu (numero )?novo)\b/;

const LOCAL_TLDS = 'com|net|org|br|info|xyz|top|site|online|app|link|io|me|co|cc|ly|gl|at|id|gy|store|shop|club|live|vip|cloud|tk|ml|ga|cf|gq|buzz|icu|website|space|fun';
const LOCAL_LINK = new RegExp(
  `(?:https?:\\/\\/[^\\s<>"']+)|(?:www\\.[^\\s<>"']+)|(?:\\b[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\\.[a-z0-9-]+)*\\.(?:${LOCAL_TLDS})\\b(?:\\/[^\\s<>"']*)?)`,
  'gi');

const LOCAL_OFICIAIS = [
  'bb.com.br', 'itau.com.br', 'bradesco.com.br', 'santander.com.br', 'nubank.com.br', 'inter.co',
  'bancointer.com.br', 'sicredi.com.br', 'sicoob.com.br', 'c6bank.com.br', 'picpay.com',
  'mercadopago.com.br', 'banpara.b.br', 'bancodaamazonia.com.br', 'caixa.gov.br',
  'correios.com.br', 'whatsapp.com', 'serasa.com.br',
];
const LOCAL_MARCAS = [
  'gov', 'inss', 'caixa', 'itau', 'bradesco', 'santander', 'nubank', 'banco', 'bb-', 'correios',
  'receita', 'serasa', 'pix', 'banpara', 'sicredi', 'sicoob', 'picpay', 'mercadopago', 'detran',
  'prova-vida', 'provadevida', 'beneficio', 'fgts', 'cnh',
];

// Pedido sem "nunca"/"não" logo antes (ex.: "nunca informe sua senha" não é pedido)
function pedidoSemNegacao(regex, texto) {
  regex.lastIndex = 0;
  let m;
  while ((m = regex.exec(texto)) !== null) {
    const antes = texto.slice(Math.max(0, m.index - 30), m.index);
    if (!LOCAL_NEGACAO_ANTES.test(antes)) return true;
  }
  return false;
}

function dominioLocal(url) {
  const semProtocolo = url.replace(/^[a-z][a-z0-9+.-]*:\/\//i, '');
  return semProtocolo.split(/[/?#:]/)[0].toLowerCase().replace(/\.$/, '');
}

function linkImitaMarca(dominio) {
  if (dominio === 'gov.br' || dominio.endsWith('.gov.br')) return false;
  if (LOCAL_OFICIAIS.some((d) => dominio === d || dominio.endsWith(`.${d}`))) return false;
  if (/^\d{1,3}(\.\d{1,3}){3}$/.test(dominio)) return true; // números no lugar do nome do site
  return LOCAL_MARCAS.some((marca) => dominio.includes(marca));
}

// Devolve os sinais encontrados no texto, do mais grave para o mais leve
function sinaisLocais(texto) {
  const t = textoSemAcento(texto);
  const links = (String(texto || '').match(LOCAL_LINK) || []).map((u) => dominioLocal(u.replace(/[.,;:!?)\]}]+$/, '')));
  const oficiais = links.filter((d) => d === 'gov.br' || d.endsWith('.gov.br')
    || LOCAL_OFICIAIS.some((o) => d === o || d.endsWith(`.${o}`)));
  const imitacoes = links.filter(linkImitaMarca);
  const sinais = [];
  if (imitacoes.length) sinais.push({ id: 'link_imitacao', grave: true, texto: 'Tem um link que imita banco, governo ou empresa conhecida.' });
  if (pedidoSemNegacao(LOCAL_PEDE_SENHA, t)) sinais.push({ id: 'senha', grave: true, texto: 'Pede senha, código ou dados do cartão.' });
  if (pedidoSemNegacao(LOCAL_PEDE_PIX, t) || LOCAL_CHAVE_PIX.test(t)) sinais.push({ id: 'pix', grave: true, texto: 'Pede Pix, transferência ou pagamento.' });
  if (pedidoSemNegacao(LOCAL_PEDE_APP, t)) sinais.push({ id: 'app', grave: true, texto: 'Pede para instalar um aplicativo.' });
  if (pedidoSemNegacao(LOCAL_PEDE_DOCUMENTO, t)) sinais.push({ id: 'documento', grave: true, texto: 'Pede foto de documento ou selfie.' });
  if (links.length > imitacoes.length + oficiais.length) sinais.push({ id: 'link', grave: false, texto: 'Tem link para um site desconhecido.' });
  if (LOCAL_NUMERO_NOVO.test(t)) sinais.push({ id: 'numero_novo', grave: false, texto: 'Diz que trocou de número ou de celular.' });
  if (LOCAL_PRESSA.test(t)) sinais.push({ id: 'pressa', grave: false, texto: 'Fala em pressa, bloqueio ou prazo curto.' });
  return sinais;
}

// ---------------------------------------------------------------------------
// Resultado sem internet e análise completa quando a conexão voltar
// ---------------------------------------------------------------------------
let analisePendente = false;      // a pessoa pediu análise sem internet
let eventoOfflinePendente = null; // contagem guardada até a internet voltar

function elemento(tag, classe, texto) {
  const el = document.createElement(tag);
  if (classe) el.className = classe;
  if (texto) el.textContent = texto;
  return el;
}

function mostrarAlertaSemInternet(resultDiv, texto, temPrint) {
  const sinais = texto ? sinaisLocais(texto) : [];
  const graves = sinais.some((s) => s.grave);
  let classe = 'alert-warning';
  let titulo;
  let explicacao;
  if (sinais.length) {
    classe = graves ? 'alert-danger' : 'alert-warning';
    titulo = graves ? '🚨 Cuidado: esta mensagem tem sinais de golpe' : '⚠️ Atenção: encontramos sinais de alerta';
    explicacao = 'Você está sem internet, então o celular fez só uma conferência básica. Encontramos:';
  } else if (texto) {
    titulo = '📵 Sem internet: conferência básica';
    explicacao = 'O celular não achou os sinais mais comuns de golpe. Isso não quer dizer que a mensagem é segura: só a análise completa pode dizer.';
  } else {
    titulo = '📵 Você está sem internet';
    explicacao = 'Sem internet não dá para ler o print. Se puder, escreva ou cole o texto da mensagem para uma conferência básica.';
  }
  eventoOfflinePendente = sinais.length ? 'com_sinais' : (texto ? 'sem_sinais' : 'so_print');

  const box = elemento('div', `alert-box ${classe}`);
  box.id = 'alerta-sem-internet';
  box.appendChild(elemento('h3', '', titulo));
  box.appendChild(elemento('p', 'text-strong', explicacao));
  if (sinais.length) {
    const lista = elemento('ul', 'checklist');
    lista.id = 'alerta-sem-internet-sinais';
    sinais.forEach((s) => lista.appendChild(elemento('li', '', s.texto)));
    box.appendChild(lista);
  }
  const conselho = elemento('p', 'text-strong');
  conselho.appendChild(elemento('strong', '', 'Enquanto isso: '));
  conselho.appendChild(document.createTextNode('não clique em links, não faça Pix e não passe códigos. Na dúvida, ligue para o seu banco ou para alguém de confiança.'));
  box.appendChild(conselho);
  const aviso = elemento('p', 'mb-0', '🔄 Quando a internet voltar, a análise completa com a Inteligência Artificial começa sozinha. Deixe esta tela aberta.');
  aviso.id = 'alerta-sem-internet-retomar';
  box.appendChild(aviso);
  if (temPrint && texto) {
    box.appendChild(elemento('p', 'tech-detail', 'O print será analisado junto quando a internet voltar.'));
  }

  resultDiv.replaceChildren(box);
  resultDiv.classList.remove('hidden');
  analisePendente = true;
}

// Internet voltou: manda a contagem guardada e, se a pessoa ainda está no
// Detetive, faz a análise completa
window.addEventListener('online', () => {
  if (eventoOfflinePendente) {
    trackEvent('analise_offline', eventoOfflinePendente);
    eventoOfflinePendente = null;
  }
  if (!analisePendente) return;
  analisePendente = false;
  const noDetetive = !document.getElementById('screen-detective').classList.contains('hidden');
  const temAlgo = document.getElementById('suspect-input').value.trim() || uploadedImageBase64;
  if (noDetetive && temAlgo && document.getElementById('alerta-sem-internet')) {
    trackEvent('analise_offline', 'retomada');
    analyzeMessage();
  }
});
