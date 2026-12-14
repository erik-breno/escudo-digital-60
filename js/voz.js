// Escudo Digital 60+ — acessibilidade (letra, contraste) e leitura em voz alta
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// ==========================================
// 2. ACESSIBILIDADE E ÁUDIO INSTANTÂNEO (PRE-FETCH)
// ==========================================
const ttsPlayer = document.getElementById('tts-player');
const audioBlobCache = {};
let activeAudioBtn = null;

const HOME_SPEECH = "Bem-vindo ao Escudo Digital 60+. Escolha uma das três opções abaixo: 1, Simulador de Golpes. 2, Detetive de Mensagens. 3, Emergência e Telefones Oficiais.";
const EMERGENCY_SPEECH = "Orientações de emergência caso tenha caído em um golpe. Passo 1: Ligue imediatamente para o seu banco usando o número atrás do cartão e peça o bloqueio e a devolução do Pix. Passo 2: Tire prints da conversa e guarde o comprovante. Passo 3: Registre um Boletim de Ocorrência, na delegacia ou pela internet, na Delegacia Virtual do Pará. Abaixo você pode tocar nos botões para ligar direto para a Polícia no 190, INSS no 135 ou Banco Central no 145. Também há o contato do Procon de Santarém, para problemas com bancos e empresas.";

function formatSpeechText(text) {
  return text
    .replace(/https?:\/\/[^\s]+/g, 'endereço de internet suspeito')
    .replace(/•/g, '.')
    .replace(/60\+/g, '60 mais')
    .replace(/R\$\s?(\d+)\.?(\d*),(\d+)/g, '$1$2 reais e $3 centavos')
    .replace(/R\$\s?(\d+)\.?(\d*)/g, '$1$2 reais')
    .replace(/,00 reais/g, ' reais')
    .trim();
}

const pendingPreloads = new Set();

// Voz em duas etapas: o texto vai escondido no corpo de um POST e o áudio é pedido
// por um código. Assim o texto não aparece nos registros (logs) do servidor.
const speechIdCache = {};

async function prepareSpeech(cleanText) {
  if (speechIdCache[cleanText]) return speechIdCache[cleanText];
  const res = await fetch(`${API_BASE}/falar/preparar`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: cleanText }),
  });
  if (!res.ok) throw new Error(`Erro ${res.status} ao preparar a voz`);
  const { id } = await res.json();
  if (!/^[0-9a-f]{32}$/.test(String(id))) throw new Error('Código de áudio inválido');
  speechIdCache[cleanText] = id;
  return id;
}

function speechAudioUrl(id) {
  return `${API_BASE}/falar/${id}`;
}

async function preloadSpeech(text) {
  const cleanText = formatSpeechText(text);
  if (audioBlobCache[cleanText] || pendingPreloads.has(cleanText) || !navigator.onLine) return;
  pendingPreloads.add(cleanText);

  try {
    const id = await prepareSpeech(cleanText);
    const res = await fetch(speechAudioUrl(id));
    if (!res.ok) {
      delete speechIdCache[cleanText]; // ex.: servidor reiniciou; prepara de novo na próxima vez
      return;
    }
    const blob = await res.blob();
    audioBlobCache[cleanText] = URL.createObjectURL(blob);
  } catch (_) {
    // Silencioso: tenta novamente no clique se necessário
  } finally {
    pendingPreloads.delete(cleanText);
  }
}

function resetAudioBtn() {
  if (activeAudioBtn) {
    activeAudioBtn.innerText = activeAudioBtn.dataset.originalText || "🔊 Ouvir em voz alta";
    activeAudioBtn = null;
  }
}

function stopAllAudio() {
  speakToken++; // cancela uma voz que ainda estava sendo preparada
  if (isDictating && recognition) {
    recognition.stop();
  }
  ttsPlayer.pause();
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
  }
  resetAudioBtn();
}

function applyFontLevel(level) {
  const scales = [1, 1.18, 1.35];
  const labels = ["Normal", "Grande", "Gigante"];
  currentFontLevel = scales[level] ? level : 0;
  document.documentElement.style.setProperty('--font-scale', scales[currentFontLevel]);
  document.getElementById('font-label').innerText = labels[currentFontLevel];
}

function toggleFontSize() {
  applyFontLevel((currentFontLevel + 1) % 3);
  saveState({ fontLevel: currentFontLevel });
}

function toggleContrast() {
  const on = document.body.classList.toggle('high-contrast');
  document.getElementById('btn-contrast').setAttribute('aria-pressed', on ? 'true' : 'false');
  saveState({ highContrast: on });
}

