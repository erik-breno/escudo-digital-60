// Painel do PET — mostra em gráficos o relatório de uso (/estatisticas) e o
// das oficinas (/oficina/relatorio). A senha vai no cabeçalho Authorization,
// nunca no endereço (não aparece no histórico nem nos registros do servidor).
// Os gráficos são SVG desenhados aqui, sem bibliotecas de fora. Cada um tem a
// tabela com os mesmos números e o botão para baixar a imagem (PNG, fundo branco).

const API = 'https://escudo-digital-60.onrender.com';
const CHAVE_SENHA = 'painel-pet-senha';
const NS = 'http://www.w3.org/2000/svg';
const FONTE = 'system-ui, -apple-system, "Segoe UI", sans-serif';

// Cores das imagens baixadas (sempre o tema claro, para relatório e slides)
const TEMA_CLARO = {
  superficie: '#ffffff', texto: '#191919', texto2: '#595959', grade: '#e7e7e7', eixo: '#c2c2c2',
  serie1: '#257de0', serie2: '#f47230', ligacao: '#b5b5b5', referencia: '#595959',
};

function temaDaTela() {
  const css = getComputedStyle(document.documentElement);
  const v = (nome) => css.getPropertyValue(nome).trim();
  return {
    superficie: v('--superficie'), texto: v('--texto'), texto2: v('--texto-2'), grade: v('--grade'),
    eixo: v('--eixo'), serie1: v('--serie-1'), serie2: v('--serie-2'), ligacao: v('--ligacao'),
    referencia: v('--referencia'),
  };
}

let senha = '';
let ultimoUso = null;
let ultimaOficina = null;
let materialOficina = null; // perguntas do teste (../dados/oficina.json), para os nomes

// ---------------------------------------------------------------------------
// Formatação
// ---------------------------------------------------------------------------
const fmtInt = (n) => Number(n || 0).toLocaleString('pt-BR');
const fmtPct = (n) => (n === null || n === undefined ? '—' : `${Number(n).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`);
const fmtNum = (n, casas = 1) => (n === null || n === undefined ? '—' : Number(n).toLocaleString('pt-BR', { maximumFractionDigits: casas }));
function fmtDia(iso, comAno = false) {
  const [a, m, d] = iso.split('-');
  return comAno ? `${d}/${m}/${a}` : `${d}/${m}`;
}
function pct(parte, todo) { return todo ? (100 * parte) / todo : null; }

// ---------------------------------------------------------------------------
// Servidor
// ---------------------------------------------------------------------------
class ErroDoServidor extends Error {
  constructor(status, detalhe) { super(detalhe || `Erro ${status}`); this.status = status; }
}

async function pedir(caminho) {
  let res;
  try {
    res = await fetch(`${API}${caminho}`, { headers: { Authorization: `Bearer ${senha}` }, cache: 'no-store' });
  } catch (err) {
    throw new ErroDoServidor(0, 'Sem conexão com o servidor. Ele pode estar acordando: tente de novo em 1 minuto.');
  }
  if (!res.ok) {
    let detalhe = '';
    try { detalhe = (await res.json()).detail || ''; } catch (e) { /* sem JSON */ }
    if (res.status === 404 && (!detalhe || detalhe === 'Not Found')) {
      detalhe = 'Senha errada (ou a STATS_TOKEN ainda não foi configurada no Render).';
    }
    throw new ErroDoServidor(res.status, detalhe);
  }
  return res;
}

function filtroAtual() {
  return document.getElementById('filtro-oficina').value.trim().toUpperCase();
}

async function baixarCsv(botao) {
  let caminho = botao.dataset.csv;
  let nome = botao.dataset.nome;
  if (botao.hasAttribute('data-filtro') && filtroAtual()) {
    caminho += `&oficina=${encodeURIComponent(filtroAtual())}`;
    nome += `-${filtroAtual()}`;
  }
  const original = botao.textContent;
  botao.textContent = '⏳ Baixando...';
  try {
    const res = await pedir(caminho);
    baixarArquivo(await res.blob(), `${nome}.csv`);
  } catch (err) {
    alert(err.message);
  } finally {
    botao.textContent = original;
  }
}

function baixarArquivo(blob, nome) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// ---------------------------------------------------------------------------
// SVG: peças básicas
// ---------------------------------------------------------------------------
function el(nome, attrs = {}, filhos = []) {
  const n = document.createElementNS(NS, nome);
  for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) n.setAttribute(k, v);
  for (const f of filhos) n.appendChild(f);
  return n;
}
function texto(conteudo, attrs) {
  const t = el('text', { 'font-family': FONTE, ...attrs });
  t.textContent = conteudo;
  return t;
}
// Barra com as pontas do lado do valor arredondadas (4px) e a base reta
function barraH(x, y, largura, altura, cor) {
  const r = Math.min(4, largura / 2, altura / 2);
  if (largura <= 0) return el('rect', { x, y, width: 0, height: altura, fill: cor });
  return el('path', {
    fill: cor,
    d: `M${x},${y} H${x + largura - r} Q${x + largura},${y} ${x + largura},${y + r} V${y + altura - r} `
      + `Q${x + largura},${y + altura} ${x + largura - r},${y + altura} H${x} Z`,
  });
}
function barraV(x, y, largura, altura, cor) {
  const r = Math.min(4, largura / 2, altura / 2);
  if (altura <= 0) return el('rect', { x, y, width: largura, height: 0, fill: cor });
  return el('path', {
    fill: cor,
    d: `M${x},${y + altura} V${y + r} Q${x},${y} ${x + r},${y} H${x + largura - r} `
      + `Q${x + largura},${y} ${x + largura},${y + r} V${y + altura} Z`,
  });
}
function passoBonito(maximo, marcas = 5) {
  if (maximo <= 0) return 1;
  const bruto = maximo / marcas;
  const base = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 5, 10].map((m) => m * base).find((p) => p >= bruto);
  return Math.max(1, passo);
}

