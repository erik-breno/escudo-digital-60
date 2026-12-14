// Escudo Digital 60+ — conquistas do simulador: selos, níveis e certificado
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).
//
// Cada cenário de dados/cenarios.json tem um "selo" (emoji + nome). Acertou o
// cenário, ganha o selo. Os selos ficam guardados só neste celular, sem nome e
// sem envio para o servidor. O nome do certificado também fica só aqui.

// ==========================================
// SELOS E NÍVEIS
// ==========================================
// Níveis proporcionais ao número de cenários: com 9 cenários, 3, 6 e 9 selos;
// com 14, 5, 10 e 14. Assim continuam justos quando entram cenários novos.
const NIVEIS = [
  { nome: 'Iniciante', emoji: '🌱', fracao: 0 },
  { nome: 'Atento', emoji: '👀', fracao: 1 / 3 },
  { nome: 'Protetor', emoji: '🛡️', fracao: 2 / 3 },
  { nome: 'Guardião Digital', emoji: '🏆', fracao: 1 }, // todos os selos
];

function minimoDoNivel(nivel, total) {
  return Math.ceil(nivel.fracao * total - 1e-9);
}

// Só conta selos de cenários que ainda existem no arquivo
function selosGanhos() {
  const salvos = loadState().selos || {};
  return scenarios.filter((sc) => sc.id && salvos[sc.id]);
}

function nivelPara(ganhos, total) {
  if (!total) return NIVEIS[0];
  return NIVEIS.filter((n) => ganhos >= minimoDoNivel(n, total)).pop();
}

function resumoNivel() {
  const total = scenarios.length;
  const ganhos = selosGanhos().length;
  const nivel = nivelPara(ganhos, total);
  const idx = NIVEIS.indexOf(nivel);
  const proximo = idx < NIVEIS.length - 1 ? NIVEIS[idx + 1] : null;
  return {
    total,
    ganhos,
    nivel,
    proximo,
    faltam: proximo ? Math.max(minimoDoNivel(proximo, total) - ganhos, 0) : 0,
  };
}

// Devolve { selo, subiuNivel } se o selo é novo; null se já tinha
function ganharSelo(scenario) {
  if (!scenario.id || !scenario.selo) return null;
  const salvos = loadState().selos || {};
  if (salvos[scenario.id]) return null;
  const antes = resumoNivel().nivel;
  saveState({ selos: { ...salvos, [scenario.id]: true } });
  const depois = resumoNivel().nivel;
  return { selo: scenario.selo, subiuNivel: depois !== antes ? depois : null };
}

// Aviso "Novo selo" na tela de resultado. Devolve o texto para a voz.
function mostrarNovoSelo(conquista) {
  const caixa = document.getElementById('novo-selo');
  if (!conquista) {
    caixa.classList.add('hidden');
    caixa.replaceChildren();
    return '';
  }
  const { selo, subiuNivel } = conquista;
  const emoji = document.createElement('span');
  emoji.className = 'novo-selo-emoji';
  emoji.setAttribute('aria-hidden', 'true');
  emoji.textContent = selo.emoji;
  const texto = document.createElement('span');
  const titulo = document.createElement('strong');
  titulo.textContent = `🎉 Novo selo: ${selo.nome}!`;
  texto.append(titulo);
  if (subiuNivel) {
    texto.append(document.createElement('br'),
      `Você subiu para o nível ${subiuNivel.emoji} ${subiuNivel.nome}.`);
  }
  caixa.replaceChildren(emoji, texto);
  caixa.classList.remove('hidden');
  return ` Você ganhou o selo ${selo.nome}.${subiuNivel ? ` Você subiu para o nível ${subiuNivel.nome}.` : ''}`;
}

function atualizarBotaoConquistas() {
  const botao = document.getElementById('btn-conquistas');
  if (!scenarios.length) {
    botao.textContent = '🏅 Minhas conquistas';
    return;
  }
  const { ganhos, total, nivel } = resumoNivel();
  botao.textContent = `🏅 Minhas conquistas: ${nivel.emoji} ${nivel.nome} (${ganhos} de ${total} selos)`;
}

