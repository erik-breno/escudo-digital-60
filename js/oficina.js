// Escudo Digital 60+ — Modo Oficina (teste antes/depois e questionário SUS)
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).
//
// O idoso entra com o CÓDIGO da oficina e um NÚMERO (do cartão entregue pelo
// mediador). Nada de nome. O teste não mostra a resposta certa durante as
// perguntas, para medir o que a pessoa já sabe. A correção é feita no servidor.
//
// As respostas entram numa fila guardada no celular e são enviadas uma a uma.
// Se a internet da oficina falhar, o app tenta de novo sozinho.

// ==========================================
// MATERIAL (dados/oficina.json) E ESTADO
// ==========================================
let oficinaMaterial = null;
let oficinaSessao = null; // { oficina, participante, fase, idx, respostas: {item: resposta} }
let susNotas = [];
let susIdx = 0;

const OFICINA_FASE_NOME = { pre: 'Teste antes da oficina', pos: 'Teste depois da oficina' };

function carregarMaterialOficina() {
  if (oficinaMaterial) return Promise.resolve(oficinaMaterial);
  return fetch('./dados/oficina.json')
    .then((res) => {
      if (!res.ok) throw new Error(`Erro ${res.status}`);
      return res.json();
    })
    .then((dados) => {
      oficinaMaterial = dados;
      return dados;
    });
}

function chaveParticipante(oficina, participante) {
  return `${oficina}#${participante}`;
}

// Progresso guardado no celular: se o app fechar, continua de onde parou
function progressoOficina(oficina, participante, fase) {
  const todos = loadState().oficinaProgresso || {};
  return todos[`${chaveParticipante(oficina, participante)}#${fase}`] || null;
}

function salvarProgressoOficina() {
  const s = oficinaSessao;
  const todos = { ...(loadState().oficinaProgresso || {}) };
  todos[`${chaveParticipante(s.oficina, s.participante)}#${s.fase}`] = { idx: s.idx, respostas: s.respostas };
  saveState({ oficinaProgresso: todos });
}

// ==========================================
// FILA DE ENVIO (aguenta wi-fi ruim)
// ==========================================
let filaEnviando = false;
let filaTimer = null;

function lerFila() {
  return Array.isArray(loadState().oficinaFila) ? loadState().oficinaFila : [];
}

function guardarFila(fila) {
  saveState({ oficinaFila: fila });
}

function enfileirar(caminho, corpo) {
  guardarFila([...lerFila(), { caminho, corpo }]);
  enviarFila();
}