// Moldura comum: título, subtítulo e fonte ficam DENTRO da imagem
function moldura(largura, altura, tema, { titulo, subtitulo, fonte }) {
  const svg = el('svg', {
    xmlns: NS, viewBox: `0 0 ${largura} ${altura}`, width: largura, height: altura, role: 'img',
    'aria-label': `${titulo}. ${subtitulo || ''}`,
  });
  svg.appendChild(el('rect', { x: 0, y: 0, width: largura, height: altura, fill: tema.superficie }));
  svg.appendChild(texto(titulo, { x: 20, y: 30, 'font-size': 17, 'font-weight': 700, fill: tema.texto }));
  if (subtitulo) svg.appendChild(texto(subtitulo, { x: 20, y: 52, 'font-size': 13, fill: tema.texto2 }));
  if (fonte) svg.appendChild(texto(fonte, { x: 20, y: altura - 10, 'font-size': 11, fill: tema.texto2 }));
  return svg;
}
function legenda(svg, x, y, itens, tema) {
  let cx = x;
  for (const { nome, cor } of itens) {
    svg.appendChild(el('rect', { x: cx, y: y - 10, width: 12, height: 12, rx: 3, fill: cor }));
    const t = texto(nome, { x: cx + 18, y, 'font-size': 13, fill: tema.texto });
    svg.appendChild(t);
    cx += 18 + nome.length * 7.4 + 22;
  }
}
const fonteDosDados = () => `Fonte: Escudo Digital 60+ (PET-IEG/UFOPA), ${new Date().toLocaleDateString('pt-BR')}`;

// ---------------------------------------------------------------------------
// Gráfico 1: linhas por dia (aberturas e análises)
// ---------------------------------------------------------------------------
function graficoLinhas(tema, { titulo, subtitulo, dias, series }) {
  const L = 760;
  const A = 360;
  const m = { esq: 56, dir: 110, topo: 92, base: 56 };
  const svg = moldura(L, A, tema, { titulo, subtitulo, fonte: fonteDosDados() });
  const cores = [tema.serie1, tema.serie2];
  legenda(svg, 20, 76, series.map((s, i) => ({ nome: s.nome, cor: cores[i] })), tema);

  const maximo = Math.max(1, ...series.flatMap((s) => s.valores));
  const passo = passoBonito(maximo, 4);
  const topo = Math.ceil(maximo / passo) * passo;
  const larg = L - m.esq - m.dir;
  const alt = A - m.topo - m.base;
  const x = (i) => m.esq + (dias.length === 1 ? larg / 2 : (i * larg) / (dias.length - 1));
  const y = (v) => m.topo + alt - (v / topo) * alt;

  for (let v = 0; v <= topo; v += passo) {
    svg.appendChild(el('line', { x1: m.esq, x2: L - m.dir, y1: y(v), y2: y(v), stroke: v === 0 ? tema.eixo : tema.grade, 'stroke-width': 1 }));
    svg.appendChild(texto(fmtInt(v), { x: m.esq - 8, y: y(v) + 4, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'end' }));
  }
  const cada = Math.max(1, Math.ceil(dias.length / 8));
  dias.forEach((d, i) => {
    const ultimo = i === dias.length - 1;
    // O último dia sempre aparece; o anterior a ele some se ficar colado
    if ((i % cada === 0 && (ultimo || dias.length - 1 - i >= cada / 2 + 0.5 || cada === 1)) || ultimo) {
      svg.appendChild(texto(fmtDia(d), { x: x(i), y: A - m.base + 20, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'middle' }));
    }
  });

  series.forEach((s, k) => {
    const pontos = s.valores.map((v, i) => `${x(i)},${y(v)}`).join(' ');
    if (dias.length > 1) {
      svg.appendChild(el('polyline', { points: pontos, fill: 'none', stroke: cores[k], 'stroke-width': 2, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }));
    }
    if (dias.length <= 31) {
      s.valores.forEach((v, i) => svg.appendChild(el('circle', { cx: x(i), cy: y(v), r: 4, fill: cores[k], stroke: tema.superficie, 'stroke-width': 2 })));
    }
    // Nome no fim da linha (rótulo direto), afastado se as duas terminarem juntas
    const ultimo = s.valores[s.valores.length - 1];
    let yr = y(ultimo) + 4;
    if (k === 1 && Math.abs(y(ultimo) - y(series[0].valores[series[0].valores.length - 1])) < 16) yr += 16;
    svg.appendChild(texto(`${s.nome} (${fmtInt(ultimo)})`, { x: x(dias.length - 1) + 10, y: yr, 'font-size': 12, fill: tema.texto }));
  });

  // Camada de leitura: linha vertical + dica no dia mais próximo
  const guia = el('line', { y1: m.topo, y2: m.topo + alt, stroke: tema.eixo, 'stroke-width': 1, visibility: 'hidden' });
  svg.appendChild(guia);
  const area = el('rect', { x: m.esq - 10, y: m.topo, width: larg + 20, height: alt, fill: 'transparent', 'data-leitura': '1' });
  area.addEventListener('mousemove', (ev) => {
    const caixa = svg.getBoundingClientRect();
    const px = ((ev.clientX - caixa.left) / caixa.width) * L;
    const i = dias.length === 1 ? 0 : Math.max(0, Math.min(dias.length - 1, Math.round(((px - m.esq) / larg) * (dias.length - 1))));
    guia.setAttribute('x1', x(i));
    guia.setAttribute('x2', x(i));
    guia.setAttribute('visibility', 'visible');
    mostrarDica(ev, fmtDia(dias[i], true), series.map((s) => `${s.nome}: ${fmtInt(s.valores[i])}`));
  });
  area.addEventListener('mouseleave', () => { guia.setAttribute('visibility', 'hidden'); esconderDica(); });
  svg.appendChild(area);
  return svg;
}

