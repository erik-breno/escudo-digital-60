// Escudo Digital 60+ — contato de confiança
// Carregado pelo index.html (a ordem dos <script> importa: base.js primeiro).

// ==========================================
// CONTATO DE CONFIANÇA (guardado só neste celular)
// ==========================================
function normalizePhone(raw) {
  let digits = String(raw || '').replace(/\D/g, '');
  if (digits.startsWith('00')) digits = digits.slice(2);
  if (digits.startsWith('0')) digits = digits.slice(1); // ex.: 0 93 99123-4567
  if (digits.length === 10 || digits.length === 11) digits = '55' + digits;
  if (digits.startsWith('55') && (digits.length === 12 || digits.length === 13)) return digits;
  return null;
}

function formatPhone(digits) {
  const local = digits.slice(2);
  const ddd = local.slice(0, 2);
  const num = local.slice(2);
  return num.length === 9
    ? `(${ddd}) ${num.slice(0, 5)}-${num.slice(5)}`
    : `(${ddd}) ${num.slice(0, 4)}-${num.slice(4)}`;
}

function getTrustedContact() {
  const c = loadState().trustedContact;
  if (c && typeof c.name === 'string' && normalizePhone(c.phone)) {
    return { name: c.name, phone: normalizePhone(c.phone) };
  }
  return null;
}

function whatsappLink(phone, text) {
  return `https://wa.me/${phone}${text ? `?text=${encodeURIComponent(text)}` : ''}`;
}

function renderTrustedContact() {
  const contact = getTrustedContact();
  const view = document.getElementById('trusted-view');
  const form = document.getElementById('trusted-form');
  document.getElementById('trusted-error').classList.add('hidden');

  if (contact) {
    document.getElementById('trusted-name-label').textContent = contact.name;
    const call = document.getElementById('trusted-call');
    call.href = `tel:+${contact.phone}`;
    call.textContent = `📞 Ligar para ${contact.name}`;
    call.setAttribute('aria-label', `Ligar para ${contact.name}, ${formatPhone(contact.phone)}`);
    const wa = document.getElementById('trusted-whatsapp');
    wa.href = whatsappLink(contact.phone, 'Oi! Recebi uma mensagem estranha e queria sua ajuda para ver se é golpe.');
    wa.textContent = `💬 Mandar mensagem para ${contact.name}`;
    view.classList.remove('hidden');
    form.classList.add('hidden');
  } else {
    view.classList.add('hidden');
    form.classList.remove('hidden');
    document.getElementById('trusted-remove').classList.add('hidden');
  }
}

function editTrustedContact() {
  const contact = getTrustedContact();
  document.getElementById('trusted-name').value = contact ? contact.name : '';
  document.getElementById('trusted-phone').value = contact ? formatPhone(contact.phone) : '';
  document.getElementById('trusted-view').classList.add('hidden');
  document.getElementById('trusted-form').classList.remove('hidden');
  document.getElementById('trusted-remove').classList.toggle('hidden', !contact);
  document.getElementById('trusted-name').focus();
}

function saveTrustedContact(event) {
  event.preventDefault();
  const name = document.getElementById('trusted-name').value.trim().slice(0, 40);
  const phone = normalizePhone(document.getElementById('trusted-phone').value);
  const error = document.getElementById('trusted-error');

  if (!name) {
    error.textContent = 'Escreva o nome da pessoa.';
    error.classList.remove('hidden');
    document.getElementById('trusted-name').focus();
    return;
  }
  if (!phone) {
    error.textContent = 'Telefone inválido. Escreva com DDD, por exemplo: (93) 99123-4567.';
    error.classList.remove('hidden');
    document.getElementById('trusted-phone').focus();
    return;
  }

  saveState({ trustedContact: { name, phone } });
  renderTrustedContact();
  // Veio do resultado do Detetive? Volta para lá, já com os botões do contato
  if (voltarAoResultadoDoDetetive()) return;
  document.getElementById('trusted-call').focus();
}

function removeTrustedContact() {
  saveState({ trustedContact: null });
  document.getElementById('trusted-name').value = '';
  document.getElementById('trusted-phone').value = '';
  renderTrustedContact();
}
