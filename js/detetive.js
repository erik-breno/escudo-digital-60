// Escudo Digital 60+ — Detetive de Golpes (análise de texto e print)
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// ==========================================
// 5. DETETIVE DE GOLPES (TEXTO + PRINT MULTIMODAL)
// ==========================================
let uploadedImageBase64 = null;
let uploadedImageMime = "image/jpeg";

function handleImageUpload(event) {
  const file = event.target.files[0];
  if (!file) return;
  processImageFile(file);
}

// Reduz a foto (máx. 900 px de largura) e abre no quadro de tarja.
// Usada pela galeria e pelo menu "Compartilhar" do celular.
function processImageFile(file, onReady) {
  const reader = new FileReader();
  reader.onload = function(e) {
    const img = new Image();
    img.onload = function() {
      const canvas = document.createElement('canvas');
      const MAX_WIDTH = 900;
      let width = img.width;
      let height = img.height;

      if (width > MAX_WIDTH) {
        height = Math.round((height * MAX_WIDTH) / width);
        width = MAX_WIDTH;
      }

      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d');
      // Fundo branco: partes transparentes não ficam pretas no JPEG
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, width, height);
      ctx.drawImage(img, 0, 0, width, height);

      // Abre a foto no quadro de tarja (js/tarja.js): a pessoa cobre os dados
      // pessoais e só a foto coberta é enviada
      iniciarTarja(canvas);
      document.getElementById('image-preview-container').classList.remove('hidden');
      if (onReady) onReady();
    };
    img.src = e.target.result;
  };
  reader.readAsDataURL(file);
}

// Abre o Detetive com o print/texto recebido pelo menu "Compartilhar".
// Não analisa sozinho: a pessoa confere a foto antes (pode ter dados pessoais).
async function receiveSharedContent() {
  const params = new URLSearchParams(location.search);
  if (!params.has('compartilhado')) return;

  // Limpa o endereço para um recarregamento não repetir o processo
  history.replaceState({ screen: 'screen-home' }, '', location.pathname);
  showScreen('screen-detective');

  let recebeuAlgo = false;
  try {
    const cache = await caches.open('escudo-digital-compartilhado');
    // Mesma pasta usada pelo service worker (o "scope" do app)
    const base = new URL('./', location.href).href;

    const textoResp = await cache.match(new URL('compartilhado/texto', base).href);
    if (textoResp) {
      const { title, text, url } = await textoResp.json();
      const juntos = [title, text, url].filter(Boolean).join('\n').trim();
      if (juntos) {
        document.getElementById('suspect-input').value = juntos;
        recebeuAlgo = true;
      }
    }

    const printResp = await cache.match(new URL('compartilhado/print', base).href);
    if (printResp) {
      const blob = await printResp.blob();
      if (blob.size > 0) {
        recebeuAlgo = true;
        processImageFile(blob, () => {
          document.getElementById('image-preview-container').scrollIntoView({ behavior: 'smooth', block: 'center' });
        });
      }
    }

    await cache.delete(new URL('compartilhado/texto', base).href);
    await cache.delete(new URL('compartilhado/print', base).href);
  } catch (_) {
    // Sem acesso ao cache: a pessoa ainda pode escolher o print pela galeria
  }

  const aviso = document.getElementById('share-received');
  aviso.textContent = recebeuAlgo
    ? '📲 Recebemos o que você compartilhou. Confira e toque em "Analisar Agora".'
    : '📲 Não conseguimos receber o que foi compartilhado. Escolha o print pela galeria ou cole o texto.';
  aviso.classList.remove('hidden');
}

function clearUploadedImage() {
  uploadedImageBase64 = null;
  document.getElementById('image-input').value = "";
  limparTarja();
  document.getElementById('image-preview-container').classList.add('hidden');
}

function fillExampleMessage() {
  clearUploadedImage();
  document.getElementById('suspect-input').value =
    "CAIXA ECONOMICA: Seu acesso sera bloqueado hoje. Clique no link http://atualiza-caixa-seguro.net e confirme sua senha e chave Pix para evitar multa.";
}

// ==========================================
// COLAR E DITAR A MENSAGEM (para quem tem dificuldade de digitar)
// ==========================================
function showInputHint(text) {
  const hint = document.getElementById('input-hint');
  hint.textContent = text;
  hint.classList.toggle('hidden', !text);
}

function appendToMessage(text) {
  const field = document.getElementById('suspect-input');
  const current = field.value.trim();
  field.value = current ? `${current}\n${text.trim()}` : text.trim();
}

