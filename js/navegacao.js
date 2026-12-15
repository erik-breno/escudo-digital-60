// Escudo Digital 60+ — troca de telas, início do app e registro do PWA
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// ==========================================
// 3. NAVEGAÇÃO ENTRE TELAS E PRÉ-CARREGAMENTO
// ==========================================
// Histórico: o botão "voltar" do celular volta para o Início em vez de fechar o app.
// Fica no máximo uma entrada acima do Início; telas seguintes substituem a atual.
function currentHistoryScreen() {
  return (history.state && history.state.screen) || 'screen-home';
}

function showScreen(screenId, { fromHistory = false } = {}) {
  if (!fromHistory) {
    const current = currentHistoryScreen();
    if (screenId === 'screen-home') {
      if (current !== 'screen-home') {
        history.back(); // o evento popstate mostra o Início
        return;
      }
    } else if (current === 'screen-home') {
      history.pushState({ screen: screenId }, '');
    } else {
      history.replaceState({ screen: screenId }, '');
    }
  }

  // Saiu do caminho "cadastrar contato pelo Detetive" sem salvar: esquece a volta
  if (screenId !== 'screen-emergency') voltarAoDetetiveAposContato = false;

  stopAllAudio();
  document.querySelectorAll('main > section.card').forEach((section) => {
    section.classList.add('hidden');
  });
  const screen = document.getElementById(screenId);
  screen.classList.remove('hidden');
  window.scrollTo({ top: 0, behavior: 'smooth' });

  // Leva o foco ao título da nova tela (leitores de tela anunciam a mudança)
  const heading = screen.querySelector('h1, h2');
  if (heading) {
    heading.setAttribute('tabindex', '-1');
    heading.focus({ preventScroll: true });
  }

  if (screenId === 'screen-home') {
    updateSimulatorHomeButton();
  }

  if (screenId === 'screen-home') {
    preloadSpeech(HOME_SPEECH);
  } else if (screenId === 'screen-sim') {
    preloadSpeech(getScenarioSpeechText(currentScenarioIdx));
    // Ligação: já prepara a fala do golpista, para tocar logo no "Atender"
    const sc = scenarios[currentScenarioIdx];
    if (sc && sc.ligacao) preloadSpeech(sc.message, { voz: sc.ligacao.voz || 'padrao' });
  } else if (screenId === 'screen-feedback' && lastFeedbackSpeech) {
    preloadSpeech(lastFeedbackSpeech);
  } else if (screenId === 'screen-emergency') {
    preloadSpeech(EMERGENCY_SPEECH);
    if (!fromHistory) trackEvent('emergencia_aberta');
  }
}

function goHome() {
  showScreen('screen-home');
}

// Aviso de "sem internet": o Simulador e a Emergência funcionam offline
function updateOnlineStatus() {
  document.getElementById('offline-banner').classList.toggle('hidden', navigator.onLine);
  if (navigator.onLine && !serverAwake) {
    wakeUpServer();
  }
}

window.addEventListener('online', updateOnlineStatus);
window.addEventListener('offline', updateOnlineStatus);

window.addEventListener('popstate', (event) => {
  const target = (event.state && event.state.screen) || 'screen-home';
  showScreen(target, { fromHistory: true });
});

window.addEventListener('DOMContentLoaded', () => {
  const saved = loadState();
  applyFontLevel(saved.fontLevel || 0);
  applyVoiceLevel(saved.voiceLevel || 0);
  if (saved.highContrast) {
    document.body.classList.add('high-contrast');
    document.getElementById('btn-contrast').setAttribute('aria-pressed', 'true');
  }
  history.replaceState({ screen: 'screen-home' }, '');
  updateSimulatorHomeButton();
  loadScenarios().then(updateSimulatorHomeButton).catch(() => {});
  updateOnlineStatus();

  if (navigator.onLine) {
    wakeUpServer();
  }
  try {
    if (!sessionStorage.getItem('escudo-contado')) {
      sessionStorage.setItem('escudo-contado', '1');
      trackEvent('app_aberto');
    }
  } catch (err) { /* modo privado sem sessionStorage */ }
  preloadSpeech(HOME_SPEECH);
  receiveSharedContent();
  renderTrustedContact();

  // Ditado por voz só aparece se o navegador tiver esse recurso
  if (!SpeechRecognitionAPI) {
    document.getElementById('btn-dictate').classList.add('hidden');
  }

  // O iPhone não permite que apps da web recebam compartilhamentos
  if (/iPhone|iPad|iPod/i.test(navigator.userAgent)) {
    document.getElementById('share-tip').classList.add('hidden');
  }
});

// ==========================================
// 6. REGISTRO DO PWA (SERVICE WORKER)
// ==========================================
// Aviso de "versão nova": o app pode ficar dias aberto no celular. Quando
// chega um service worker novo, perguntamos a versão dele; se for diferente da
// versão desta página, aparece o aviso com o botão "Atualizar agora".
// (Quem abre o app depois da publicação já recebe a página nova: versões iguais,
// nenhum aviso.)
function versaoDoServiceWorker() {
  return new Promise((resolve) => {
    const sw = navigator.serviceWorker.controller;
    if (!sw) { resolve(null); return; }
    const canal = new MessageChannel();
    canal.port1.onmessage = (e) => resolve(e.data && e.data.versao);
    sw.postMessage({ tipo: 'versao' }, [canal.port2]);
    setTimeout(() => resolve(null), 3000);
  });
}

function mostrarAvisoVersaoNova() {
  const banner = document.getElementById('versao-banner');
  if (!banner.classList.contains('hidden')) return;
  banner.classList.remove('hidden');
  trackEvent('versao_nova', 'aviso');
}

function atualizarApp() {
  trackEvent('versao_nova', 'atualizou');
  location.reload();
}

if ('serviceWorker' in navigator) {
  // Na primeira instalação não há versão antiga: nada a avisar
  const jaTinhaServiceWorker = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener('controllerchange', async () => {
    if (!jaTinhaServiceWorker) return;
    const versao = await versaoDoServiceWorker();
    if (versao && versao !== VERSAO_APP) mostrarAvisoVersaoNova();
  });

  window.addEventListener('load', () => {
    // updateViaCache 'none': confere o sw.js e o versao.js sempre na internet
    navigator.serviceWorker.register('./sw.js', { updateViaCache: 'none' })
      .then((reg) => {
        // Procura versão nova quando a pessoa volta ao app e a cada 30 minutos
        const procurar = () => { if (navigator.onLine) reg.update().catch(() => {}); };
        document.addEventListener('visibilitychange', () => {
          if (document.visibilityState === 'visible') procurar();
        });
        setInterval(procurar, 30 * 60 * 1000);
      })
      .catch((err) => console.error('Erro ao registrar PWA:', err));
  });
}