// ---------------------------------------------------------------------------
// Gráfico 2: barras horizontais (uma ou duas séries por categoria)
// ---------------------------------------------------------------------------
// intervalos (opcional): [inf, sup] de cada categoria da 1ª série, desenhado como uma linha fina
function graficoBarras(tema, { titulo, subtitulo, categorias, series, maximo, sufixo = '', larguraRotulo = 150, intervalos = null }) {
  const L = 760;
  const porGrupo = series.length;
  const altBarra = 18;
  const vao = 2; // espaço de superfície entre barras vizinhas
  const altGrupo = porGrupo * altBarra + (porGrupo - 1) * vao + 16;
  const m = { esq: 20 + larguraRotulo, dir: 70, topo: porGrupo > 1 ? 92 : 72, base: 40 };
  const A = m.topo + categorias.length * altGrupo + m.base;
  const svg = moldura(L, A, tema, { titulo, subtitulo, fonte: fonteDosDados() });
  const cores = [tema.serie1, tema.serie2];
  if (porGrupo > 1) legenda(svg, 20, 76, series.map((s, i) => ({ nome: s.nome, cor: cores[i] })), tema);

  const topo = maximo || Math.max(1, ...series.flatMap((s) => s.valores.map((v) => v || 0)));
  const larg = L - m.esq - m.dir;
  const xv = (v) => (Math.max(0, v || 0) / topo) * larg;
  svg.appendChild(el('line', { x1: m.esq, x2: m.esq, y1: m.topo - 6, y2: A - m.base, stroke: tema.eixo, 'stroke-width': 1 }));

  categorias.forEach((cat, c) => {
    const y0 = m.topo + c * altGrupo;
    svg.appendChild(texto(cat.rotulo, {
      x: m.esq - 10, y: y0 + (porGrupo * altBarra + (porGrupo - 1) * vao) / 2 + 4,
      'font-size': 13, fill: tema.texto, 'text-anchor': 'end',
    }));
    series.forEach((s, k) => {
      const v = s.valores[c];
      const y = y0 + k * (altBarra + vao);
      const ic = k === 0 && intervalos ? intervalos[c] : null;
      const barra = barraH(m.esq, y, xv(v), altBarra, cores[k]);
      const linhasDica = [cat.dica || cat.rotulo, `${s.nome ? `${s.nome}: ` : ''}${v === null ? 'sem respostas' : fmtNum(v) + sufixo}`];
      if (ic) linhasDica.push(`Intervalo de 95%: ${fmtNum(ic[0])}${sufixo} a ${fmtNum(ic[1])}${sufixo}`);
      barra.dataset.dica = JSON.stringify(linhasDica);
      svg.appendChild(barra);
      let fimDoValor = xv(v);
      if (ic) {
        // Intervalo de confiança: linha fina com traços nas pontas, no meio da barra
        const yc = y + altBarra / 2;
        const [x1, x2] = [m.esq + xv(ic[0]), m.esq + xv(ic[1])];
        svg.appendChild(el('line', { x1, x2, y1: yc, y2: yc, stroke: tema.texto, 'stroke-width': 1.5, class: 'intervalo' }));
        for (const x of [x1, x2]) svg.appendChild(el('line', { x1: x, x2: x, y1: yc - 5, y2: yc + 5, stroke: tema.texto, 'stroke-width': 1.5 }));
        fimDoValor = Math.max(fimDoValor, xv(ic[1]));
      }
      // Valor escrito no fim da barra (o laranja não depende só da cor)
      svg.appendChild(texto(v === null ? '—' : fmtNum(v) + sufixo, {
        x: m.esq + fimDoValor + 6, y: y + altBarra / 2 + 4, 'font-size': 12, fill: tema.texto,
      }));
    });
  });
  ativarDicas(svg);
  return svg;
}

// ---------------------------------------------------------------------------
// Gráfico 3: antes → depois de cada participante (halteres)
// ---------------------------------------------------------------------------
function graficoHalteres(tema, { titulo, subtitulo, pessoas }) {
  const L = 760;
  const passoY = 22;
  const m = { esq: 150, dir: 40, topo: 92, base: 60 };
  const A = m.topo + pessoas.length * passoY + m.base;
  const svg = moldura(L, A, tema, { titulo, subtitulo, fonte: fonteDosDados() });
  legenda(svg, 20, 76, [{ nome: 'Antes', cor: tema.serie1 }, { nome: 'Depois', cor: tema.serie2 }], tema);
  const larg = L - m.esq - m.dir;
  const x = (v) => m.esq + (v / 100) * larg;
  for (let v = 0; v <= 100; v += 25) {
    svg.appendChild(el('line', { x1: x(v), x2: x(v), y1: m.topo - 8, y2: A - m.base, stroke: v === 0 ? tema.eixo : tema.grade, 'stroke-width': 1 }));
    svg.appendChild(texto(`${v}%`, { x: x(v), y: A - m.base + 18, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'middle' }));
  }
  pessoas.forEach((p, i) => {
    const y = m.topo + i * passoY + 6;
    svg.appendChild(texto(`${p.oficina} · nº ${p.participante}`, { x: m.esq - 10, y: y + 4, 'font-size': 12, fill: tema.texto, 'text-anchor': 'end' }));
    svg.appendChild(el('line', { x1: x(p.pre_pct), x2: x(p.pos_pct), y1: y, y2: y, stroke: tema.ligacao, 'stroke-width': 2 }));
    const dica = JSON.stringify([`${p.oficina} · participante ${p.participante}`,
      `Antes: ${fmtPct(p.pre_pct)}`, `Depois: ${fmtPct(p.pos_pct)}`, `Ganho: ${p.ganho_pct > 0 ? '+' : ''}${fmtNum(p.ganho_pct)} pontos`]);
    for (const [v, cor] of [[p.pre_pct, tema.serie1], [p.pos_pct, tema.serie2]]) {
      const ponto = el('circle', { cx: x(v), cy: y, r: 5, fill: cor, stroke: tema.superficie, 'stroke-width': 2 });
      ponto.dataset.dica = dica;
      svg.appendChild(ponto);
    }
    // Mesma nota antes e depois: um ponto cobre o outro; o texto deixa claro
    if (p.pre_pct === p.pos_pct) {
      svg.appendChild(texto('sem mudança', {
        x: x(p.pos_pct) + (p.pos_pct > 80 ? -10 : 10), y: y + 4, 'font-size': 11, fill: tema.texto2,
        'text-anchor': p.pos_pct > 80 ? 'end' : 'start',
      }));
    }
  });
  ativarDicas(svg);
  return svg;
}