async function pasteMessage() {
  showInputHint('');
  // 1) Tenta pegar uma imagem copiada (print) ou texto
  if (navigator.clipboard && navigator.clipboard.read) {
    try {
      const items = await navigator.clipboard.read();
      for (const item of items) {
        const imageType = item.types.find((t) => t.startsWith('image/'));
        if (imageType) {
          processImageFile(await item.getType(imageType));
          showInputHint('✅ Print colado. Confira a foto antes de analisar.');
          return;
        }
        if (item.types.includes('text/plain')) {
          const text = await (await item.getType('text/plain')).text();
          if (text.trim()) {
            appendToMessage(text);
            showInputHint('✅ Mensagem colada.');
            return;
          }
        }
      }
    } catch (_) {
      // Sem permissão ou sem suporte: tenta só o texto
    }
  }
  // 2) Só texto
  if (navigator.clipboard && navigator.clipboard.readText) {
    try {
      const text = await navigator.clipboard.readText();
      if (text.trim()) {
        appendToMessage(text);
        showInputHint('✅ Mensagem colada.');
        return;
      }
      showInputHint('Não há nada copiado. No WhatsApp, toque e segure a mensagem e escolha "Copiar".');
      return;
    } catch (_) {
      // continua para a orientação manual
    }
  }
  // 3) Navegador não deixou: orienta a colar manualmente
  document.getElementById('suspect-input').focus();
  showInputHint('Toque e segure dentro do campo de texto e escolha "Colar".');
}

// Print colado direto no campo de texto (teclado do celular ou Ctrl+V)
document.addEventListener('paste', (event) => {
  if (document.getElementById('screen-detective').classList.contains('hidden')) return;
  const files = event.clipboardData ? Array.from(event.clipboardData.files || []) : [];
  const image = files.find((f) => f.type.startsWith('image/'));
  if (image) {
    event.preventDefault();
    processImageFile(image);
    showInputHint('✅ Print colado. Confira a foto antes de analisar.');
  }
});

const SpeechRecognitionAPI = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;
let isDictating = false;

function setDictateButton(listening) {
  isDictating = listening;
  const btn = document.getElementById('btn-dictate');
  btn.textContent = listening ? '⏹️ Parar' : '🎤 Falar';
  btn.classList.toggle('btn-listening', listening);
  btn.setAttribute('aria-pressed', listening ? 'true' : 'false');
}

function toggleDictation() {
  if (!SpeechRecognitionAPI) return;
  if (isDictating && recognition) {
    recognition.stop();
    return;
  }
  if (!navigator.onLine) {
    showInputHint('Para falar a mensagem é preciso estar com internet.');
    return;
  }

  stopAllAudio();
  recognition = new SpeechRecognitionAPI();
  recognition.lang = 'pt-BR';
  recognition.continuous = true;
  recognition.interimResults = true;

  recognition.onstart = () => {
    setDictateButton(true);
    showInputHint('🎤 Pode falar a mensagem. Toque em "Parar" quando terminar.');
  };
  recognition.onresult = (event) => {
    let interim = '';
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const transcript = event.results[i][0].transcript;
      if (event.results[i].isFinal) {
        appendToMessage(transcript);
      } else {
        interim += transcript;
      }
    }
    showInputHint(interim ? `🎤 Ouvindo: "${interim}"` : '🎤 Pode continuar falando...');
  };
  recognition.onerror = (event) => {
    const messages = {
      'not-allowed': 'O microfone não foi liberado. Toque no cadeado ao lado do endereço do site e permita o microfone.',
      'service-not-allowed': 'O microfone não foi liberado neste celular.',
      'no-speech': 'Não ouvimos nada. Toque em "Falar" e tente de novo, perto do celular.',
      'network': 'Para falar a mensagem é preciso estar com internet.',
      'audio-capture': 'Não encontramos o microfone do celular.',
    };
    showInputHint(messages[event.error] || 'Não foi possível usar o microfone agora.');
  };
  recognition.onend = () => {
    setDictateButton(false);
    const hint = document.getElementById('input-hint');
    if (hint.textContent.startsWith('🎤')) {
      showInputHint(document.getElementById('suspect-input').value.trim()
        ? '✅ Pronto! Confira o texto e toque em "Analisar Agora".'
        : '');
    }
  };

  try {
    recognition.start();
  } catch (_) {
    setDictateButton(false);
  }
}

