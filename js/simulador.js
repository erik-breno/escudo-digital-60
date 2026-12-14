// Escudo Digital 60+ — simulador de golpes
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// ==========================================
// 4. LÓGICA DO SIMULADOR
// ==========================================
function getSavedScenarioIdx() {
  const idx = Number(loadState().scenarioIdx);
  return Number.isInteger(idx) && idx >= 0 && idx < scenarios.length ? idx : 0;
}

function updateSimulatorHomeButton() {
  const idx = getSavedScenarioIdx();
  const desc = document.getElementById('sim-home-desc');
  const restartBtn = document.getElementById('btn-restart-sim');
  if (!scenarios.length) { // cenários ainda carregando
    desc.textContent = 'Pratique com exemplos reais do WhatsApp e SMS';
    restartBtn.classList.add('hidden');
    return;
  }
  if (idx > 0) {
    desc.textContent = `Continuar do cenário ${idx + 1} de ${scenarios.length}`;
    restartBtn.classList.remove('hidden');
  } else {
    desc.textContent = `Pratique com ${scenarios.length} exemplos reais do WhatsApp e SMS`;
    restartBtn.classList.add('hidden');
  }
  atualizarBotaoConquistas();
}

async function resumeSimulator() {
  try {
    await loadScenarios();
  } catch (err) {
    alert('Não foi possível abrir o treino agora. Confira a internet e toque de novo.');
    return;
  }
  startSimulator(getSavedScenarioIdx());
}

function startSimulator(idx) {
  currentScenarioIdx = idx;
  // Começar do cenário 1 inicia uma nova rodada: zera o placar
  saveState(idx === 0 ? { scenarioIdx: 0, answers: {} } : { scenarioIdx: idx });
  const sc = scenarios[idx];

  document.getElementById('sim-progress').innerText = `Cenário ${idx + 1} de ${scenarios.length}`;
  const percent = Math.round(((idx + 1) / scenarios.length) * 100);
  document.getElementById('sim-progress-bar').style.width = `${percent}%`;

  // Golpes do mapeamento regional ganham a etiqueta "Golpe comum no Pará"
  const regiao = document.getElementById('sim-regiao');
  regiao.textContent = sc.regiao ? `📍 Golpe comum no ${sc.regiao}` : '';
  regiao.classList.toggle('hidden', !sc.regiao);
  document.getElementById('sim-title').innerText = sc.title;
  document.getElementById('sim-context').innerText = sc.context;
  document.getElementById('sim-avatar').innerText = sc.avatar;
  document.getElementById('sim-sender').innerText = sc.sender;
  document.getElementById('sim-subsender').innerText = sc.subsender;
  // Link do golpe aparece sublinhado: tocar nele é como cair no golpe
  mostrarMensagemComLinks(document.getElementById('sim-message'), sc.message,
    linksDaMensagem(sc.message), () => handleLinkTap(sc));

  const optionsContainer = document.getElementById('sim-options');
  optionsContainer.innerHTML = "";

  sc.options.forEach((opt) => {
    const btn = document.createElement('button');
    btn.className = "btn btn-option";
    btn.innerText = "👉 " + opt.text;
    btn.onclick = () => handleOptionChoice(opt, sc);
    optionsContainer.appendChild(btn);
  });

  showScreen('screen-sim');
}

// A pessoa tocou no link falso da mensagem (mede a "taxa de cliques" do plano)
function handleLinkTap(scenario) {
  trackEvent('simulador_link', 'tocou');
  handleOptionChoice({
    isSafe: false,
    resultTitle: '⚠️ Você tocou no link do golpe!',
    resultSummary: scenario.linkDica
      || 'Esse link levaria a um site falso, feito para roubar seus dados ou seu dinheiro. Nunca toque em links de mensagens inesperadas.',
  }, scenario, { tocouLink: true });
}