// ==========================================
// TELA "MINHAS CONQUISTAS"
// ==========================================
let conquistasSpeech = '';

async function abrirConquistas() {
  try {
    await loadScenarios();
  } catch (err) {
    alert('Não foi possível abrir as conquistas agora. Confira a internet e toque de novo.');
    return;
  }
  const r = resumoNivel();
  const salvos = loadState().selos || {};

  document.getElementById('nivel-emoji').textContent = r.nivel.emoji;
  document.getElementById('nivel-nome').textContent = r.nivel.nome;
  document.getElementById('nivel-contagem').textContent = `${r.ganhos} de ${r.total} selos`;
  document.getElementById('nivel-barra').style.width = `${r.total ? Math.round((r.ganhos / r.total) * 100) : 0}%`;
  const proximoTexto = r.proximo
    ? `Faltam ${r.faltam} ${r.faltam === 1 ? 'selo' : 'selos'} para o nível ${r.proximo.emoji} ${r.proximo.nome}.`
    : 'Você conquistou todos os selos. Parabéns!';
  document.getElementById('nivel-proximo').textContent = proximoTexto;

  const grade = document.getElementById('selos-grade');
  grade.replaceChildren(...scenarios.map((sc) => {
    const ganho = !!salvos[sc.id];
    const li = document.createElement('li');
    li.className = `selo ${ganho ? 'selo-ganho' : 'selo-falta'}`;
    const emoji = document.createElement('span');
    emoji.className = 'selo-emoji';
    emoji.setAttribute('aria-hidden', 'true');
    emoji.textContent = sc.selo ? sc.selo.emoji : '🏅';
    const nome = document.createElement('span');
    nome.className = 'selo-nome';
    nome.textContent = sc.selo ? sc.selo.nome : sc.title;
    const estado = document.createElement('span');
    estado.className = 'selo-estado';
    estado.textContent = ganho ? '✅ Conquistado' : '🔒 Ainda não';
    li.append(emoji, nome, estado);
    return li;
  }));

  const concluiu = !!loadState().treinoConcluido;
  document.getElementById('btn-abrir-certificado').classList.toggle('hidden', !concluiu);
  document.getElementById('certificado-dica').classList.toggle('hidden', concluiu);

  const nomesGanhos = selosGanhos().map((sc) => sc.selo.nome);
  conquistasSpeech = `Seu nível é ${r.nivel.nome}. Você tem ${r.ganhos} de ${r.total} selos. ${proximoTexto}`
    + (nomesGanhos.length ? ` Seus selos: ${nomesGanhos.join(', ')}.` : ' Acerte os cenários do simulador para ganhar selos.');
  showScreen('screen-conquistas');
  preloadSpeech(conquistasSpeech);
}

function falarConquistas(btn) {
  speakText(conquistasSpeech, btn);
}

// ==========================================
// CERTIFICADO (imagem feita no próprio celular)
// ==========================================
let certificadoUrl = null;
let certificadoArquivo = null;

function abrirCertificado() {
  if (!loadState().treinoConcluido) {
    abrirConquistas();
    return;
  }
  document.getElementById('cert-nome').value = loadState().certNome || '';
  document.getElementById('cert-resultado').classList.add('hidden');
  showScreen('screen-certificado');
}

function limparNome(texto) {
  return texto.replace(/\s+/g, ' ').trim().slice(0, 40);
}

// Diminui a letra até o texto caber na largura
function fonteQueCabe(ctx, texto, peso, tamanho, largura) {
  let t = tamanho;
  do {
    ctx.font = `${peso} ${t}px 'Plus Jakarta Sans', 'Segoe UI', Roboto, sans-serif`;
    t -= 2;
  } while (ctx.measureText(texto).width > largura && t > 12);
}