// Velocidade da voz: o áudio toca mais devagar sem mudar o tom (preservesPitch)
const VOICE_RATES = [1, 0.85, 0.72];
const VOICE_LABELS = ['Normal', 'Devagar', 'Bem devagar'];
let currentVoiceLevel = 0;

function currentVoiceRate() {
  return VOICE_RATES[currentVoiceLevel];
}

function applyVoiceRateToPlayer() {
  const rate = currentVoiceRate();
  ttsPlayer.preservesPitch = true;
  ttsPlayer.defaultPlaybackRate = rate;
  ttsPlayer.playbackRate = rate;
}

function applyVoiceLevel(level) {
  currentVoiceLevel = VOICE_RATES[level] ? level : 0;
  document.getElementById('voice-label').textContent = VOICE_LABELS[currentVoiceLevel];
  applyVoiceRateToPlayer();
}

function toggleVoiceRate() {
  applyVoiceLevel((currentVoiceLevel + 1) % VOICE_RATES.length);
  saveState({ voiceLevel: currentVoiceLevel });
}

function fallbackBrowserSpeech(cleanText) {
  resetAudioBtn();
  if (!('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(cleanText);
  utterance.lang = 'pt-BR';
  utterance.rate = 0.94 * currentVoiceRate();
  window.speechSynthesis.speak(utterance);
}

// Áudio "mudo" tocado no toque do botão: libera o player no iPhone,
// que só deixa tocar som iniciado diretamente por um toque.
const SILENT_AUDIO = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=';
let speakToken = 0;

function speakText(text, btnElement = null, { auto = false } = {}) {
  stopAllAudio();
  const token = ++speakToken;

  if (btnElement) {
    if (!btnElement.dataset.originalText) {
      btnElement.dataset.originalText = btnElement.innerText;
    }
    activeAudioBtn = btnElement;
  }

  const cleanText = formatSpeechText(text);
  const cachedUrl = audioBlobCache[cleanText];

  // Sem internet e sem áudio guardado: usa direto a voz do próprio celular
  if (!cachedUrl && !navigator.onLine) {
    fallbackBrowserSpeech(cleanText);
    return;
  }

  if (activeAudioBtn) {
    activeAudioBtn.innerText = cachedUrl ? "🔊 Falando..." : "⏳ Preparando voz...";
  }

  const playUrl = (url) => {
    ttsPlayer.onplaying = () => {
      if (activeAudioBtn) {
        activeAudioBtn.innerText = "🔊 Falando...";
      }
    };
    ttsPlayer.onended = () => {
      resetAudioBtn();
    };
    ttsPlayer.onerror = () => {
      if (token !== speakToken) return;
      delete speechIdCache[cleanText];
      fallbackBrowserSpeech(cleanText);
    };

    ttsPlayer.src = url;
    applyVoiceRateToPlayer(); // trocar o áudio volta a velocidade ao padrão
    const playPromise = ttsPlayer.play();
    if (playPromise !== undefined) {
      playPromise.catch((err) => {
        if (token !== speakToken) return;
        // Leitura automática bloqueada pelo navegador: a pessoa toca no botão "Ouvir"
        if (auto && err && err.name === 'NotAllowedError') {
          resetAudioBtn();
          return;
        }
        if (err && err.name === 'AbortError') return; // trocou de áudio no meio
        fallbackBrowserSpeech(cleanText);
      });
    }
  };

  if (cachedUrl) {
    playUrl(cachedUrl);
    return;
  }

  if (!auto) {
    ttsPlayer.onerror = null;
    ttsPlayer.src = SILENT_AUDIO;
    ttsPlayer.play().catch(() => {});
  }

  prepareSpeech(cleanText)
    .then((id) => {
      if (token === speakToken) playUrl(speechAudioUrl(id));
    })
    .catch(() => {
      if (token === speakToken) fallbackBrowserSpeech(cleanText);
    });
}

function getScenarioSpeechText(idx) {
  const sc = scenarios[idx];
  return `${sc.title}. ${sc.context}. A mensagem diz: ${sc.message}. O que você faria nessa situação?`;
}

function speakCurrentScenario(btn) {
  speakText(getScenarioSpeechText(currentScenarioIdx), btn);
}

function speakFeedback(btn) {
  speakText(lastFeedbackSpeech, btn);
}

function speakEmergency(btn) {
  speakText(EMERGENCY_SPEECH, btn);
}