async function shareResult(text) {
  if (navigator.share) {
    try {
      await navigator.share({ title: 'Escudo Digital 60+', text });
      return;
    } catch (err) {
      if (err && err.name === 'AbortError') return; // a pessoa cancelou
    }
  }
  window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, '_blank', 'noopener');
}

// ==========================================
// PERGUNTAR A ALGUÉM DE CONFIANÇA
// ==========================================
let ultimoParaFamiliar = null;          // dados do último resultado, para o familiar
let voltarAoDetetiveAposContato = false; // veio do resultado para cadastrar um contato?

// Links do golpista vão "desligados" (site[.]com) para o familiar não tocar sem querer
const TLDS_COMUNS = 'com|net|org|br|xyz|info|online|site|app|top|io|me|co|cc|ly|link|club|shop|store|live|vip|biz';
const LINK_RE = new RegExp(
  `(?:https?:\\/\\/)?(?:www\\.)?((?:[a-z0-9-]+\\.)+(?:${TLDS_COMUNS}))\\b(\\/[^\\s]*)?`, 'gi');

function desligarLinks(texto) {
  return texto.replace(LINK_RE, (_inteiro, dominio, caminho) =>
    dominio.replace(/\./g, '[.]') + (caminho && caminho.length > 1 ? '/...' : ''));
}

function textoParaFamiliar(nome) {
  const r = ultimoParaFamiliar;
  const partes = [
    nome ? `Oi, ${nome}! Recebi uma mensagem e o Escudo Digital 60+ analisou.` : 'Recebi uma mensagem e o Escudo Digital 60+ analisou.',
    `Resultado: ${r.resultado}`,
    `O que fazer: ${r.acao}`,
  ];
  if (r.texto) {
    const curto = r.texto.length > 500 ? `${r.texto.slice(0, 500)}...` : r.texto;
    const desligado = desligarLinks(curto);
    partes.push('', 'A mensagem que recebi:', `"${desligado}"`);
    if (desligado !== curto) partes.push('(Os links foram desligados de propósito. Não tente abrir.)');
  } else if (r.temPrint) {
    partes.push('', 'Era um print. Vou te mandar a foto (com meus dados cobertos).');
  }
  partes.push('', 'Pode me ajudar a conferir antes de eu fazer qualquer coisa?');
  return partes.join('\n');
}

// O print com as tarjas, como arquivo, para o menu "Compartilhar" do celular
function arquivoDoPrint() {
  const url = ultimoParaFamiliar && ultimoParaFamiliar.printComTarja;
  if (!url || typeof File === 'undefined') return null;
  const [cabecalho, b64] = url.split(',');
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const tipo = (cabecalho.match(/data:([^;]+)/) || [])[1] || 'image/jpeg';
  return new File([bytes], 'print-com-tarja.jpg', { type: tipo });
}

async function mandarPrintParaFamiliar(nome) {
  const arquivo = arquivoDoPrint();
  if (!arquivo) return;
  trackEvent('resultado_compartilhado', 'print');
  try {
    await navigator.share({ files: [arquivo], text: textoParaFamiliar(nome) });
  } catch (err) { /* a pessoa fechou o menu */ }
}

function renderContatoNoResultado(alvo) {
  const box = alvo || document.getElementById('resultado-contato');
  if (!box || !ultimoParaFamiliar) return;
  const contact = getTrustedContact();
  const filhos = [];

  const titulo = document.createElement('p');
  titulo.className = 'resultado-contato-titulo';
  titulo.textContent = '👨‍👩‍👧 Na dúvida, pergunte a alguém de confiança antes de fazer qualquer coisa.';
  filhos.push(titulo);

  if (contact) {
    const waBtn = document.createElement('a');
    waBtn.className = 'btn btn-share';
    waBtn.href = whatsappLink(contact.phone, textoParaFamiliar(contact.name));
    waBtn.target = '_blank';
    waBtn.rel = 'noopener';
    waBtn.textContent = `💬 Mostrar a mensagem para ${contact.name}`;
    waBtn.addEventListener('click', () => trackEvent('resultado_compartilhado', 'contato'));
    filhos.push(waBtn);

    const arquivo = arquivoDoPrint();
    if (arquivo && navigator.canShare && navigator.canShare({ files: [arquivo] })) {
      const printBtn = document.createElement('button');
      printBtn.type = 'button';
      printBtn.className = 'btn btn-share';
      printBtn.textContent = `📷 Mandar o print para ${contact.name}`;
      printBtn.addEventListener('click', () => mandarPrintParaFamiliar(contact.name));
      filhos.push(printBtn);
    }

    const callBtn = document.createElement('a');
    callBtn.className = 'btn btn-trusted';
    callBtn.href = `tel:+${contact.phone}`;
    callBtn.dataset.ligacao = 'contato';
    callBtn.textContent = `📞 Ligar para ${contact.name}`;
    filhos.push(callBtn);
  } else {
    const cadastrar = document.createElement('button');
    cadastrar.type = 'button';
    cadastrar.className = 'btn btn-secondary';
    cadastrar.textContent = '👨‍👩‍👧 Cadastrar alguém de confiança';
    cadastrar.addEventListener('click', cadastrarContatoPeloDetetive);
    filhos.push(cadastrar);
  }

  const outra = document.createElement('button');
  outra.type = 'button';
  outra.className = contact ? 'btn btn-secondary' : 'btn btn-share';
  outra.textContent = contact ? '📲 Mandar para outra pessoa' : '📲 Mandar para um familiar';
  outra.addEventListener('click', () => {
    trackEvent('resultado_compartilhado', 'familiar');
    shareResult(`${textoParaFamiliar('')}\n\n${location.origin}${location.pathname}`);
  });
  filhos.push(outra);

  box.replaceChildren(...filhos);
}

