// Escudo Digital 60+ — tarja: cobrir dados pessoais no print antes de enviar
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).
//
// A pessoa passa o dedo sobre o nome, o CPF, o saldo... e fica uma faixa preta
// por cima, como um marcador grosso. A tarja é desenhada na PRÓPRIA imagem:
// o que vai para a IA é sempre a foto já coberta. A foto original fica só na
// memória do celular e é apagada ao remover a foto ou sair do app.

// Em fração da largura da foto. A média (64 px num print de 900 px) é mais alta
// que uma linha de texto do WhatsApp: a tarja precisa sobrar, não ficar justa.
const GROSSURAS = [
  { nome: 'fina', fracao: 1 / 25 },
  { nome: 'média', fracao: 1 / 14 },
  { nome: 'grossa', fracao: 1 / 8 },
];

let tarjaBase = null;      // canvas com o print reduzido, sem tarjas (nunca é enviado)
let tarjaTracos = [];      // [{ grossura, pontos: [{x, y}] }] em pixels da imagem
let tarjaTraco = null;     // traço sendo desenhado agora
let tarjaGrossuraIdx = 1;  // começa na média

function tarjaCanvas() {
  return document.getElementById('tarja-canvas');
}

// Chamada pelo detetive.js quando um print é escolhido ou compartilhado
function iniciarTarja(canvasBase) {
  tarjaBase = canvasBase;
  tarjaTracos = [];
  tarjaTraco = null;
  const canvas = tarjaCanvas();
  canvas.width = canvasBase.width;
  canvas.height = canvasBase.height;
  redesenharTarja();
  atualizarImagemComTarja();
}

function limparTarja() {
  tarjaBase = null;
  tarjaTracos = [];
  tarjaTraco = null;
  const canvas = tarjaCanvas();
  canvas.width = 0;
  canvas.height = 0;
  atualizarStatusTarja();
}

function grossuraAtual() {
  return Math.max(16, Math.round(tarjaBase.width * GROSSURAS[tarjaGrossuraIdx].fracao));
}

function desenharTraco(ctx, traco) {
  ctx.strokeStyle = '#000000';
  ctx.fillStyle = '#000000';
  ctx.lineWidth = traco.grossura;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  const [primeiro, ...resto] = traco.pontos;
  if (!resto.length) { // um toque só: um ponto redondo
    ctx.beginPath();
    ctx.arc(primeiro.x, primeiro.y, traco.grossura / 2, 0, Math.PI * 2);
    ctx.fill();
    return;
  }
  ctx.beginPath();
  ctx.moveTo(primeiro.x, primeiro.y);
  resto.forEach((p) => ctx.lineTo(p.x, p.y));
  ctx.stroke();
}

function redesenharTarja() {
  if (!tarjaBase) return;
  const ctx = tarjaCanvas().getContext('2d');
  ctx.drawImage(tarjaBase, 0, 0);
  tarjaTracos.forEach((t) => desenharTraco(ctx, t));
  if (tarjaTraco) desenharTraco(ctx, tarjaTraco);
}

// A imagem que vai para a análise: sempre a do canvas, com as tarjas
function atualizarImagemComTarja() {
  uploadedImageMime = 'image/jpeg';
  uploadedImageBase64 = tarjaCanvas().toDataURL('image/jpeg', 0.75);
  atualizarStatusTarja();
}

function atualizarStatusTarja() {
  const n = tarjaTracos.length;
  document.getElementById('tarja-status').textContent = n
    ? `✅ ${n} ${n === 1 ? 'tarja' : 'tarjas'} na foto. Só a foto com as tarjas será enviada.`
    : 'Nenhuma tarja ainda. Se não aparecer nenhum dado seu, pode analisar assim mesmo.';
  document.getElementById('btn-tarja-desfazer').disabled = n === 0;
}

function trocarGrossuraTarja() {
  tarjaGrossuraIdx = (tarjaGrossuraIdx + 1) % GROSSURAS.length;
  document.getElementById('btn-tarja-grossura').textContent = `🖍️ Tarja ${GROSSURAS[tarjaGrossuraIdx].nome}`;
}

function desfazerTarja() {
  tarjaTracos.pop();
  redesenharTarja();
  atualizarImagemComTarja();
}

function quantasTarjas() {
  return tarjaTracos.length;
}

// ---------- Dedo, caneta ou mouse ----------
function pontoNaImagem(event) {
  const canvas = tarjaCanvas();
  const r = canvas.getBoundingClientRect();
  return {
    x: Math.round(((event.clientX - r.left) / r.width) * canvas.width),
    y: Math.round(((event.clientY - r.top) / r.height) * canvas.height),
  };
}

function comecarTraco(event) {
  if (!tarjaBase) return;
  event.preventDefault();
  tarjaCanvas().setPointerCapture(event.pointerId);
  tarjaTraco = { grossura: grossuraAtual(), pontos: [pontoNaImagem(event)] };
  redesenharTarja();
}

function continuarTraco(event) {
  if (!tarjaTraco) return;
  event.preventDefault();
  tarjaTraco.pontos.push(pontoNaImagem(event));
  redesenharTarja();
}

function terminarTraco() {
  if (!tarjaTraco) return;
  tarjaTracos.push(tarjaTraco);
  tarjaTraco = null;
  redesenharTarja();
  atualizarImagemComTarja();
}

window.addEventListener('DOMContentLoaded', () => {
  const canvas = tarjaCanvas();
  canvas.addEventListener('pointerdown', comecarTraco);
  canvas.addEventListener('pointermove', continuarTraco);
  canvas.addEventListener('pointerup', terminarTraco);
  canvas.addEventListener('pointercancel', terminarTraco);
  atualizarStatusTarja();
});
