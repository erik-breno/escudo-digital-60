// Escudo Digital 60+ — "Golpe da semana" na tela inicial
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).
//
// A equipe atualiza o arquivo dados/golpe-da-semana.json com um golpe que está
// circulando (com base no mapeamento do projeto). O aviso só aparece entre
// "publicadoEm" e "validoAte"; quem toca em "Já entendi" não o vê de novo até
// a equipe publicar outro (com outro "id").

let golpeDaSemana = null;

function hojeNoCelular() {
  const d = new Date();
  const dois = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${dois(d.getMonth() + 1)}-${dois(d.getDate())}`;
}

function golpeValido(g) {
  if (!g || typeof g !== 'object' || !g.id || !g.titulo || !g.resumo) return false;
  if (!Array.isArray(g.sinais) || !g.oQueFazer) return false;
  const hoje = hojeNoCelular();
  return (!g.publicadoEm || g.publicadoEm <= hoje) && (!g.validoAte || hoje <= g.validoAte);
}

async function carregarGolpeDaSemana() {
  try {
    const res = await fetch('./dados/golpe-da-semana.json');
    if (!res.ok) return;
    const g = await res.json();
    if (!golpeValido(g) || loadState().golpeSemanaVisto === g.id) return;
    golpeDaSemana = g;
    mostrarGolpeDaSemana();
  } catch (err) {
    // Sem o arquivo (ou sem internet e sem cópia guardada): o aviso só não aparece
  }
}

function mostrarGolpeDaSemana() {
  const g = golpeDaSemana;
  document.getElementById('golpe-semana-titulo').textContent = g.titulo;
  document.getElementById('golpe-semana-resumo').textContent = g.resumo;
  const lista = document.getElementById('golpe-semana-sinais');
  lista.replaceChildren(...g.sinais.map((sinal) => {
    const li = document.createElement('li');
    li.textContent = sinal;
    return li;
  }));
  document.getElementById('golpe-semana-fazer').textContent = g.oQueFazer;
  document.getElementById('golpe-semana').classList.remove('hidden');
  atualizarTreinoDoGolpe();
}

// "Treinar com um exemplo" só aparece se o cenário indicado existe
function atualizarTreinoDoGolpe() {
  const btn = document.getElementById('btn-golpe-semana-treinar');
  const existe = !!(golpeDaSemana && golpeDaSemana.cenario && scenarios.some((sc) => sc.id === golpeDaSemana.cenario));
  btn.classList.toggle('hidden', !existe);
}

function abrirGolpeDaSemana() {
  const btn = document.getElementById('btn-golpe-semana');
  const detalhes = document.getElementById('golpe-semana-detalhes');
  const abrir = detalhes.classList.contains('hidden');
  detalhes.classList.toggle('hidden', !abrir);
  btn.setAttribute('aria-expanded', abrir ? 'true' : 'false');
  btn.textContent = abrir ? '🔼 Fechar' : '👀 Ver como é o golpe';
  if (abrir) {
    trackEvent('golpe_semana', 'aberto');
    preloadSpeech(textoGolpeDaSemana());
  }
}

function textoGolpeDaSemana() {
  const g = golpeDaSemana;
  return `Golpe da semana: ${g.titulo}. ${g.resumo} Sinais de alerta: ${g.sinais.join(' ')} O que fazer: ${g.oQueFazer}`;
}

function falarGolpeDaSemana(btn) {
  if (golpeDaSemana) speakText(textoGolpeDaSemana(), btn);
}

async function treinarGolpeDaSemana() {
  try {
    await loadScenarios();
  } catch (err) {
    alert('Não foi possível abrir o treino agora. Confira a internet e toque de novo.');
    return;
  }
  const idx = scenarios.findIndex((sc) => sc.id === golpeDaSemana.cenario);
  if (idx < 0) return;
  trackEvent('golpe_semana', 'treino');
  iniciarCenarioAvulso(idx, '📢 Golpe da semana');
}

function dispensarGolpeDaSemana() {
  if (!golpeDaSemana) return;
  trackEvent('golpe_semana', 'entendido');
  saveState({ golpeSemanaVisto: golpeDaSemana.id });
  document.getElementById('golpe-semana').classList.add('hidden');
  // O foco não pode sumir junto com o aviso: vai para o primeiro botão do início
  document.querySelector('#screen-home .action-card').focus();
}

window.addEventListener('DOMContentLoaded', () => {
  carregarGolpeDaSemana();
  loadScenarios().then(atualizarTreinoDoGolpe).catch(() => {});
});