async function enviarFila() {
  if (filaEnviando) return;
  filaEnviando = true;
  clearTimeout(filaTimer);
  try {
    while (lerFila().length && navigator.onLine) {
      const [item] = lerFila();
      let res;
      try {
        res = await fetch(`${API_BASE}${item.caminho}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(item.corpo),
          signal: AbortSignal.timeout(70000), // o servidor pode estar acordando
        });
      } catch (err) {
        break; // sem conexão: tenta mais tarde
      }
      if (res.ok || (res.status >= 400 && res.status < 500 && res.status !== 429)) {
        // Enviado (ou recusado de vez, ex.: código apagado): sai da fila
        guardarFila(lerFila().slice(1));
      } else {
        break; // 429 ou erro no servidor: tenta mais tarde
      }
    }
  } finally {
    filaEnviando = false;
    atualizarAvisoEnvio();
    if (lerFila().length) filaTimer = setTimeout(enviarFila, 20000);
  }
}

function atualizarAvisoEnvio() {
  const aviso = document.getElementById('oficina-envio');
  const pendentes = lerFila().length;
  aviso.classList.toggle('hidden', pendentes === 0);
  aviso.textContent = pendentes
    ? `⏳ Enviando suas respostas (${pendentes} ${pendentes === 1 ? 'falta' : 'faltam'}). Pode deixar o app aberto: ele tenta de novo sozinho.`
    : '';
}

window.addEventListener('online', enviarFila);

// ==========================================
// ENTRAR NA OFICINA
// ==========================================
function abrirOficina(codigo, participante) {
  const salvo = loadState().oficina || {};
  document.getElementById('oficina-codigo').value = codigo || salvo.codigo || '';
  document.getElementById('oficina-participante').value = participante || salvo.participante || '';
  document.getElementById('oficina-erro').classList.add('hidden');
  showScreen('screen-oficina');
}

function erroOficina(texto, campo) {
  const erro = document.getElementById('oficina-erro');
  erro.textContent = texto;
  erro.classList.remove('hidden');
  if (campo) document.getElementById(campo).focus();
}

async function entrarOficina(fase) {
  const codigo = document.getElementById('oficina-codigo').value.trim().toUpperCase();
  const numeroTexto = document.getElementById('oficina-participante').value.trim();
  const participante = Number(numeroTexto);
  document.getElementById('oficina-erro').classList.add('hidden');

  if (!/^[A-Z0-9][A-Z0-9-]{2,19}$/.test(codigo)) {
    erroOficina('Escreva o código da oficina igual ao do cartão.', 'oficina-codigo');
    return;
  }
  if (!/^\d{1,3}$/.test(numeroTexto) || participante < 1) {
    erroOficina('Escreva o seu número, de 1 a 999, igual ao do cartão.', 'oficina-participante');
    return;
  }
  if (!navigator.onLine) {
    erroOficina('Para começar o teste é preciso internet. Peça ajuda ao professor.');
    return;
  }

  const botao = document.getElementById(fase === 'pre' ? 'btn-teste-pre' : 'btn-teste-pos');
  const textoOriginal = botao.textContent;
  botao.disabled = true;
  botao.textContent = serverAwake ? '⏳ Conferindo...' : '⏳ Conectando (pode levar 1 minuto)...';

  try {
    const res = await fetch(`${API_BASE}/oficina/entrar`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ oficina: codigo }),
      signal: AbortSignal.timeout(70000),
    });
    serverAwake = true;
    if (res.status === 404) {
      erroOficina('Código de oficina não encontrado. Confira o cartão com o professor.', 'oficina-codigo');
      return;
    }
    if (res.status === 429) {
      erroOficina('Muitas tentativas seguidas. Espere um minuto e tente de novo.');
      return;
    }
    if (!res.ok) throw new Error(`Erro ${res.status}`);
    await carregarMaterialOficina();
  } catch (err) {
    erroOficina('Não foi possível conectar agora. Confira a internet e toque de novo.');
    return;
  } finally {
    botao.disabled = false;
    botao.textContent = textoOriginal;
  }

  saveState({ oficina: { codigo, participante } });
  // Consentimento: o termo assinado é o registro oficial; aqui só confirmamos
  // antes de mandar qualquer resposta (uma vez por pessoa neste celular)
  if (!aceitouParticipar(codigo, participante)) {
    pedirConsentimento({ codigo, participante, fase });
    return;
  }
  comecarTeste(codigo, participante, fase);
}

// ==========================================
// CONSENTIMENTO (antes do primeiro teste)
// ==========================================
let consentimentoPendente = null;

function aceitouParticipar(codigo, participante) {
  return !!(loadState().oficinaAceite || {})[chaveParticipante(codigo, participante)];
}

function pedirConsentimento(pedido) {
  consentimentoPendente = pedido;
  showScreen('screen-consentimento');
}

function textoConsentimento() {
  return 'Antes do teste. As respostas do teste e do questionário entram numa pesquisa da UFOPA, só com o seu número, '
    + 'sem o seu nome. A equipe leu para você o termo de participação, e você aceitou participar? '
    + 'Participar é livre. Se não quiser, você faz a oficina do mesmo jeito, sem o teste.';
}

function falarConsentimento(btn) {
  speakText(textoConsentimento(), btn);
}

function aceitarParticipacao() {
  const p = consentimentoPendente;
  if (!p) return goHome();
  consentimentoPendente = null;
  const aceites = loadState().oficinaAceite || {};
  aceites[chaveParticipante(p.codigo, p.participante)] = true;
  saveState({ oficinaAceite: aceites });
  comecarTeste(p.codigo, p.participante, p.fase);
}

function recusarParticipacao() {
  consentimentoPendente = null;
  document.getElementById('oficina-fim-titulo').textContent = '👍 Tudo bem!';
  document.getElementById('oficina-fim-texto').textContent = 'Você continua na oficina normalmente, sem o teste. '
    + 'Nenhuma resposta foi enviada. Se mudar de ideia, fale com a equipe.';
  document.getElementById('oficina-placar').classList.add('hidden');
  document.getElementById('btn-ir-sus').classList.add('hidden');
  document.getElementById('oficina-envio').classList.add('hidden');
  showScreen('screen-oficina-fim');
}

function comecarTeste(codigo, participante, fase) {
  const total = oficinaMaterial.teste.length;
  const salvo = progressoOficina(codigo, participante, fase);
  document.getElementById('teste-aviso').classList.add('hidden');
  oficinaSessao = {
    oficina: codigo,
    participante,
    fase,
    idx: salvo ? salvo.idx : 0,
    respostas: salvo ? salvo.respostas : {},
  };

  if (oficinaSessao.idx >= total) {
    mostrarFimTeste({ jaFeito: true });
    return;
  }
  mostrarItemTeste();
}

// ==========================================
// TESTE
// ==========================================
function itemAtual() {
  return oficinaMaterial.teste[oficinaSessao.idx];
}

function mostrarItemTeste() {
  const total = oficinaMaterial.teste.length;
  const i = oficinaSessao.idx;
  const item = itemAtual();

  document.getElementById('teste-progresso').textContent = `Pergunta ${i + 1} de ${total}`;
  document.getElementById('teste-fase').textContent = OFICINA_FASE_NOME[oficinaSessao.fase];
  document.getElementById('teste-barra').style.width = `${Math.round(((i + 1) / total) * 100)}%`;
  document.getElementById('teste-detalhe').textContent = `${item.canal} • ${item.detalhe}`;
  // Número de telefone vira 📱; nome vira a primeira letra (como no WhatsApp)
  const letra = item.remetente.match(/^[^+\d(]*?([A-Za-zÀ-ú])/);
  document.getElementById('teste-avatar').textContent = letra ? letra[1].toUpperCase() : '📱';
  document.getElementById('teste-remetente').textContent = item.remetente;
  document.getElementById('teste-canal').textContent = item.canal;
  // Se a mensagem tem link, ele aparece sublinhado. Tocar nele conta como
  // resposta "link" (mede quantos tocariam no link falso).
  mostrarMensagemComLinks(document.getElementById('teste-mensagem'), item.mensagem,
    item.link ? [item.link] : [], () => responderTeste('link'));

  showScreen('screen-teste');
  preloadSpeech(textoFalaItem(item));
}

function textoFalaItem(item) {
  return `Mensagem de ${item.remetente}, pelo ${item.canal}. ${item.detalhe}. A mensagem diz: ${item.mensagem}. Essa mensagem é golpe?`;
}

function falarItemTeste(btn) {
  speakText(textoFalaItem(itemAtual()), btn);
}

function responderTeste(resposta) {
  const s = oficinaSessao;
  if (!s || !oficinaMaterial) return;
  // Aviso neutro (sem dizer se acertou): o teste não mostra a resposta certa
  const aviso = document.getElementById('teste-aviso');
  aviso.textContent = resposta === 'link'
    ? '👉 Você tocou no link. Sua resposta foi guardada. Veja a próxima mensagem.'
    : '';
  aviso.classList.toggle('hidden', resposta !== 'link');
  const item = itemAtual();
  if (!(item.id in s.respostas)) {
    s.respostas[item.id] = resposta;
    enfileirar('/oficina/resposta', {
      oficina: s.oficina,
      participante: s.participante,
      fase: s.fase,
      item: item.id,
      resposta,
    });
  }
  s.idx += 1;
  salvarProgressoOficina();

  if (s.idx >= oficinaMaterial.teste.length) {
    mostrarFimTeste({});
  } else {
    mostrarItemTeste();
  }
}

function acertosDaSessao(respostas) {
  return oficinaMaterial.teste.filter((item) => {
    const r = respostas[item.id];
    return (r === 'golpe' || r === 'seguro') && (r === 'golpe') === item.golpe;
  }).length;
}

function mostrarFimTeste({ jaFeito }) {
  const s = oficinaSessao;
  const total = oficinaMaterial.teste.length;
  const titulo = document.getElementById('oficina-fim-titulo');
  const texto = document.getElementById('oficina-fim-texto');
  const placar = document.getElementById('oficina-placar');
  const botaoSus = document.getElementById('btn-ir-sus');

  placar.classList.add('hidden');
  botaoSus.classList.add('hidden');

  if (s.fase === 'pre') {
    titulo.textContent = jaFeito ? '✅ Você já fez este teste' : '✅ Teste concluído!';
    texto.textContent = 'Obrigado! Agora é hora de aprender. Siga as orientações do professor. No fim da oficina, você vai fazer o teste de novo.';
  } else {
    const acertos = acertosDaSessao(s.respostas);
    const pre = progressoOficina(s.oficina, s.participante, 'pre');
    titulo.textContent = jaFeito ? '✅ Você já fez este teste' : '🎉 Teste concluído!';
    texto.textContent = 'Obrigado por participar da oficina!';
    document.getElementById('oficina-placar-numero').textContent = `Você acertou ${acertos} de ${total}`;
    let comparacao = '';
    if (pre && pre.idx >= total) {
      const acertosPre = acertosDaSessao(pre.respostas);
      comparacao = acertos > acertosPre
        ? `Antes da oficina foram ${acertosPre}. Você melhorou! 👏`
        : `Antes da oficina foram ${acertosPre}.`;
    }
    document.getElementById('oficina-placar-texto').textContent = comparacao;
    placar.classList.remove('hidden');
    const susFeito = (loadState().susFeito || {})[chaveParticipante(s.oficina, s.participante)];
    botaoSus.classList.toggle('hidden', !!susFeito);
  }

  atualizarAvisoEnvio();
  showScreen('screen-oficina-fim');
}

// ==========================================
// QUESTIONÁRIO SUS (uma pergunta por tela)
// ==========================================
function iniciarSus() {
  susNotas = [];
  susIdx = 0;
  mostrarPerguntaSus();
}

function mostrarPerguntaSus() {
  const perguntas = oficinaMaterial.sus;
  document.getElementById('sus-progresso').textContent = `Pergunta ${susIdx + 1} de ${perguntas.length}`;
  document.getElementById('sus-barra').style.width = `${Math.round(((susIdx + 1) / perguntas.length) * 100)}%`;
  document.getElementById('sus-pergunta').textContent = perguntas[susIdx];
  document.getElementById('btn-sus-voltar').classList.toggle('hidden', susIdx === 0);
  showScreen('screen-sus');
  preloadSpeech(perguntas[susIdx]);
}

function falarPerguntaSus(btn) {
  speakText(`${oficinaMaterial.sus[susIdx]}. Você concorda ou discorda?`, btn);
}

function voltarSus() {
  if (susIdx > 0) {
    susIdx -= 1;
    mostrarPerguntaSus();
  }
}

function responderSus(nota) {
  susNotas[susIdx] = nota;
  susIdx += 1;
  if (susIdx < oficinaMaterial.sus.length) {
    mostrarPerguntaSus();
    return;
  }

  const s = oficinaSessao;
  enfileirar('/oficina/sus', { oficina: s.oficina, participante: s.participante, respostas: susNotas.slice() });
  saveState({ susFeito: { ...(loadState().susFeito || {}), [chaveParticipante(s.oficina, s.participante)]: true } });

  document.getElementById('oficina-fim-titulo').textContent = '💙 Muito obrigado!';
  document.getElementById('oficina-fim-texto').textContent = 'Suas respostas vão ajudar a melhorar o Escudo Digital para outras pessoas.';
  document.getElementById('oficina-placar').classList.add('hidden');
  document.getElementById('btn-ir-sus').classList.add('hidden');
  atualizarAvisoEnvio();
  showScreen('screen-oficina-fim');
}

// ==========================================
// INÍCIO: link com ?oficina=CODIGO (QR code da oficina) e envio pendente.
// O QR do cartão de cada participante também traz &participante=NÚMERO.
// ==========================================
window.addEventListener('DOMContentLoaded', () => {
  const params = new URLSearchParams(location.search);
  const codigo = params.get('oficina');
  if (codigo) {
    const numero = (params.get('participante') || '').trim();
    abrirOficina(codigo.trim().toUpperCase().slice(0, 20), /^\d{1,3}$/.test(numero) ? numero : '');
  }
  if (lerFila().length) enviarFila();
});