// ---------------------------------------------------------------------------
// Gráfico 4: distribuição das notas do SUS (faixas de 10) com a referência 68
// ---------------------------------------------------------------------------
function graficoSus(tema, { titulo, subtitulo, notas, media }) {
  const L = 760;
  const A = 340;
  const m = { esq: 56, dir: 30, topo: 100, base: 64 };
  const svg = moldura(L, A, tema, { titulo, subtitulo, fonte: fonteDosDados() });
  const faixas = Array.from({ length: 10 }, (_, i) => notas.filter((n) => (i === 9 ? n >= 90 : n >= i * 10 && n < i * 10 + 10)).length);
  const maximo = Math.max(1, ...faixas);
  const passo = passoBonito(maximo, 4);
  // Folga acima da barra mais alta, para o número dela não bater nos rótulos
  const topo = (Math.floor(maximo / passo) + 1) * passo;
  const larg = L - m.esq - m.dir;
  const alt = A - m.topo - m.base;
  const xv = (v) => m.esq + (v / 100) * larg;
  const y = (v) => m.topo + alt - (v / topo) * alt;
  for (let v = 0; v <= topo; v += passo) {
    svg.appendChild(el('line', { x1: m.esq, x2: L - m.dir, y1: y(v), y2: y(v), stroke: v === 0 ? tema.eixo : tema.grade, 'stroke-width': 1 }));
    svg.appendChild(texto(fmtInt(v), { x: m.esq - 8, y: y(v) + 4, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'end' }));
  }
  svg.appendChild(texto('pessoas', { x: m.esq - 8, y: m.topo - 14, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'end' }));
  faixas.forEach((qtd, i) => {
    const x0 = xv(i * 10) + 1;
    const w = larg / 10 - 2;
    const barra = barraV(x0, y(qtd), w, y(0) - y(qtd), tema.serie1);
    barra.dataset.dica = JSON.stringify([`Nota de ${i * 10} a ${i === 9 ? 100 : i * 10 + 9}`, `${fmtInt(qtd)} ${qtd === 1 ? 'pessoa' : 'pessoas'}`]);
    svg.appendChild(barra);
    if (qtd) svg.appendChild(texto(fmtInt(qtd), { x: x0 + w / 2, y: y(qtd) - 6, 'font-size': 12, fill: tema.texto, 'text-anchor': 'middle' }));
  });
  for (let v = 0; v <= 100; v += 10) {
    svg.appendChild(texto(String(v), { x: xv(v), y: A - m.base + 18, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'middle' }));
  }
  svg.appendChild(texto('nota SUS (0 a 100)', { x: m.esq + larg / 2, y: A - m.base + 36, 'font-size': 12, fill: tema.texto2, 'text-anchor': 'middle' }));
  // Referências: 68 é a média citada na literatura; e a média desta turma
  // Rótulos das duas linhas ficam ACIMA da área das barras, um de cada lado
  const mediaAntes = media !== null && media !== undefined && media < 68;
  svg.appendChild(el('line', { x1: xv(68), x2: xv(68), y1: m.topo - 22, y2: y(0), stroke: tema.referencia, 'stroke-width': 1.5, 'stroke-dasharray': '5 4' }));
  svg.appendChild(texto('referência 68', {
    x: xv(68) + (mediaAntes ? 5 : -5), y: m.topo - 12, 'font-size': 12, fill: tema.texto2, 'text-anchor': mediaAntes ? 'start' : 'end',
  }));
  if (media !== null && media !== undefined) {
    svg.appendChild(el('line', { x1: xv(media), x2: xv(media), y1: m.topo - 22, y2: y(0), stroke: tema.texto, 'stroke-width': 2 }));
    svg.appendChild(texto(`média ${fmtNum(media)}`, {
      x: xv(media) + (mediaAntes ? -5 : 5), y: m.topo - 12, 'font-size': 12, 'font-weight': 700, fill: tema.texto,
      'text-anchor': mediaAntes ? 'end' : 'start',
    }));
  }
  ativarDicas(svg);
  return svg;
}

// ---------------------------------------------------------------------------
// Dicas ao passar o mouse
// ---------------------------------------------------------------------------
function mostrarDica(ev, titulo, linhas) {
  const dica = document.getElementById('dica');
  const forte = document.createElement('strong');
  forte.textContent = titulo;
  dica.replaceChildren(forte, ...linhas.map((l) => { const d = document.createElement('div'); d.textContent = l; return d; }));
  dica.hidden = false;
  const x = Math.min(ev.clientX + 14, window.innerWidth - dica.offsetWidth - 8);
  dica.style.left = `${x}px`;
  dica.style.top = `${ev.clientY + 14}px`;
}
function esconderDica() { document.getElementById('dica').hidden = true; }
function ativarDicas(svg) {
  svg.querySelectorAll('[data-dica]').forEach((marca) => {
    marca.style.cursor = 'default';
    marca.addEventListener('mousemove', (ev) => {
      const [titulo, ...linhas] = JSON.parse(marca.dataset.dica);
      mostrarDica(ev, titulo, linhas);
    });
    marca.addEventListener('mouseleave', esconderDica);
  });
}

// ---------------------------------------------------------------------------
// Figura: gráfico + legenda acessível + tabela + botão de PNG
// ---------------------------------------------------------------------------
const figuras = {};

function montarFigura(id, { desenhar, legendaTexto, tabela, arquivo }) {
  const fig = document.getElementById(id);
  figuras[id] = { desenhar, arquivo };
  const area = document.createElement('div');
  area.className = 'grafico-svg';
  area.appendChild(desenhar(temaDaTela()));
  const cap = document.createElement('figcaption');
  cap.className = 'suave';
  cap.textContent = legendaTexto;
  const acoes = document.createElement('div');
  acoes.className = 'grafico-acoes';
  const png = document.createElement('button');
  png.type = 'button';
  png.className = 'botao';
  png.textContent = '🖼️ Baixar imagem (PNG)';
  png.addEventListener('click', () => baixarPng(id));
  acoes.appendChild(png);
  const det = document.createElement('details');
  const sum = document.createElement('summary');
  sum.textContent = 'Ver os números em tabela';
  // Tabelas largas rolam para o lado no celular (e a área recebe o foco do teclado)
  const rolagem = document.createElement('div');
  rolagem.className = 'tabela-rolavel';
  rolagem.tabIndex = 0;
  rolagem.setAttribute('role', 'region');
  rolagem.setAttribute('aria-label', `Tabela: ${area.querySelector('svg text')?.textContent || 'números do gráfico'}`);
  rolagem.appendChild(montarTabela(tabela));
  det.append(sum, rolagem);
  fig.replaceChildren(area, cap, acoes, det);
}

