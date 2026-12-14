// Escudo Digital 60+ — tela "Como instalar" e QR code para projetar na oficina
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// O Chrome do Android avisa quando o app pode ser instalado com um toque.
// Guardamos esse aviso para o botão "Instalar agora".
let pedidoDeInstalacao = null;

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault(); // não mostra a faixa do navegador sozinha; a pessoa escolhe
  pedidoDeInstalacao = event;
  atualizarTelaInstalar();
});

window.addEventListener('appinstalled', () => {
  pedidoDeInstalacao = null;
  trackEvent('instalacao', 'instalado');
  atualizarTelaInstalar();
});

function appInstalado() {
  return (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches)
    || navigator.standalone === true; // iPhone
}

function ehIphone() {
  return /iPhone|iPad|iPod/i.test(navigator.userAgent)
    || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1); // iPad novo
}

function atualizarTelaInstalar() {
  const instalado = appInstalado();
  document.getElementById('btn-instalar-home').classList.toggle('hidden', instalado);
  document.getElementById('instalar-ja-instalado').classList.toggle('hidden', !instalado);
  document.getElementById('btn-instalar-agora').classList.toggle('hidden', instalado || !pedidoDeInstalacao);
}

function abrirInstalar() {
  atualizarTelaInstalar();
  // Abre primeiro o passo a passo do celular da pessoa
  const iphone = ehIphone();
  document.getElementById('instalar-iphone').open = iphone;
  document.getElementById('instalar-android').open = !iphone;
  showScreen('screen-instalar');
  preloadSpeech(textoInstalar());
  trackEvent('instalacao', 'tela');
}

async function instalarAgora() {
  if (!pedidoDeInstalacao) return;
  const pedido = pedidoDeInstalacao;
  pedidoDeInstalacao = null; // o navegador só deixa usar uma vez
  pedido.prompt();
  try {
    await pedido.userChoice;
  } catch (err) { /* navegador antigo */ }
  atualizarTelaInstalar();
}

function textoInstalar() {
  const passos = ehIphone()
    ? 'No iPhone: abra o endereço no Safari. Toque no botão Compartilhar, o quadrado com uma seta para cima, '
      + 'na parte de baixo da tela. Arraste a lista para cima e toque em Adicionar à Tela de Início. '
      + 'Depois toque em Adicionar.'
    : 'No Android: abra o endereço no Chrome. Toque nos três pontinhos no canto de cima, à direita. '
      + 'Toque em Instalar app, ou em Adicionar à tela inicial. Depois confirme tocando em Instalar.';
  return `Como instalar o Escudo 60 mais. ${passos} Pronto: o escudo azul aparece junto dos outros aplicativos.`;
}

function falarInstalar(btn) {
  speakText(textoInstalar(), btn);
}

// ==========================================
// QR CODE EM TELA CHEIA (projetor da oficina)
// ==========================================
let focoAntesDoQr = null;

function abrirQrTelaCheia() {
  focoAntesDoQr = document.activeElement;
  const tela = document.getElementById('qr-tela-cheia');
  tela.classList.remove('hidden');
  document.body.classList.add('com-qr-tela-cheia');
  document.getElementById('btn-fechar-qr').focus();
}

function fecharQrTelaCheia() {
  document.getElementById('qr-tela-cheia').classList.add('hidden');
  document.body.classList.remove('com-qr-tela-cheia');
  if (focoAntesDoQr) focoAntesDoQr.focus();
}

document.addEventListener('keydown', (event) => {
  const tela = document.getElementById('qr-tela-cheia');
  if (tela.classList.contains('hidden')) return;
  if (event.key === 'Escape') {
    fecharQrTelaCheia();
  } else if (event.key === 'Tab') {
    event.preventDefault(); // o foco fica no botão Fechar enquanto o QR está aberto
    document.getElementById('btn-fechar-qr').focus();
  }
});

// Botão "voltar" do celular com o QR aberto: fecha o QR
window.addEventListener('popstate', () => {
  if (!document.getElementById('qr-tela-cheia').classList.contains('hidden')) fecharQrTelaCheia();
});

window.addEventListener('DOMContentLoaded', atualizarTelaInstalar);
