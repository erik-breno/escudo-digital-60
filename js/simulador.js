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
  const revisarBtn = document.getElementById('btn-revisar-home');
  if (!scenarios.length) { // cenários ainda carregando
    desc.textContent = 'Pratique com exemplos reais do WhatsApp, SMS e ligações';
    restartBtn.classList.add('hidden');
    revisarBtn.classList.add('hidden');
    return;
  }
  const errados = cenariosErrados().length;
  revisarBtn.textContent = `🎯 Treinar só os que errei (${errados})`;
  revisarBtn.classList.toggle('hidden', errados === 0);
  if (idx > 0) {
    desc.textContent = `Continuar do cenário ${idx + 1} de ${scenarios.length}`;
    restartBtn.classList.remove('hidden');
  } else {
    desc.textContent = `Pratique com ${scenarios.length} exemplos reais do WhatsApp, SMS e ligações`;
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

// ==========================================
// "TREINAR SÓ OS QUE ERREI" (revisão)
// ==========================================
// Os cenários errados ficam guardados pelo "id" (sobrevivem a novas rodadas).
// Acertou depois, sai da lista. A revisão não mexe no treino normal: nem no
// ponto onde a pessoa parou, nem no placar da rodada.
// Também serve para um cenário avulso (ex.: o exemplo do "Golpe da semana"),
// com avulso: true: sem placar no fim.
let revisao = null; // { fila: [índices], pos, acertos, avulso?, rotulo? }

function cenariosErrados() {
  const errados = loadState().errados || {};
  return scenarios.map((sc, i) => (sc.id && errados[sc.id] ? i : -1)).filter((i) => i >= 0);
}

function marcarErro(scenario, errou) {
  if (!scenario.id) return;
  const errados = { ...(loadState().errados || {}) };
  if (errou) errados[scenario.id] = true;
  else delete errados[scenario.id];
  saveState({ errados });
}

async function iniciarRevisao() {
  try {
    await loadScenarios();
  } catch (err) {
    alert('Não foi possível abrir o treino agora. Confira a internet e toque de novo.');
    return;
  }
  const fila = cenariosErrados();
  if (!fila.length) {
    goHome();
    return;
  }
  revisao = { fila, pos: 0, acertos: 0 };
  trackEvent('simulador_revisao', 'iniciada');
  mostrarCenario(fila[0]);
}

// Um cenário só, fora da ordem do treino (não muda o progresso nem o placar)
function iniciarCenarioAvulso(idx, rotulo) {
  revisao = { fila: [idx], pos: 0, acertos: 0, avulso: true, rotulo };
  mostrarCenario(idx);
}

function startSimulator(idx) {
  revisao = null;
  // Começar do cenário 1 inicia uma nova rodada: zera o placar
  saveState(idx === 0 ? { scenarioIdx: 0, answers: {} } : { scenarioIdx: idx });
  mostrarCenario(idx);
}

function mostrarCenario(idx) {
  currentScenarioIdx = idx;
  const sc = scenarios[idx];

  const [atual, total] = revisao
    ? [revisao.pos + 1, revisao.fila.length]
    : [idx + 1, scenarios.length];
  let progresso = `Cenário ${atual} de ${total}`;
  if (revisao) progresso = revisao.avulso ? 'Exemplo para treinar' : `Revisão ${atual} de ${total}`;
  document.getElementById('sim-progress').innerText = progresso;
  document.getElementById('sim-modo').textContent = revisao
    ? (revisao.rotulo || '🎯 Os que você errou')
    : 'Treino Prático';
  document.getElementById('sim-progress-bar').style.width = `${Math.round((atual / total) * 100)}%`;

  // Golpes do mapeamento regional ganham a etiqueta "Golpe comum no Pará"
  const regiao = document.getElementById('sim-regiao');
  regiao.textContent = sc.regiao ? `📍 Golpe comum no ${sc.regiao}` : '';
  regiao.classList.toggle('hidden', !sc.regiao);
  document.getElementById('sim-title').innerText = sc.title;
  document.getElementById('sim-context').innerText = sc.context;
  document.getElementById('sim-avatar').innerText = sc.avatar;
  document.getElementById('sim-sender').innerText = sc.sender;
  document.getElementById('sim-subsender').innerText = sc.subsender;
  mostrarModoLigacao(!!sc.ligacao);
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

// Cenário de ligação: tela de chamada com o botão "Atender" e a fala escrita
// (para quem não ouve bem ou está sem som)
function mostrarModoLigacao(ligacao) {
  const phone = document.getElementById('sim-phone');
  phone.classList.toggle('phone-sim-ligacao', ligacao);
  phone.setAttribute('aria-label', ligacao ? 'Simulação de ligação no celular' : 'Simulação de mensagem no celular');
  document.getElementById('sim-ligacao').classList.toggle('hidden', !ligacao);
  document.getElementById('sim-hora').classList.toggle('hidden', ligacao);
  const audioBtn = document.getElementById('sim-audio-btn');
  audioBtn.textContent = ligacao ? '🔊 Ouvir a explicação desta tela' : '🔊 Ouvir esta mensagem em voz alta';
  delete audioBtn.dataset.originalText; // o botão de voz volta ao texto certo depois de falar
  const atender = document.getElementById('btn-atender');
  atender.textContent = '📞 Atender e ouvir a ligação';
  delete atender.dataset.originalText;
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

  // Lista dos que errou: entra se errou, sai se acertou
  marcarErro(scenario, !option.isSafe);
  trackEvent('simulador_resposta', option.isSafe ? 'certa' : 'errada');

  let isLast;
  let scoreSpeech = '';
  if (revisao) {
    if (option.isSafe) revisao.acertos += 1;
    isLast = revisao.pos + 1 >= revisao.fila.length;
    if (isLast && !revisao.avulso) scoreSpeech = mostrarFimDaRevisao();
  } else {
    // Guarda a resposta deste cenário para o placar final
    const answers = { ...(loadState().answers || {}), [currentScenarioIdx]: !!option.isSafe };
    // Respondeu: da próxima vez continua no cenário seguinte (ou recomeça ao terminar todos)
    const nextIdx = currentScenarioIdx + 1;
    isLast = nextIdx >= scenarios.length;
    saveState({ scenarioIdx: isLast ? 0 : nextIdx, answers });
    if (isLast) {
      trackEvent('simulador_concluido');
      saveState({ treinoConcluido: true });
      scoreSpeech = mostrarFimDoTreino(answers);
    }
  }

  // Exemplo avulso: no fim, só o "Voltar ao Início" (sem placar nem "Treinar de novo")
  const comPlacar = isLast && !(revisao && revisao.avulso);
  document.getElementById('btn-next-scenario').classList.toggle('hidden', isLast);
  document.getElementById('btn-restart-training').classList.toggle('hidden', !comPlacar);
  document.getElementById('score-box').classList.toggle('hidden', !comPlacar);

  lastFeedbackSpeech = `${option.resultTitle}. ${option.resultSummary}.${seloSpeech} Sinais de alerta: ${scenario.tips.join(". ")}.${scoreSpeech}`;
  showScreen('screen-feedback');
}

// Botões do fim (treino ou revisão): revisar os errados e certificado
function atualizarBotoesDoFim() {
  const errados = cenariosErrados().length;
  const revisar = document.getElementById('btn-revisar-fim');
  revisar.textContent = `🎯 Treinar só os que errei (${errados})`;
  revisar.classList.toggle('hidden', errados === 0);
  document.getElementById('btn-certificado-fim').classList.toggle('hidden', !loadState().treinoConcluido);
}

function mostrarFimDaRevisao() {
  const { acertos } = revisao;
  const total = revisao.fila.length;
  const faltam = cenariosErrados().length;
  const message = faltam === 0
    ? 'Muito bem! Agora você acertou todos os que tinha errado.'
    : `Ainda ${faltam === 1 ? 'falta 1 cenário' : `faltam ${faltam} cenários`}. Leia as dicas com calma e tente de novo: cada vez fica mais fácil.`;
  document.getElementById('score-titulo').textContent = '🎯 Fim da revisão!';
  document.getElementById('score-number').textContent = `Você acertou ${acertos} de ${total}`;
  document.getElementById('score-message').textContent = message;
  document.getElementById('score-nivel').textContent = '';
  atualizarBotoesDoFim();
  trackEvent('simulador_revisao', 'concluida');
  return ` Fim da revisão. Você acertou ${acertos} de ${total}. ${message}`;
}

function mostrarFimDoTreino(answers) {
  document.getElementById('score-titulo').textContent = '🏁 Fim do treino!';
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
  atualizarBotoesDoFim();
  const errados = cenariosErrados().length;
  const revisar = errados ? ` Você pode treinar de novo só os ${errados === 1 ? 'que errou' : `${errados} que errou`}.` : '';
  return ` Fim do treino. Você acertou ${correct} de ${total}. ${message} Seu nível é ${nivel.nivel.nome}.${revisar} Você já pode gerar seu certificado.`;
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
  if (revisao) {
    revisao.pos += 1;
    if (revisao.pos < revisao.fila.length) mostrarCenario(revisao.fila[revisao.pos]);
    else goHome();
    return;
  }
  if (currentScenarioIdx + 1 < scenarios.length) {
    startSimulator(currentScenarioIdx + 1);
  } else {
    goHome();
  }
}
