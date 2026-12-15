// O número da versão fica em js/versao.js (o mesmo arquivo que a página usa)
importScripts('./js/versao.js');
const CACHE_NAME = `escudo-digital-${VERSAO_APP}`;
const FONT_CACHE = 'escudo-digital-fontes-v1';
const SHARE_CACHE = 'escudo-digital-compartilhado';
const ASSETS_TO_CACHE = [
  './',
  './index.html',
  './css/estilo.css',
  './js/versao.js',
  './js/base.js',
  './js/voz.js',
  './js/navegacao.js',
  './js/simulador.js',
  './js/golpe-semana.js',
  './js/conquistas.js',
  './js/contato.js',
  './js/alerta-local.js',
  './js/detetive.js',
  './js/tarja.js',
  './js/oficina.js',
  './js/instalar.js',
  './dados/cenarios.json',
  './dados/oficina.json',
  './dados/golpe-da-semana.json',
  './manifest.json',
  './icon.svg',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png',
  './icons/qr-app.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS_TO_CACHE))
  );
  self.skipWaiting();
});

// A página pergunta a versão deste service worker (aviso de "versão nova")
self.addEventListener('message', (event) => {
  if (event.data && event.data.tipo === 'versao' && event.ports[0]) {
    event.ports[0].postMessage({ versao: VERSAO_APP });
  }
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((k) => k !== CACHE_NAME && k !== FONT_CACHE && k !== SHARE_CACHE)
          .map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

// Guarda uma cópia da resposta (só respostas válidas do próprio site)
function putInCache(request, response) {
  if (response && response.ok && response.type === 'basic') {
    const copy = response.clone();
    caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
  }
  return response;
}

// Recebe o print ou texto compartilhado pelo menu "Compartilhar" do celular
// (ex.: WhatsApp → Compartilhar → Escudo 60+), guarda e abre o Detetive.
async function receberCompartilhamento(request) {
  const destino = new URL('./index.html?compartilhado=1', self.registration.scope).href;
  try {
    const form = await request.formData();
    const cache = await caches.open(SHARE_CACHE);
    const base = self.registration.scope;
    await cache.delete(new URL('compartilhado/print', base).href);

    const arquivo = form.get('print');
    if (arquivo && typeof arquivo !== 'string' && arquivo.size > 0) {
      await cache.put(
        new URL('compartilhado/print', base).href,
        new Response(arquivo, { headers: { 'Content-Type': arquivo.type || 'image/jpeg' } })
      );
    }

    const texto = {
      title: String(form.get('title') || ''),
      text: String(form.get('text') || ''),
      url: String(form.get('url') || ''),
    };
    await cache.put(
      new URL('compartilhado/texto', base).href,
      new Response(JSON.stringify(texto), { headers: { 'Content-Type': 'application/json' } })
    );
  } catch (_) {
    // Se algo falhar, o app abre o Detetive mesmo assim
  }
  return Response.redirect(destino, 303);
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  if (request.method === 'POST' && url.href === new URL('./compartilhar', self.registration.scope).href) {
    event.respondWith(receberCompartilhamento(request));
    return;
  }

  if (request.method !== 'GET') return;

  // Fonte de letra (Google Fonts): guarda uma cópia para o app ficar igual sem internet
  if (url.origin === 'https://fonts.googleapis.com' || url.origin === 'https://fonts.gstatic.com') {
    event.respondWith(
      caches.open(FONT_CACHE).then((cache) =>
        cache.match(request).then((cached) => {
          const network = fetch(request)
            .then((response) => {
              // Respostas "opacas" (status 0) também valem aqui: são poucos arquivos
              if (response && (response.ok || response.type === 'opaque')) {
                cache.put(request, response.clone());
              }
              return response;
            })
            .catch(() => cached || Response.error());
          return cached || network;
        })
      )
    );
    return;
  }

  // API (/analisar, /falar) e outros domínios: o navegador cuida normalmente
  if (url.origin !== self.location.origin) return;

  // Página, estilos, código e cenários: busca primeiro na internet, para sempre
  // receber a versão nova (e todos os arquivos da MESMA versão). Sem conexão,
  // usa a cópia guardada.
  const isPage = request.mode === 'navigate';
  if (isPage || /\.(html|css|js|json)$/.test(url.pathname)) {
    event.respondWith(
      fetch(request)
        .then((response) => putInCache(request, response))
        .catch(() =>
          caches.match(request).then((cached) =>
            cached || (isPage ? caches.match('./index.html') : Response.error())
          )
        )
    );
    return;
  }

  // Demais arquivos (ícones): responde rápido com a cópia guardada
  // e atualiza a cópia em segundo plano.
  event.respondWith(
    caches.match(request).then((cached) => {
      const network = fetch(request)
        .then((response) => putInCache(request, response))
        .catch(() => cached || Response.error());
      return cached || network;
    })
  );
});
