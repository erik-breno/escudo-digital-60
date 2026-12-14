// Escudo Digital 60+ — configuração, dados salvos no celular, cenários e contagem de uso
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// Endereço do backend (FastAPI no Render). Para testar com o backend local,
// troque por 'http://localhost:8000'.
const API_BASE = 'https://escudo-digital-60.onrender.com';

let currentScenarioIdx = 0;
let currentFontLevel = 0;
let lastFeedbackSpeech = "";

// Preferências e progresso salvos no próprio celular (localStorage)
const STORAGE_KEY = 'escudo-digital-60';

function loadState() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch (_) {
    return {};
  }
}

function saveState(patch) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...loadState(), ...patch }));
  } catch (_) {
    // Modo privado ou armazenamento cheio: o app segue funcionando sem salvar
  }
}

// Cenários do simulador: ficam em dados/cenarios.json (fácil de editar sem
// mexer no código; veja dados/LEIA-ME.md). O service worker guarda uma cópia
// para o treino funcionar sem internet.
let scenarios = [];
let scenariosPromise = null;

function loadScenarios() {
  if (!scenariosPromise) {
    scenariosPromise = fetch('./dados/cenarios.json')
      .then((res) => {
        if (!res.ok) throw new Error(`Erro ${res.status} ao carregar os cenários`);
        return res.json();
      })
      .then((data) => {
        if (!Array.isArray(data) || !data.length) throw new Error('Lista de cenários vazia');
        scenarios = data;
        return data;
      })
      .catch((err) => {
        scenariosPromise = null; // deixa tentar de novo no próximo toque
        throw err;
      });
  }
  return scenariosPromise;
}

loadScenarios().catch(() => {}); // já começa a carregar ao abrir o app

// O servidor gratuito do Render "dorme" sem uso e leva até 1 minuto para acordar.
// Ao abrir o app já mandamos um "toque" para ele ir acordando.
let serverAwake = false;

function wakeUpServer() {
  fetch(`${API_BASE}/`)
    .then((res) => { if (res.ok) serverAwake = true; })
    .catch(() => {});
}

// Contagem anônima de uso (para o relatório do PET).
// Envia só o nome do evento, por exemplo "ligacao" + "190". Nada de texto,
// print, nome ou telefone. Se falhar, ninguém percebe: o app segue normal.
function trackEvent(evento, detalhe) {
  if (!navigator.onLine) return;
  try {
    fetch(`${API_BASE}/evento`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(detalhe ? { evento, detalhe } : { evento }),
      keepalive: true,
    }).catch(() => {});
  } catch (err) { /* navegador antigo: ignora */ }
}

// Mostra o texto de uma mensagem com os links sublinhados, como no WhatsApp.
// O toque no link não abre nada: chama aoTocar (no treino, conta como "caiu no
// golpe"). Montado com nós de texto (sem innerHTML).
function escaparRegex(texto) {
  return texto.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function linksDaMensagem(texto) {
  return (texto.match(/https?:\/\/[^\s]+/g) || []).map((url) => url.replace(/[.,;:!?)]+$/, ''));
}

function mostrarMensagemComLinks(alvo, texto, links, aoTocar) {
  const lista = (links || []).filter(Boolean);
  if (!lista.length) {
    alvo.textContent = texto;
    return;
  }
  const regex = new RegExp(`(${lista.map(escaparRegex).join('|')})`);
  const nos = texto.split(regex).filter((parte) => parte !== '').map((parte) => {
    if (!lista.includes(parte)) return document.createTextNode(parte);
    const link = document.createElement('a');
    link.href = '#';
    link.className = 'msg-link';
    link.textContent = parte;
    link.addEventListener('click', (event) => {
      event.preventDefault();
      aoTocar(parte);
    });
    return link;
  });
  alvo.replaceChildren(...nos);
}

// Ligações: qualquer link com data-ligacao (os fixos e os do contato de confiança)
document.addEventListener('click', (event) => {
  const link = event.target.closest && event.target.closest('a[data-ligacao]');
  if (link) trackEvent('ligacao', link.dataset.ligacao);
});