function figuraVazia(id, mensagem) {
  const fig = document.getElementById(id);
  delete figuras[id];
  const p = document.createElement('p');
  p.className = 'vazio';
  p.textContent = mensagem;
  fig.replaceChildren(p);
}

function montarTabela({ cabecalho, linhas }) {
  const t = document.createElement('table');
  const thead = t.createTHead().insertRow();
  cabecalho.forEach((c) => { const th = document.createElement('th'); th.scope = 'col'; th.textContent = c; thead.appendChild(th); });
  const corpo = t.createTBody();
  linhas.forEach((linha) => {
    const tr = corpo.insertRow();
    linha.forEach((v, i) => { const td = tr.insertCell(); td.textContent = v; if (i > 0) td.className = 'n'; });
  });
  return t;
}

// Redesenha no tema claro, em tamanho dobrado, e salva como PNG
function baixarPng(id) {
  const { desenhar, arquivo } = figuras[id];
  const svg = desenhar(TEMA_CLARO);
  const largura = Number(svg.getAttribute('width'));
  const altura = Number(svg.getAttribute('height'));
  const xml = new XMLSerializer().serializeToString(svg);
  const img = new Image();
  img.onload = () => {
    const escala = 2;
    const canvas = document.createElement('canvas');
    canvas.width = largura * escala;
    canvas.height = altura * escala;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => baixarArquivo(blob, `${arquivo}.png`), 'image/png');
  };
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(xml)}`;
}

// ---------------------------------------------------------------------------
// Números de destaque
// ---------------------------------------------------------------------------
function numeros(idAlvo, itens) {
  const alvo = document.getElementById(idAlvo);
  alvo.replaceChildren(...itens.map(({ valor, rotulo, detalhe }) => {
    const caixa = document.createElement('div');
    caixa.className = 'numero';
    const v = document.createElement('div');
    v.className = 'numero-valor';
    v.textContent = valor;
    const r = document.createElement('div');
    r.className = 'numero-rotulo';
    r.textContent = rotulo;
    caixa.append(v, r);
    if (detalhe) {
      const d = document.createElement('div');
      d.className = 'numero-detalhe';
      d.textContent = detalhe;
      caixa.appendChild(d);
    }
    return caixa;
  }));
}

// ---------------------------------------------------------------------------
// Seção: uso do app
// ---------------------------------------------------------------------------
function diasEntre(desde, ate) {
  const dias = [];
  const d = new Date(`${desde}T12:00:00Z`);
  const fim = new Date(`${ate}T12:00:00Z`);
  while (d <= fim && dias.length < 800) {
    dias.push(d.toISOString().slice(0, 10));
    d.setUTCDate(d.getUTCDate() + 1);
  }
  return dias;
}

function soma(contagem, prefixo) {
  return Object.entries(contagem || {}).filter(([k]) => k === prefixo || k.startsWith(`${prefixo}:`)).reduce((a, [, v]) => a + v, 0);
}

function mostrarUso(dados) {
  ultimoUso = dados;
  const t = dados.total || {};
  if (!dados.desde) {
    document.getElementById('uso-periodo').textContent = 'Ainda não há contagens guardadas.';
  } else {
    document.getElementById('uso-periodo').textContent = `De ${fmtDia(dados.desde, true)} a ${fmtDia(dados.ate, true)}.`;
  }
  const certas = t['simulador_resposta:certa'] || 0;
  const respostas = certas + (t['simulador_resposta:errada'] || 0);
  const tocou = t['simulador_link:tocou'] || 0;
  const viuLink = tocou + (t['simulador_link:nao_tocou'] || 0);
  numeros('uso-numeros', [
    { valor: fmtInt(t.app_aberto), rotulo: 'Aberturas do app' },
    { valor: fmtInt(soma(t, 'analise')), rotulo: 'Análises no Detetive', detalhe: `${fmtInt(t['analise_tipo:print'] || 0)} com print` },
    { valor: fmtInt(respostas), rotulo: 'Respostas no Simulador', detalhe: `${fmtPct(pct(certas, respostas))} certas` },
    { valor: fmtPct(pct(tocou, viuLink)), rotulo: 'Tocaram no link falso', detalhe: `no Simulador (${fmtInt(tocou)} de ${fmtInt(viuLink)})` },
    { valor: fmtInt(t.certificado), rotulo: 'Certificados gerados' },
    { valor: fmtInt(t['instalacao:instalado']), rotulo: 'Instalações do app' },
  ]);

  if (!dados.desde) {
    figuraVazia('fig-uso-dia', 'Sem dados por dia ainda.');
    figuraVazia('fig-niveis', 'Sem análises ainda.');
    return;
  }
  const dias = diasEntre(dados.desde, dados.ate);
  const porDia = dados.por_dia || {};
  const aberturas = dias.map((d) => (porDia[d] || {}).app_aberto || 0);
  const analises = dias.map((d) => soma(porDia[d], 'analise'));
  montarFigura('fig-uso-dia', {
    arquivo: 'uso-por-dia',
    desenhar: (tema) => graficoLinhas(tema, {
      titulo: 'Uso do app por dia',
      subtitulo: `${fmtDia(dados.desde, true)} a ${fmtDia(dados.ate, true)}`,
      dias,
      series: [{ nome: 'Aberturas', valores: aberturas }, { nome: 'Análises', valores: analises }],
    }),
    legendaTexto: 'Quantas vezes o app foi aberto e quantas mensagens o Detetive analisou, por dia.',
    tabela: { cabecalho: ['Dia', 'Aberturas', 'Análises'], linhas: dias.map((d, i) => [fmtDia(d, true), fmtInt(aberturas[i]), fmtInt(analises[i])]) },
  });

  const niveis = [['baixo', 'Risco baixo'], ['medio', 'Risco médio'], ['alto', 'Risco alto']];
  const totalAnalises = soma(t, 'analise');
  if (!totalAnalises) {
    figuraVazia('fig-niveis', 'Sem análises ainda.');
    return;
  }
  const valores = niveis.map(([k]) => pct(t[`analise:${k}`] || 0, totalAnalises));
  montarFigura('fig-niveis', {
    arquivo: 'detetive-niveis-de-risco',
    desenhar: (tema) => graficoBarras(tema, {
      titulo: 'Resultado das análises do Detetive',
      subtitulo: `${fmtInt(totalAnalises)} análises, em % de cada nível de risco`,
      categorias: niveis.map(([k, nome]) => ({ rotulo: nome, dica: `${nome}: ${fmtInt(t[`analise:${k}`] || 0)} análises` })),
      series: [{ nome: '', valores }],
      maximo: 100,
      sufixo: '%',
      larguraRotulo: 110,
    }),
    legendaTexto: 'Parte das análises que saiu com cada nível de risco.',
    tabela: { cabecalho: ['Nível', 'Análises', '%'], linhas: niveis.map(([k, nome], i) => [nome, fmtInt(t[`analise:${k}`] || 0), fmtPct(valores[i])]) },
  });
}

// ---------------------------------------------------------------------------
// Seção: precisão do Detetive no uso real ("A análise estava certa?")
// ---------------------------------------------------------------------------
const NOMES_DOS_NIVEIS = [['alto', 'Risco alto'], ['medio', 'Risco médio'], ['baixo', 'Risco baixo']];
const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const fmtMes = (iso) => `${MESES[Number(iso.slice(5, 7)) - 1]}/${iso.slice(0, 4)}`;
const fmtIntervalo = (ic) => (ic ? `${fmtPct(ic[0])} a ${fmtPct(ic[1])}` : '—');
const POUCAS_RESPOSTAS = 30;

function linhaDaTabelaDePrecisao(nome, d) {
  return [nome, fmtInt(d.analises), fmtInt(d.avaliacoes), fmtInt(d.certa), fmtInt(d.errada),
    fmtPct(d.concordancia_pct), fmtIntervalo(d.ic95_pct), fmtPct(d.taxa_resposta_pct)];
}
const CABECALHO_PRECISAO = ['', 'Análises', 'Responderam', 'Certa', 'Não estava certa', 'Concordância', 'Intervalo de 95%', 'Taxa de resposta'];

function mostrarPrecisao(c) {
  const aviso = document.getElementById('precisao-aviso');
  const conteudo = document.getElementById('precisao-conteudo');
  if (!c) { // servidor antigo, sem o cálculo
    aviso.textContent = 'O servidor ainda não calcula a concordância: publique a versão nova no Render.';
    aviso.hidden = false;
    conteudo.hidden = true;
    return;
  }
  aviso.hidden = true;
  conteudo.hidden = false;
  const nivel = c.por_nivel;
  numeros('precisao-numeros', [
    { valor: fmtPct(c.concordancia_pct), rotulo: 'Disseram que estava certa',
      detalhe: c.ic95_pct ? `intervalo de 95%: ${fmtIntervalo(c.ic95_pct)}` : 'ninguém respondeu ainda' },
    { valor: fmtInt(c.avaliacoes), rotulo: 'Pessoas que responderam',
      detalhe: c.analises ? `${fmtPct(c.taxa_resposta_pct)} das ${fmtInt(c.analises)} análises` : 'sem análises ainda' },
    { valor: fmtInt(nivel.baixo.errada), rotulo: 'Risco baixo, mas discordaram',
      detalhe: 'possíveis golpes que passaram: o erro mais grave' },
    { valor: fmtInt(nivel.alto.errada), rotulo: 'Risco alto, mas discordaram', detalhe: 'possíveis alarmes falsos' },
  ]);

  if (!c.avaliacoes) {
    const vazio = 'Ninguém respondeu "A análise estava certa?" ainda.';
    figuraVazia('fig-concordancia-nivel', vazio);
    figuraVazia('fig-concordancia-mes', vazio);
    return;
  }

  const poucas = (d) => (d.avaliacoes < POUCAS_RESPOSTAS ? ' · poucas respostas' : '');
  montarFigura('fig-concordancia-nivel', {
    arquivo: 'detetive-concordancia-por-nivel',
    desenhar: (tema) => graficoBarras(tema, {
      titulo: 'Detetive no uso real: "a análise estava certa?"',
      subtitulo: `% de quem respondeu "sim", por nível de risco · ${fmtInt(c.avaliacoes)} respostas`,
      categorias: NOMES_DOS_NIVEIS.map(([k, nome]) => ({
        rotulo: `${nome} (n=${fmtInt(nivel[k].avaliacoes)})`,
        dica: `${nome}: ${fmtInt(nivel[k].certa)} sim, ${fmtInt(nivel[k].errada)} não${poucas(nivel[k])}`,
      })),
      series: [{ nome: '', valores: NOMES_DOS_NIVEIS.map(([k]) => nivel[k].concordancia_pct) }],
      intervalos: NOMES_DOS_NIVEIS.map(([k]) => nivel[k].ic95_pct),
      maximo: 100,
      sufixo: '%',
      larguraRotulo: 160,
    }),
    legendaTexto: `A linha fina em cada barra é o intervalo de confiança de 95%. Com menos de ${POUCAS_RESPOSTAS} respostas (n), o número ainda muda muito.`,
    tabela: {
      cabecalho: ['Nível', ...CABECALHO_PRECISAO.slice(1)],
      linhas: [...NOMES_DOS_NIVEIS.map(([k, nome]) => linhaDaTabelaDePrecisao(nome, nivel[k])), linhaDaTabelaDePrecisao('Todos', c)],
    },
  });

  montarFigura('fig-concordancia-mes', {
    arquivo: 'detetive-concordancia-por-mes',
    desenhar: (tema) => graficoBarras(tema, {
      titulo: 'Detetive no uso real, mês a mês',
      subtitulo: '% de quem respondeu que a análise estava certa (todos os níveis)',
      categorias: c.por_mes.map((m) => ({
        rotulo: `${fmtMes(m.mes)} (n=${fmtInt(m.avaliacoes)})`,
        dica: `${fmtMes(m.mes)}: ${fmtInt(m.certa)} sim, ${fmtInt(m.errada)} não${poucas(m)}`,
      })),
      series: [{ nome: '', valores: c.por_mes.map((m) => m.concordancia_pct) }],
      intervalos: c.por_mes.map((m) => m.ic95_pct),
      maximo: 100,
      sufixo: '%',
      larguraRotulo: 150,
    }),
    legendaTexto: 'Ajuda a ver se uma mudança no Detetive (ou um golpe novo circulando) mexeu na opinião de quem usa.',
    tabela: {
      cabecalho: ['Mês', ...CABECALHO_PRECISAO.slice(1)],
      linhas: c.por_mes.map((m) => linhaDaTabelaDePrecisao(fmtMes(m.mes), m)),
    },
  });
}

// ---------------------------------------------------------------------------
// Seção: oficinas
// ---------------------------------------------------------------------------
function nomeDaPergunta(id, n) {
  const item = materialOficina && materialOficina.teste.find((t) => t.id === id);
  if (!item) return { rotulo: `${n}. ${id}`, dica: id };
  const tipo = item.golpe ? 'golpe' : 'segura';
  return { rotulo: `${n}. ${item.canal} (${tipo})`, dica: `${n}. ${item.mensagem.slice(0, 90)}${item.mensagem.length > 90 ? '…' : ''}` };
}

function mostrarOficina(rel, filtro) {
  ultimaOficina = rel;
  const r = rel.resumo;
  const qual = filtro ? `Oficina ${filtro}` : 'Todas as oficinas';
  const ganho = r.ganho_medio_pct;
  numeros('oficina-numeros', [
    { valor: fmtInt(r.participantes), rotulo: 'Participantes', detalhe: `${fmtInt(r.pre_e_pos_completos)} fizeram os dois testes completos` },
    { valor: fmtPct(r.media_pre_pct), rotulo: 'Média ANTES', detalhe: `${fmtInt(r.pre_completos)} testes completos` },
    { valor: fmtPct(r.media_pos_pct), rotulo: 'Média DEPOIS', detalhe: `${fmtInt(r.pos_completos)} testes completos` },
    { valor: ganho === null ? '—' : `${ganho > 0 ? '+' : ''}${fmtNum(ganho)} pts`, rotulo: 'Ganho médio', detalhe: 'só de quem fez os dois testes' },
    { valor: fmtNum(r.media_sus), rotulo: 'SUS médio (0 a 100)', detalhe: r.media_sus === null ? 'sem respostas' : `${fmtInt(r.sus_respondidos)} respostas · ${r.media_sus >= 68 ? 'acima' : 'abaixo'} da referência 68` },
    { valor: `${fmtPct(r.pre_taxa_cliques_link_pct)} → ${fmtPct(r.pos_taxa_cliques_link_pct)}`, rotulo: 'Tocaram no link falso', detalhe: 'antes → depois' },
  ]);

  if (!r.participantes) {
    ['fig-perguntas', 'fig-participantes', 'fig-sus'].forEach((id) => figuraVazia(id, 'Ainda não há respostas desta oficina.'));
    return;
  }

  const itens = rel.itens.map((it, i) => ({ ...it, ...nomeDaPergunta(it.item, i + 1) }));
  montarFigura('fig-perguntas', {
    arquivo: `oficina-acerto-por-pergunta${filtro ? `-${filtro}` : ''}`,
    desenhar: (tema) => graficoBarras(tema, {
      titulo: 'Acerto por pergunta: antes × depois',
      subtitulo: `${qual} · % de respostas certas em cada mensagem do teste`,
      categorias: itens.map((it) => ({ rotulo: it.rotulo, dica: it.dica })),
      series: [{ nome: 'Antes', valores: itens.map((it) => it.pre_acerto_pct) }, { nome: 'Depois', valores: itens.map((it) => it.pos_acerto_pct) }],
      maximo: 100,
      sufixo: '%',
      larguraRotulo: 210,
    }),
    legendaTexto: 'Para cada mensagem do teste, quantos acertaram antes e depois da oficina. Passe o mouse para ver a mensagem.',
    tabela: {
      cabecalho: ['Pergunta', 'Respostas antes', 'Acerto antes', 'Respostas depois', 'Acerto depois', '"Não sei" antes', '"Não sei" depois'],
      linhas: itens.map((it) => [it.rotulo, fmtInt(it.pre_respostas), fmtPct(it.pre_acerto_pct), fmtInt(it.pos_respostas), fmtPct(it.pos_acerto_pct), fmtInt(it.pre_nao_sei), fmtInt(it.pos_nao_sei)]),
    },
  });

  const pares = rel.participantes.filter((p) => p.pre_pct !== null && p.pos_pct !== null)
    .sort((a, b) => (b.ganho_pct - a.ganho_pct) || a.oficina.localeCompare(b.oficina) || a.participante - b.participante);
  if (!pares.length) {
    figuraVazia('fig-participantes', 'Ninguém fez os dois testes ainda.');
  } else {
    montarFigura('fig-participantes', {
      arquivo: `oficina-antes-depois-por-pessoa${filtro ? `-${filtro}` : ''}`,
      desenhar: (tema) => graficoHalteres(tema, {
        titulo: 'Acerto de cada participante: antes → depois',
        subtitulo: `${qual} · ${fmtInt(pares.length)} pessoas com os dois testes, ordenadas pelo ganho`,
        pessoas: pares,
      }),
      legendaTexto: 'Cada linha é um participante (pelo número do cartão). Ponto azul: antes; laranja: depois.',
      tabela: {
        cabecalho: ['Participante', 'Antes', 'Depois', 'Ganho (pontos)', 'SUS'],
        linhas: pares.map((p) => [`${p.oficina} · nº ${p.participante}`, fmtPct(p.pre_pct), fmtPct(p.pos_pct), fmtNum(p.ganho_pct), fmtNum(p.sus)]),
      },
    });
  }

  const notas = rel.participantes.map((p) => p.sus).filter((n) => n !== null);
  if (!notas.length) {
    figuraVazia('fig-sus', 'Ninguém respondeu o questionário SUS ainda.');
  } else {
    montarFigura('fig-sus', {
      arquivo: `oficina-sus${filtro ? `-${filtro}` : ''}`,
      desenhar: (tema) => graficoSus(tema, {
        titulo: 'Usabilidade do app (questionário SUS)',
        subtitulo: `${qual} · ${fmtInt(notas.length)} respostas`,
        notas,
        media: r.media_sus,
      }),
      legendaTexto: 'Quantas pessoas deram cada faixa de nota. A linha tracejada marca 68, a média de referência do SUS.',
      tabela: {
        cabecalho: ['Faixa de nota', 'Pessoas'],
        linhas: Array.from({ length: 10 }, (_, i) => [`${i * 10} a ${i === 9 ? 100 : i * 10 + 9}`,
          fmtInt(notas.filter((n) => (i === 9 ? n >= 90 : n >= i * 10 && n < i * 10 + 10)).length)]),
      },
    });
  }
}

async function carregarOficina() {
  const aviso = document.getElementById('oficina-aviso');
  const conteudo = document.getElementById('oficina-conteudo');
  const filtro = filtroAtual();
  try {
    const res = await pedir(`/oficina/relatorio${filtro ? `?oficina=${encodeURIComponent(filtro)}` : ''}`);
    mostrarOficina(await res.json(), filtro);
    aviso.hidden = true;
    conteudo.hidden = false;
  } catch (err) {
    aviso.textContent = err.status === 503
      ? `Os resultados das oficinas não estão disponíveis: ${err.message} Veja o quadro "Banco de dados", no topo.`
      : err.message;
    aviso.hidden = false;
    conteudo.hidden = true;
  }
}

// ---------------------------------------------------------------------------
// Banco de dados: conferência da configuração do Supabase (/diagnostico)
// ---------------------------------------------------------------------------
const SITUACOES = {
  ok: { icone: '✅', nome: 'Certo' },
  aviso: { icone: '⚠️', nome: 'Atenção' },
  erro: { icone: '❌', nome: 'Corrigir' },
};

function mostrarBanco(diag) {
  const resumo = document.getElementById('banco-resumo');
  const detalhes = document.getElementById('banco-detalhes');
  const lista = document.getElementById('banco-lista');
  const oficinas = diag.oficinas_ativas.length
    ? `Oficinas ativas: ${diag.oficinas_ativas.join(', ')}.`
    : 'Nenhuma oficina ativa cadastrada.';
  if (diag.pronto) {
    resumo.className = 'banco-resumo-ok';
    resumo.textContent = `✅ Tudo pronto: ${diag.banco === 'supabase' ? 'Supabase conectado' : 'banco conferido'}. ${oficinas}`;
  } else {
    const n = diag.verificacoes.filter((v) => v.situacao === 'erro').length;
    resumo.className = 'banco-resumo-erro';
    resumo.textContent = `❌ ${n === 1 ? 'Falta corrigir 1 coisa' : `Faltam corrigir ${n} coisas`} antes da oficina. Veja abaixo o que fazer.`;
  }
  lista.replaceChildren(...diag.verificacoes.map((v) => {
    const s = SITUACOES[v.situacao] || SITUACOES.aviso;
    const li = document.createElement('li');
    li.className = `situacao-${v.situacao}`;
    const icone = document.createElement('span');
    icone.className = 'icone';
    icone.setAttribute('aria-hidden', 'true');
    icone.textContent = s.icone;
    const titulo = document.createElement('strong');
    titulo.textContent = `${v.titulo} — ${s.nome}`;
    const detalhe = document.createElement('span');
    detalhe.className = 'detalhe';
    detalhe.textContent = v.detalhe;
    li.append(icone, titulo, detalhe);
    return li;
  }));
  detalhes.hidden = false;
  detalhes.open = !diag.pronto; // com problema, a lista já vem aberta
}

async function carregarBanco() {
  const resumo = document.getElementById('banco-resumo');
  try {
    mostrarBanco(await (await pedir('/diagnostico')).json());
  } catch (err) {
    document.getElementById('banco-detalhes').hidden = true;
    resumo.className = 'banco-resumo-erro';
    resumo.textContent = err.status === 404
      ? '⚠️ O servidor ainda não tem a conferência do banco: publique a versão nova no Render.'
      : `⚠️ Não foi possível conferir o banco agora: ${err.message}`;
  }
}

// ---------------------------------------------------------------------------
// Entrar, atualizar, sair
// ---------------------------------------------------------------------------
async function carregarTudo() {
  const erro = document.getElementById('erro');
  erro.textContent = '';
  const res = await pedir('/estatisticas'); // senha errada: para aqui
  const uso = await res.json();
  mostrarUso(uso);
  mostrarPrecisao(uso.concordancia);
  document.getElementById('entrar').hidden = true;
  document.getElementById('painel').hidden = false;
  if (!materialOficina) {
    try {
      materialOficina = await (await fetch('../dados/oficina.json')).json();
    } catch (e) { /* sem os nomes das perguntas: usa o id */ }
  }
  await Promise.all([carregarBanco(), carregarOficina()]);
  document.getElementById('atualizado').textContent = `Atualizado às ${new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`;
}

async function entrar(ev) {
  ev.preventDefault();
  const botao = ev.target.querySelector('button[type="submit"]');
  senha = document.getElementById('senha').value.trim();
  botao.disabled = true;
  botao.textContent = '⏳ Entrando...';
  try {
    await carregarTudo();
    if (document.getElementById('lembrar').checked) sessionStorage.setItem(CHAVE_SENHA, senha);
    document.getElementById('senha').value = '';
  } catch (err) {
    senha = '';
    document.getElementById('erro').textContent = err.message;
  } finally {
    botao.disabled = false;
    botao.textContent = 'Entrar';
  }
}

function sair() {
  senha = '';
  sessionStorage.removeItem(CHAVE_SENHA);
  document.getElementById('painel').hidden = true;
  document.getElementById('entrar').hidden = false;
  document.getElementById('senha').focus();
}

// Troca de tema claro/escuro do sistema: redesenha os gráficos com as cores certas
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
  for (const [id, { desenhar }] of Object.entries(figuras)) {
    const area = document.querySelector(`#${id} .grafico-svg`);
    if (area) area.replaceChildren(desenhar(temaDaTela()));
  }
});

document.getElementById('entrar').addEventListener('submit', entrar);
document.getElementById('btn-sair').addEventListener('click', sair);
document.getElementById('btn-atualizar').addEventListener('click', () => carregarTudo().catch((err) => alert(err.message)));
document.getElementById('filtro').addEventListener('submit', (ev) => { ev.preventDefault(); carregarOficina(); });
document.querySelectorAll('[data-csv]').forEach((b) => b.addEventListener('click', () => baixarCsv(b)));

const guardada = sessionStorage.getItem(CHAVE_SENHA);
if (guardada) {
  senha = guardada;
  carregarTudo().catch((err) => {
    senha = '';
    sessionStorage.removeItem(CHAVE_SENHA);
    document.getElementById('erro').textContent = err.message;
  });
}