// Leva ao formulário do contato e, depois de salvar, volta para o resultado
function cadastrarContatoPeloDetetive() {
  trackEvent('resultado_compartilhado', 'cadastrar_contato');
  voltarAoDetetiveAposContato = true;
  showScreen('screen-emergency');
  editTrustedContact();
  document.getElementById('trusted-box').scrollIntoView({ behavior: 'smooth', block: 'center' });
}

function voltarAoResultadoDoDetetive() {
  if (!voltarAoDetetiveAposContato) return false;
  voltarAoDetetiveAposContato = false;
  showScreen('screen-detective');
  renderContatoNoResultado();
  const box = document.getElementById('resultado-contato');
  if (box) {
    box.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const primeiro = box.querySelector('a, button');
    if (primeiro) primeiro.focus({ preventScroll: true });
  }
  return true;
}

// Pergunta se a análise acertou. A resposta vai só como contagem
// (ex.: "errada_baixo"), nunca com a mensagem analisada.
const RATING_REPLY = {
  certa: 'Obrigado! Sua resposta ajuda a melhorar o Escudo Digital.',
  errada_baixo: 'Obrigado por avisar! Se você acha que é golpe, confie no seu instinto: não clique em links, não faça Pix e fale com alguém de confiança antes.',
  errada_medio: 'Obrigado por avisar! Na dúvida, confira pelo canal oficial: abra o aplicativo do banco ou ligue para o número que está atrás do seu cartão.',
  errada_alto: 'Obrigado por avisar! Mesmo assim, confira pelo canal oficial: abra o aplicativo do banco ou ligue para o número que está atrás do seu cartão. Nunca use o link ou o telefone que veio na mensagem.',
};

function buildRatingBox(riskKey) {
  const wrap = document.createElement('div');
  wrap.className = 'rating-box';

  const question = document.createElement('p');
  question.className = 'rating-question';
  question.id = `rating-q-${Date.now()}`;
  question.textContent = 'A análise estava certa?';

  const buttons = document.createElement('div');
  buttons.className = 'rating-buttons';
  buttons.setAttribute('role', 'group');
  buttons.setAttribute('aria-labelledby', question.id);

  const thanks = document.createElement('p');
  thanks.className = 'rating-thanks';
  thanks.setAttribute('role', 'status');

  const options = [
    { key: 'certa', label: '👍 Sim, estava certa' },
    { key: 'errada', label: '👎 Não estava certa' },
  ];
  const btns = options.map(({ key, label }) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn-secondary';
    btn.textContent = label;
    btn.setAttribute('aria-pressed', 'false');
    btn.addEventListener('click', () => {
      // Uma resposta por análise
      btns.forEach((b) => { b.disabled = true; });
      btn.setAttribute('aria-pressed', 'true');
      trackEvent('avaliacao', `${key}_${riskKey}`);
      const reply = key === 'certa' ? RATING_REPLY.certa : RATING_REPLY[`errada_${riskKey}`];
      thanks.textContent = reply;
      if (key === 'errada') speakText(reply, null);
    });
    buttons.appendChild(btn);
    return btn;
  });

  wrap.append(question, buttons, thanks);
  return wrap;
}