function desenharCertificado(nome) {
  const L = 1200;
  const A = 850;
  const canvas = document.createElement('canvas');
  canvas.width = L;
  canvas.height = A;
  const ctx = canvas.getContext('2d');
  const r = resumoNivel();
  const centro = L / 2;
  const largura = L - 200;

  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, L, A);
  ctx.strokeStyle = '#0b3b66';
  ctx.lineWidth = 14;
  ctx.strokeRect(30, 30, L - 60, A - 60);
  ctx.strokeStyle = '#0d9488';
  ctx.lineWidth = 4;
  ctx.strokeRect(54, 54, L - 108, A - 108);

  ctx.textAlign = 'center';
  ctx.textBaseline = 'alphabetic';

  const linha = (texto, y, { peso = 600, tamanho = 30, cor = '#0f172a' } = {}) => {
    fonteQueCabe(ctx, texto, peso, tamanho, largura);
    ctx.fillStyle = cor;
    ctx.fillText(texto, centro, y);
  };

  linha('🛡️ Escudo Digital 60+', 135, { peso: 800, tamanho: 40, cor: '#0b3b66' });
  linha('CERTIFICADO', 215, { peso: 800, tamanho: 64, cor: '#0f172a' });
  linha('Certificamos que', 285, { tamanho: 28, cor: '#334155' });
  linha(nome || 'Participante do treino', 365, { peso: 800, tamanho: 54, cor: '#0b3b66' });
  ctx.fillStyle = '#0d9488';
  ctx.fillRect(centro - 260, 390, 520, 3);
  linha('concluiu o treino do Simulador de Golpes e aprendeu', 445, { tamanho: 28, cor: '#334155' });
  linha('a reconhecer golpes no celular.', 485, { tamanho: 28, cor: '#334155' });
  linha(`Nível: ${r.nivel.emoji} ${r.nivel.nome} • ${r.ganhos} de ${r.total} selos`, 560, { peso: 800, tamanho: 34, cor: '#15803d' });

  const emojis = selosGanhos().map((sc) => sc.selo.emoji).join('  ');
  if (emojis) linha(emojis, 630, { tamanho: 44 });

  const data = new Date().toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' });
  linha(`Santarém-PA, ${data}`, 715, { tamanho: 24, cor: '#334155' });
  linha('PET-IEG / UFOPA • Projeto de extensão Escudo Digital 60+', 760, { peso: 700, tamanho: 22, cor: '#0b3b66' });

  return canvas;
}

function gerarCertificado(event) {
  if (event) event.preventDefault();
  const nome = limparNome(document.getElementById('cert-nome').value);
  saveState({ certNome: nome });

  const canvas = desenharCertificado(nome);
  canvas.toBlob((blob) => {
    if (!blob) {
      alert('Não foi possível criar o certificado neste celular.');
      return;
    }
    if (certificadoUrl) URL.revokeObjectURL(certificadoUrl);
    certificadoUrl = URL.createObjectURL(blob);
    certificadoArquivo = new File([blob], 'certificado-escudo-digital.png', { type: 'image/png' });

    const imagem = document.getElementById('cert-imagem');
    imagem.src = certificadoUrl;
    const baixar = document.getElementById('cert-baixar');
    baixar.href = certificadoUrl;
    const podeCompartilhar = !!(navigator.canShare && navigator.canShare({ files: [certificadoArquivo] }));
    document.getElementById('btn-cert-compartilhar').classList.toggle('hidden', !podeCompartilhar);
    document.getElementById('cert-resultado').classList.remove('hidden');
    imagem.scrollIntoView({ behavior: 'smooth', block: 'center' });
    trackEvent('certificado');
  }, 'image/png');
}

async function compartilharCertificado() {
  if (!certificadoArquivo) return;
  try {
    await navigator.share({
      files: [certificadoArquivo],
      title: 'Meu certificado do Escudo Digital 60+',
      text: 'Concluí o treino contra golpes do Escudo Digital 60+ (PET-IEG / UFOPA).',
    });
  } catch (err) {
    // A pessoa fechou a janela de compartilhar: não é erro
  }
}