function handleOptionChoice(option, scenario, { tocouLink = false } = {}) {
  if (!tocouLink && linksDaMensagem(scenario.message).length) {
    trackEvent('simulador_link', 'nao_tocou');
  }
  const box = document.getElementById('feedback-box');
  box.className = "alert-box " + (option.isSafe ? "alert-success" : "alert-danger");

  document.getElementById('feedback-heading').innerText = option.resultTitle;
  document.getElementById('feedback-summary').innerText = option.resultSummary;

  const tipsList = document.getElementById('feedback-tips');
  tipsList.innerHTML = "";
  scenario.tips.forEach(tip => {
    const li = document.createElement('li');
    li.innerText = tip;
    tipsList.appendChild(li);
  });

  renderHighlightedMessage(scenario);

  // Acertou: ganha o selo deste tipo de golpe (fica guardado no celular)
  const conquista = option.isSafe ? ganharSelo(scenario) : null;
  const seloSpeech = mostrarNovoSelo(conquista);

  // Guarda a resposta deste cenário para o placar final
  const answers = { ...(loadState().answers || {}), [currentScenarioIdx]: !!option.isSafe };

  // Respondeu: da próxima vez continua no cenário seguinte (ou recomeça ao terminar todos)
  const nextIdx = currentScenarioIdx + 1;
  const isLast = nextIdx >= scenarios.length;
  saveState({ scenarioIdx: isLast ? 0 : nextIdx, answers });
  trackEvent('simulador_resposta', option.isSafe ? 'certa' : 'errada');
  if (isLast) {
    trackEvent('simulador_concluido');
    saveState({ treinoConcluido: true });
  }

  document.getElementById('btn-next-scenario').classList.toggle('hidden', isLast);
  document.getElementById('btn-restart-training').classList.toggle('hidden', !isLast);
  const scoreBox = document.getElementById('score-box');
  scoreBox.classList.toggle('hidden', !isLast);
  let scoreSpeech = '';
  if (isLast) {
    const correct = Object.values(answers).filter(Boolean).length;
    const total = scenarios.length;
    let message;
    if (correct === total) {
      message = 'Parabéns! Você acertou todos. Você está pronto para se proteger e pode ensinar sua família!';
    } else if (correct >= total * 0.7) {
      message = 'Muito bem! Você está atento aos golpes. Revise os cenários que errou para ficar ainda mais seguro.';
    } else {
      message = 'Bom começo! Os golpistas são espertos. Treine de novo: cada vez você vai reconhecer mais sinais.';
    }
    document.getElementById('score-number').textContent = `Você acertou ${correct} de ${total}`;
    document.getElementById('score-message').textContent = message;
    const nivel = resumoNivel();
    document.getElementById('score-nivel').textContent =
      `Seu nível: ${nivel.nivel.emoji} ${nivel.nivel.nome} (${nivel.ganhos} de ${nivel.total} selos)`;
    scoreSpeech = ` Fim do treino. Você acertou ${correct} de ${total}. ${message} Seu nível é ${nivel.nivel.nome}. Você já pode gerar seu certificado.`;
  }

  lastFeedbackSpeech = `${option.resultTitle}. ${option.resultSummary}.${seloSpeech} Sinais de alerta: ${scenario.tips.join(". ")}.${scoreSpeech}`;
  showScreen('screen-feedback');
}

// Mostra a mensagem do cenário com os trechos de golpe marcados em amarelo.
// Montado com nós de texto (sem innerHTML).
function renderHighlightedMessage(scenario) {
  const box = document.getElementById('feedback-signals');
  const target = document.getElementById('feedback-signals-text');
  const highlights = (scenario.highlights || []).filter(Boolean);
  if (!highlights.length) {
    box.classList.add('hidden');
    return;
  }
  const escaped = highlights
    .slice()
    .sort((a, b) => b.length - a.length)
    .map(h => h.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
  const regex = new RegExp(`(${escaped.join('|')})`, 'g');
  const nodes = scenario.message.split(regex).filter(part => part !== '').map(part => {
    if (highlights.includes(part)) {
      const mark = document.createElement('mark');
      mark.className = 'signal';
      mark.textContent = part;
      return mark;
    }
    return document.createTextNode(part);
  });
  target.replaceChildren(...nodes);
  box.classList.remove('hidden');
}

function nextScenario() {
  if (currentScenarioIdx + 1 < scenarios.length) {
    startSimulator(currentScenarioIdx + 1);
  } else {
    goHome();
  }
}