const WAKING_MESSAGE = 'O servidor estava descansando e está acordando agora. Na primeira análise isso pode levar até 1 minuto. Não feche esta tela.';

async function analyzeMessage() {
  const rawText = document.getElementById('suspect-input').value.trim();
  const resultDiv = document.getElementById('detective-result');
  const analyzeBtn = document.getElementById('btn-analyze');

  if (!rawText && !uploadedImageBase64) {
    alert("Por favor, envie um print (foto) ou escreva uma mensagem antes de analisar.");
    return;
  }

  if (!navigator.onLine) {
    resultDiv.innerHTML = `
      <div class="alert-box alert-warning">
        <h3>📵 Você está sem internet</h3>
        <p class="text-strong mb-0">O Detetive precisa de internet para analisar. Enquanto isso, <strong>não clique em links</strong> e não faça Pix. Na dúvida, ligue para seu banco ou para um familiar.</p>
      </div>
    `;
    resultDiv.classList.remove('hidden');
    return;
  }

  resultDiv.innerHTML = `
    <div class="alert-box alert-warning">
      <h3>⏳ Analisando ${uploadedImageBase64 ? 'o print' : 'a mensagem'} com Inteligência Artificial...</h3>
      <p class="text-strong mb-0" id="analyze-wait-msg"></p>
    </div>
  `;
  const waitMsg = document.getElementById('analyze-wait-msg');
  waitMsg.textContent = serverAwake ? 'Aguarde alguns segundos.' : WAKING_MESSAGE;
  resultDiv.classList.remove('hidden');

  // Mensagens de espera conforme o tempo passa (evita a sensação de que travou)
  const waitTimers = [
    setTimeout(() => { if (serverAwake) waitMsg.textContent = WAKING_MESSAGE; }, 8000),
    setTimeout(() => { waitMsg.textContent = 'Quase lá... O servidor está terminando de acordar. Obrigado pela paciência!'; }, 35000),
  ];

  analyzeBtn.disabled = true;
  analyzeBtn.textContent = '⏳ Analisando...';
  // Contagem anônima: quantos prints vão com tarja (para o relatório do PET)
  if (uploadedImageBase64) trackEvent('print_tarja', quantasTarjas() ? 'com' : 'sem');

  try {
    const response = await fetch(`${API_BASE}/analisar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: rawText,
        image_base64: uploadedImageBase64,
        mime_type: uploadedImageMime
      }),
      signal: AbortSignal.timeout(90000)
    });

    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      const detail = typeof errData.detail === 'string' ? errData.detail : '';
      const err = new Error(detail || `Erro ${response.status} no servidor`);
      err.status = response.status;
      throw err;
    }

    const data = await response.json();
    serverAwake = true;

    let boxClass = "alert-success";
    let icon = "✅";
    let riskKey = "baixo";
    let riskLabel = "PARECE SEGURO";
    if (data.nivel_risco === "ALTO") {
      boxClass = "alert-danger";
      icon = "🚨";
      riskKey = "alto";
      riskLabel = "É GOLPE";
    } else if (data.nivel_risco === "MEDIO") {
      boxClass = "alert-warning";
      icon = "⚠️";
      riskKey = "medio";
      riskLabel = "CUIDADO";
    }

    // Monta o resultado com textContent: o conteúdo vindo da IA (que pode repetir
    // trechos da mensagem do golpista) nunca é interpretado como HTML.
    const box = document.createElement('div');
    box.className = `alert-box ${boxClass}`;

    const badge = document.createElement('div');
    badge.className = `risk-badge risk-badge-${riskKey}`;
    badge.textContent = `${icon} ${riskLabel}`;
    box.appendChild(badge);

    const title = document.createElement('h3');
    title.textContent = String(data.titulo_alerta || '');
    box.appendChild(title);

    const list = document.createElement('ul');
    list.className = 'checklist';
    (Array.isArray(data.sinais_alerta) ? data.sinais_alerta : []).forEach(s => {
      const li = document.createElement('li');
      li.textContent = String(s);
      list.appendChild(li);
    });
    box.appendChild(list);

    // Links conferidos pelo servidor (independente da IA)
    const links = Array.isArray(data.links_verificados) ? data.links_verificados : [];
    if (links.length) {
      const LINK_INFO = {
        oficial: { icon: '✅', label: 'Site oficial' },
        desconhecido: { icon: '⚠️', label: 'Site desconhecido' },
        encurtado: { icon: '⚠️', label: 'Link encurtado' },
        imitacao: { icon: '🚫', label: 'Site falso' },
        perigoso: { icon: '🚫', label: 'Site perigoso' },
      };
      const linksBox = document.createElement('div');
      linksBox.className = 'links-box';
      const linksTitle = document.createElement('strong');
      linksTitle.textContent = '🔗 Links que encontramos:';
      linksBox.appendChild(linksTitle);
      const linksList = document.createElement('ul');
      links.forEach((l) => {
        const info = LINK_INFO[l.situacao] || LINK_INFO.desconhecido;
        const li = document.createElement('li');
        li.className = `link-item link-${l.situacao in LINK_INFO ? l.situacao : 'desconhecido'}`;
        const head = document.createElement('span');
        head.className = 'link-head';
        head.textContent = `${info.icon} ${info.label}: `;
        const domain = document.createElement('span');
        domain.className = 'link-domain';
        domain.textContent = String(l.dominio || l.url || '');
        const expl = document.createElement('span');
        expl.className = 'link-expl';
        expl.textContent = String(l.explicacao || '');
        li.append(head, domain, expl);
        linksList.appendChild(li);
      });
      linksBox.appendChild(linksList);
      box.appendChild(linksBox);
    }

    if (data.verificacao_extra) {
      const extra = document.createElement('p');
      extra.className = 'extra-check';
      extra.textContent = '🛡️ A verificação de segurança do Escudo encontrou sinais de golpe e aumentou o nível de alerta.';
      box.appendChild(extra);
    }

    const action = document.createElement('p');
    action.className = 'text-strong';
    const actionLabel = document.createElement('strong');
    actionLabel.textContent = 'O que fazer agora: ';
    action.appendChild(actionLabel);
    action.appendChild(document.createTextNode(String(data.acao_recomendada || '')));
    box.appendChild(action);

    const audioBtn = document.createElement('button');
    audioBtn.className = 'btn btn-audio';
    audioBtn.textContent = '🔊 Ouvir explicação em voz alta';
    const speech = String(data.texto_para_audio || '');
    audioBtn.addEventListener('click', () => speakText(speech, audioBtn));
    box.appendChild(audioBtn);

    // "Pergunte a alguém de confiança": botões montados à parte, para poderem
    // ser refeitos quando a pessoa cadastra um contato e volta para cá
    ultimoParaFamiliar = {
      resultado: `${icon} ${riskLabel} — ${String(data.titulo_alerta || '')}`,
      acao: String(data.acao_recomendada || ''),
      texto: rawText,
      temPrint: !!uploadedImageBase64,
      printComTarja: uploadedImageBase64,
    };
    const contatoBox = document.createElement('div');
    contatoBox.id = 'resultado-contato';
    contatoBox.className = 'resultado-contato';
    box.appendChild(contatoBox);
    renderContatoNoResultado(contatoBox);

    box.appendChild(buildRatingBox(riskKey));

    resultDiv.replaceChildren(box);

    // Lê o resultado automaticamente se a pessoa ainda estiver nesta tela.
    // Se o navegador bloquear a leitura automática, o botão "Ouvir" continua disponível.
    if (!document.getElementById('screen-detective').classList.contains('hidden')) {
      speakText(speech, audioBtn, { auto: true });
    }
  } catch (error) {
    resultDiv.innerHTML = `
      <div class="alert-box alert-warning">
        <h3>⚠️ Sem conexão com a Inteligência Artificial</h3>
        <p class="text-strong"></p>
        <p class="tech-detail"></p>
      </div>
    `;
    const [msgP, detailP] = resultDiv.querySelectorAll('p');
    if (error.status === 429) {
      resultDiv.querySelector('h3').textContent = '⏳ Muitas análises seguidas';
      msgP.textContent = 'Aguarde um minuto e tente de novo. Enquanto isso, não clique em links da mensagem.';
    } else if (error.name === 'TimeoutError') {
      resultDiv.querySelector('h3').textContent = '⏳ O servidor demorou demais';
      msgP.textContent = 'Toque em "Analisar Agora" de novo: na segunda tentativa costuma ser rápido. Enquanto isso, não clique em links da mensagem.';
    } else {
      msgP.innerHTML = 'Não foi possível conectar ao servidor agora. Na dúvida, <strong>nunca clique em links</strong> e ligue diretamente para seu banco ou familiar.';
    }
    detailP.textContent = `Detalhe técnico: ${error.message}`;
  } finally {
    waitTimers.forEach(clearTimeout);
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = '🔎 Analisar Agora';
  }
}
