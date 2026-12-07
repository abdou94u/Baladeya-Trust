/* Baladiya-Trust — application web (vanilla JS, aucun build).
 *
 * Le jeton JWT vit dans localStorage. Chaque appel passe par `api()` qui
 * rafraîchit le jeton une fois en cas de 401. Les rôles sont vérifiés côté
 * serveur ; l'interface ne fait que masquer les actions interdites.
 */
'use strict';

const LS = { access: 'bt.access', refresh: 'bt.refresh' };

const STATUS = {
  PROPOSED: { label: 'Proposé', cls: 'proposed' },
  FUNDED: { label: 'Financé', cls: 'funded' },
  IN_PROGRESS: { label: 'En travaux', cls: 'progress' },
  BLOCKED: { label: 'Bloqué', cls: 'blocked' },
  DONE: { label: 'Terminé', cls: 'done' },
};

const CATS = {
  voirie: { label: 'Voirie', icon: '🛣️' },
  education: { label: 'Éducation', icon: '🏫' },
  eclairage: { label: 'Éclairage', icon: '💡' },
  dechets: { label: 'Déchets', icon: '🗑️' },
  eau: { label: 'Eau', icon: '💧' },
  autre: { label: 'Autre', icon: '📌' },
};

const ROLES = {
  CITIZEN: 'Citoyen',
  AUDITOR: 'Auditeur',
  ADMIN: 'Administrateur',
  AGENT: 'Agent automatique',
};

const PAGE_META = {
  overview: { title: "Vue d'ensemble", sub: 'Budget participatif municipal · données en direct' },
  projects: { title: 'Projets', sub: 'Propositions, votes et avancement des chantiers' },
  new: { title: 'Nouveau projet', sub: 'Déposer une proposition dans votre municipalité' },
  audit: { title: 'Audit & anomalies', sub: 'Règles 20 %, IsolationForest et traces de l’agent' },
  ledger: { title: 'Registre', sub: 'Chaîne de hachages, reçus EVM et vérification' },
  agent: { title: 'Agent LangGraph', sub: 'Audit automatisé, politique et décision' },
  profile: { title: 'Mon profil', sub: 'Compte, rôle et enveloppe municipale' },
};

const S = {
  token: localStorage.getItem(LS.access) || '',
  refresh: localStorage.getItem(LS.refresh) || '',
  me: null,
  municipalities: [],
  summary: [],
  feed: [],
  filters: { municipality: '', category: '', status: '', q: '' },
  detail: null,
  projects: [],
  budgets: {},
  sse: null,
  refreshTimer: null,
};

const $ = (id) => document.getElementById(id);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

function esc(value) {
  return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[ch]));
}

function fmt(value, digits) {
  const n = Number(value);
  if (!Number.isFinite(n)) return '0';
  return n.toLocaleString('fr-FR', { maximumFractionDigits: digits === undefined ? 1 : digits });
}

function tnd(value) { return fmt(value, 1) + ' TND'; }
function pct(value) { return fmt(value, 1) + ' %'; }

function dt(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString('fr-FR', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' });
}

function timeAgo(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  const seconds = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
  if (seconds < 60) return 'à l’instant';
  if (seconds < 3600) return Math.floor(seconds / 60) + ' min';
  if (seconds < 86400) return Math.floor(seconds / 3600) + ' h';
  return Math.floor(seconds / 86400) + ' j';
}

function shortHash(hash) {
  const text = String(hash || '');
  return text.length > 20 ? text.slice(0, 10) + '…' + text.slice(-6) : text;
}

function statusPill(status) {
  const meta = STATUS[status] || { label: status || '—', cls: 'done' };
  return '<span class="pill ' + meta.cls + '">' + esc(meta.label) + '</span>';
}

function severityPill(severity) {
  const key = String(severity || '').toLowerCase();
  const label = SEVERITIES[String(severity || '').toUpperCase()] || severity || '-';
  return '<span class="pill ' + esc(key) + '">' + esc(label) + '</span>';
}

function catLabel(category) {
  return (CATS[category] || {}).label || category || '—';
}

function catIcon(category) {
  return (CATS[category] || {}).icon || '📌';
}

function role() { return S.me ? S.me.role : null; }
function hasRole() { return Array.prototype.slice.call(arguments).indexOf(role()) !== -1; }
function canPropose() { return hasRole('CITIZEN', 'AUDITOR', 'ADMIN'); }
function canAudit() { return hasRole('AUDITOR', 'ADMIN'); }
function canAgent() { return hasRole('AUDITOR', 'ADMIN', 'AGENT'); }
function canTelemetry() { return hasRole('ADMIN', 'AUDITOR', 'AGENT'); }
function isAdmin() { return role() === 'ADMIN'; }
function myMunicipality() { return S.me && S.me.citizen ? S.me.citizen.municipality : null; }

function skeleton() {
  return '<div class="card"><div class="loading-row"><div class="spinner"></div>Chargement…</div></div>';
}

function emptyBox(title, text) {
  return '<div class="empty"><b>' + esc(title) + '</b><span>' + esc(text || '') + '</span></div>';
}

function errorCard(error) {
  return '<div class="card"><div class="empty"><b>Impossible de charger cette page</b>' +
    '<span>' + esc(error && error.message ? error.message : String(error)) + '</span>' +
    '<button class="btn btn-ghost" onclick="route()">Réessayer</button></div></div>';
}

function restrictedCard(title, text) {
  return '<div class="restricted"><div class="big">🔒</div><h2>' + esc(title) + '</h2><p>' + esc(text) + '</p></div>';
}

function setPageTitle(title, sub) {
  const titleEl = $('pageTitle');
  const subEl = $('pageSub');
  if (titleEl) titleEl.textContent = title;
  if (subEl) subEl.textContent = sub || '';
}

function toast(message, kind) {
  const box = $('toasts');
  if (!box) return;
  const el = document.createElement('div');
  el.className = 'toast ' + (kind || 'info');
  el.innerHTML = '<span class="toast-dot"></span><div>' + esc(message) + '</div>';
  box.appendChild(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 320); }, 4500);
}

function setBusy(form, busy, label) {
  if (!form) return;
  const btn = form.querySelector('button[type="submit"]');
  if (!btn) return;
  if (busy) {
    btn.dataset.label = btn.textContent;
    btn.disabled = true;
    btn.textContent = label || 'En cours…';
  } else {
    btn.disabled = false;
    if (btn.dataset.label) btn.textContent = btn.dataset.label;
  }
}

function errorMessage(data, statusCode) {
  if (!data) return 'Erreur HTTP ' + statusCode;
  if (typeof data === 'string') return data;
  if (data.error) return data.error;
  if (data.detail) return data.detail;
  const parts = [];
  Object.keys(data).forEach((key) => {
    const value = data[key];
    const text = Array.isArray(value) ? value.join(' ') : (typeof value === 'object' ? JSON.stringify(value) : String(value));
    parts.push(key === 'non_field_errors' ? text : key + ' : ' + text);
  });
  return parts.join(' · ') || ('Erreur HTTP ' + statusCode);
}

async function tryRefresh() {
  if (!S.refresh) return false;
  try {
    const res = await fetch('/api/auth/refresh/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh: S.refresh }),
    });
    if (!res.ok) return false;
    const data = await res.json();
    S.token = data.access;
    localStorage.setItem(LS.access, S.token);
    return true;
  } catch (_) {
    return false;
  }
}

async function api(path, options) {
  const opts = Object.assign({}, options || {});
  opts.headers = Object.assign({}, opts.headers || {});
  if (S.token) opts.headers.Authorization = 'Bearer ' + S.token;
  if (opts.body && typeof opts.body !== 'string') {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(opts.body);
  }
  let res = await fetch(path, opts);
  if (res.status === 401 && path.indexOf('/api/auth/') !== 0) {
    const refreshed = S.refresh ? await tryRefresh() : false;
    if (refreshed) {
      opts.headers.Authorization = 'Bearer ' + S.token;
      res = await fetch(path, opts);
    }
    if (res.status === 401) {
      // Jeton expiré et rafraîchissement impossible : retour à la connexion
      // plutôt qu'un écran d'erreur sans issue.
      handleExpiredSession();
    }
  }
  const text = await res.text();
  let data = null;
  if (text) {
    try { data = JSON.parse(text); } catch (_) { data = text; }
  }
  if (!res.ok) {
    const err = new Error(errorMessage(data, res.status));
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

function handleExpiredSession() {
  if (!S.token && !S.me) return;
  clearSession();
  S.me = null;
  S.feed = [];
  S.detail = null;
  S.budgets = {};
  if (S.sse) { S.sse.close(); S.sse = null; }
  showAuth();
  showAuthError('Votre session a expiré (base réinitialisée ou jeton périmé). Reconnectez-vous.');
}

async function getBudget(code) {
  if (!code) return null;
  if (!S.budgets[code]) {
    S.budgets[code] = await api('/api/municipalities/' + encodeURIComponent(code) + '/budget/');
  }
  return S.budgets[code];
}

/* ------------------------------------------------------------------ auth */
function saveSession(data) {
  S.token = data.access;
  S.refresh = data.refresh;
  localStorage.setItem(LS.access, S.token);
  localStorage.setItem(LS.refresh, S.refresh);
}

function clearSession() {
  S.token = '';
  S.refresh = '';
  localStorage.removeItem(LS.access);
  localStorage.removeItem(LS.refresh);
}

function showAuthError(message) {
  const box = $('authError');
  if (!box) return;
  if (!message) { box.classList.add('hidden'); box.textContent = ''; return; }
  box.textContent = message;
  box.classList.remove('hidden');
}

function fillMunicipalitySelect(select, includeAll, allLabel) {
  if (!select) return;
  const current = select.value;
  const rows = ['<option value="">' + esc(allLabel || 'Toutes les municipalités') + '</option>']
    .concat(S.municipalities.map((m) => '<option value="' + esc(m.code) + '">' + esc(m.code + ' — ' + m.name) + '</option>'));
  if (!includeAll) rows.shift();
  select.innerHTML = rows.join('');
  if (current) select.value = current;
}

function switchAuthTab(tab) {
  const login = $('loginForm');
  const register = $('registerForm');
  const title = $('authTitle');
  const sub = $('authSub');
  $$('.auth-tab').forEach((btn) => btn.classList.toggle('active', btn.getAttribute('data-auth-tab') === tab));
  showAuthError('');
  if (tab === 'register') {
    login.classList.add('hidden');
    register.classList.remove('hidden');
    if (title) title.textContent = 'Créer un compte';
    if (sub) sub.textContent = 'Un compte citoyen, rattaché à une municipalité.';
  } else {
    register.classList.add('hidden');
    login.classList.remove('hidden');
    if (title) title.textContent = 'Connexion';
    if (sub) sub.textContent = 'Accédez à votre espace citoyen, auditeur ou administrateur.';
  }
}

async function login(username, password, form) {
  showAuthError('');
  setBusy(form, true, 'Connexion…');
  try {
    const data = await api('/api/auth/token/', { method: 'POST', body: { username: username, password: password } });
    saveSession(data);
    S.me = await api('/api/auth/me/');
    enterApp();
    toast('Bienvenue ' + S.me.username + ' · ' + (ROLES[S.me.role] || S.me.role), 'ok');
  } catch (err) {
    showAuthError(err.message);
  } finally {
    setBusy(form, false);
  }
}

async function register(payload, form) {
  showAuthError('');
  setBusy(form, true, 'Création…');
  try {
    const data = await api('/api/auth/register/', { method: 'POST', body: payload });
    saveSession(data);
    S.me = await api('/api/auth/me/');
    enterApp();
    toast('Compte créé · bienvenue ' + S.me.username, 'ok');
  } catch (err) {
    showAuthError(err.message);
  } finally {
    setBusy(form, false);
  }
}

function bindAuth() {
  $$('.auth-tab').forEach((btn) => btn.addEventListener('click', () => switchAuthTab(btn.getAttribute('data-auth-tab'))));
  const loginForm = $('loginForm');
  const registerForm = $('registerForm');
  loginForm.addEventListener('submit', (event) => {
    event.preventDefault();
    login(loginForm.username.value.trim(), loginForm.password.value, loginForm);
  });
  registerForm.addEventListener('submit', (event) => {
    event.preventDefault();
    register({
      username: registerForm.username.value.trim(),
      password: registerForm.password.value,
      municipality: registerForm.municipality.value,
    }, registerForm);
  });
}

function showAuth() {
  $('boot').classList.add('hidden');
  $('app').classList.add('hidden');
  $('auth').classList.remove('hidden');
  switchAuthTab('login');
}

function enterApp() {
  $('boot').classList.add('hidden');
  $('auth').classList.add('hidden');
  $('app').classList.remove('hidden');
  renderUserChip();
  buildNav();
  startSSE();
  if (!location.hash) history.replaceState(null, '', '#/overview');
  route();
}

function renderUserChip() {
  const chip = $('userChip');
  if (!chip || !S.me) return;
  const name = S.me.username || '';
  const label = ROLES[S.me.role] || S.me.role || '';
  chip.innerHTML = '<div class="avatar">' + esc(name.slice(0, 2)) + '</div>' +
    '<div class="user-meta"><b>' + esc(name) + '</b><span>' + esc(label) + '</span></div>';
}

function buildNav() {
  const items = [
    { id: 'overview', label: "Vue d'ensemble", icon: '◉' },
    { id: 'projects', label: 'Projets', icon: '▤' },
    { id: 'new', label: 'Nouveau projet', icon: '＋', show: canPropose() },
    { id: 'audit', label: 'Audit & anomalies', icon: '⚠', show: canAudit() },
    { id: 'ledger', label: 'Registre', icon: '⛓' },
    { id: 'agent', label: 'Agent', icon: '✦', show: canAgent() },
    { id: 'profile', label: 'Mon profil', icon: '◍' },
  ];
  $('nav').innerHTML = items.filter((item) => item.show !== false).map((item) =>
    '<a class="nav-link" href="#/' + item.id + '" data-nav="' + item.id + '">' +
    '<span class="nav-icon">' + item.icon + '</span><span>' + esc(item.label) + '</span></a>'
  ).join('');
}

function logout() {
  clearSession();
  S.me = null;
  S.feed = [];
  S.detail = null;
  S.budgets = {};
  if (S.sse) { S.sse.close(); S.sse = null; }
  history.replaceState(null, '', location.pathname);
  showAuth();
  toast('Vous êtes déconnecté.', 'info');
}

/* ---------------------------------------------------------------- routing */
function parseHash() {
  const raw = location.hash.replace(/^#\/?/, '');
  const parts = raw.split('/').filter(Boolean);
  return { view: parts[0] || 'overview', code: parts[1] || null };
}

function go(path) {
  const target = '#/' + String(path || 'overview').replace(/^#?\/?/, '');
  if (location.hash === target) route(); else location.hash = target;
}

function route() {
  if (!S.me) return;
  const parsed = parseHash();
  const view = parsed.view;
  const code = parsed.code;

  if (view === 'new' && !canPropose()) { go('overview'); return; }
  if (view === 'audit' && !canAudit()) { go('overview'); return; }
  if (view === 'agent' && !canAgent()) { go('overview'); return; }

  const active = view === 'projects' && code ? 'projects' : view;
  $$('#nav .nav-link').forEach((link) => link.classList.toggle('active', link.getAttribute('data-nav') === active));

  const meta = PAGE_META[view] || PAGE_META.overview;
  setPageTitle(view === 'projects' && code ? 'Fiche projet' : meta.title, view === 'projects' && code ? code : meta.sub);

  const host = $('view');
  host.innerHTML = skeleton();
  window.scrollTo({ top: 0, behavior: 'smooth' });

  const jobs = {
    overview: renderOverview,
    projects: () => (code ? renderProjectDetail(code) : renderProjects()),
    new: renderNewProject,
    audit: renderAudit,
    ledger: renderLedger,
    agent: renderAgent,
    profile: renderProfile,
  };
  const job = jobs[view] || renderOverview;
  Promise.resolve().then(job).catch((err) => {
    host.innerHTML = errorCard(err);
    toast(err.message, 'bad');
  });
}

function refreshCurrent() {
  const parsed = parseHash();
  if (parsed.view === 'overview') return renderOverview();
  if (parsed.view === 'projects' && parsed.code) return renderProjectDetail(parsed.code);
  if (parsed.view === 'projects') return renderProjects();
  if (parsed.view === 'ledger') return renderLedger();
  if (parsed.view === 'audit') return renderAudit();
  if (parsed.view === 'agent') return renderAgent();
  return null;
}

/* ------------------------------------------------------------------- SSE */
function setLive(on) {
  const dot = $('liveDot');
  const text = $('liveText');
  if (dot) dot.classList.toggle('on', !!on);
  if (text) text.textContent = on ? 'SSE connecté' : 'SSE reconnexion…';
}

function startSSE() {
  if (S.sse) S.sse.close();
  const es = new EventSource('/api/events/');
  S.sse = es;
  es.onopen = () => setLive(true);
  es.onerror = () => setLive(false);
  ['vote', 'anomaly', 'agent', 'settle', 'proposal', 'telemetry', 'status', 'approval'].forEach((name) => {
    es.addEventListener(name, (event) => {
      try {
        const data = JSON.parse(event.data);
        mergeFeed([data]);
        if (parseHash().view === 'overview') renderFeed();
        scheduleRefresh(data);
      } catch (_) { /* événement illisible : ignoré */ }
    });
  });
}

function scheduleRefresh(event) {
  const active = document.activeElement;
  const typing = active && ['INPUT', 'TEXTAREA', 'SELECT'].indexOf(active.tagName) !== -1;
  if (typing) {
    toast('Nouvel événement : ' + eventSummary(event), 'info');
    return;
  }
  S.budgets = {};
  clearTimeout(S.refreshTimer);
  S.refreshTimer = setTimeout(() => { refreshCurrent(); }, 600);
}

const FEED_TYPES = {
  vote: 'Vote', anomaly: 'Anomalie', agent: 'Agent', settle: 'Règlement',
  proposal: 'Proposition', telemetry: 'Télémétrie', status: 'Statut', approval: 'Approbation',
};
const SEVERITIES = { CRITICAL: 'Critique', HIGH: 'Élevée', MEDIUM: 'Moyenne', LOW: 'Faible' };
const ANOMALY_KINDS = { PROGRESS_LAG: "Retard d'avancement", SYBIL: 'Concentration de votes' };

function anomalyKind(kind) {
  if (!kind) return 'anomalie';
  return ANOMALY_KINDS[kind] || String(kind).toLowerCase().replace(/_/g, ' ');
}

function eventSummary(event) {
  const payload = event.payload || {};
  const type = event.type || 'event';
  if (type === 'vote') return (payload.voter || 'Un citoyen') + ' a voté ' + tnd(payload.amount_tnd) + ' sur ' + payload.project;
  if (type === 'settle') return 'Tranche ancrée ' + tnd(payload.matching_tnd) + ' · ' + payload.project;
  if (type === 'anomaly') return (SEVERITIES[payload.severity] || payload.severity || '') + ' · ' + anomalyKind(payload.type) + ' · ' + payload.project;
  if (type === 'proposal') return 'Nouvelle proposition ' + payload.project + (payload.title ? ' · ' + payload.title : '');
  if (type === 'telemetry') return 'Relevé ' + payload.metric_type + ' = ' + payload.value + ' · ' + payload.project;
  if (type === 'status') return payload.project + ' : ' + payload.from + ' → ' + payload.to;
  if (type === 'approval') return 'Règlement approuvé par ' + (payload.approved_by || 'admin') + ' · ' + payload.project;
  if (type === 'agent') return 'Agent ' + (payload.thread_id || '') + ' · ' + (payload.recommendation || '');
  return type + ' · ' + (event.municipality || '');
}

function feedKey(event) {
  return event.key || (event.type + ':' + (event.ts || '') + ':' + ((event.payload || {}).project || ''));
}

function mergeFeed(events) {
  const seen = {};
  S.feed.forEach((event) => { seen[feedKey(event)] = true; });
  events.forEach((event) => {
    const key = feedKey(event);
    if (seen[key]) return;
    seen[key] = true;
    S.feed.push(event);
  });
  S.feed.sort((a, b) => String(b.ts || '').localeCompare(String(a.ts || '')));
  if (S.feed.length > 120) S.feed.length = 120;
}

async function loadActivity() {
  try {
    const data = await api('/api/activity/?limit=40');
    mergeFeed(data.events || []);
  } catch (_) {
    /* le flux live reste disponible même si l'historique échoue */
  }
  renderFeed();
}

function renderFeed() {
  const feed = $('feed');
  if (!feed) return;
  if (!S.feed.length) {
    feed.innerHTML = emptyBox('Aucun événement pour le moment', 'Les votes, relevés et règlements apparaîtront ici en direct.');
    return;
  }
  feed.innerHTML = S.feed.slice(0, 40).map((event) => {
    const type = event.type || 'event';
    return '<div class="feed-item ' + esc(type) + '">' +
      '<div class="feed-top"><span class="feed-type">' + esc(FEED_TYPES[type] || type) + '</span>' +
      '<span class="feed-time">' + esc((event.municipality || '') + ' · ' + timeAgo(event.ts)) + '</span></div>' +
      '<div class="feed-text">' + esc(eventSummary(event)) + '</div></div>';
  }).join('');
}

/* ------------------------------------------------------- traces / reçus */
function renderTrace(steps) {
  if (!steps || !steps.length) return emptyBox('Aucune étape enregistrée', 'Lancez l’agent pour produire une trace.');
  return '<div class="trace">' + steps.map((step) => {
    const extra = Object.assign({}, step);
    delete extra.node;
    delete extra.at;
    const summary = Object.keys(extra).map((key) => key + '=' + JSON.stringify(extra[key])).join(' · ');
    return '<div class="trace-step"><div class="trace-node">' + esc(step.node || 'étape') + '</div>' +
      '<div class="trace-body"><div class="mono">' + esc(summary) + '</div>' +
      '<div class="trace-meta">' + esc(step.at || '') + '</div></div></div>';
  }).join('') + '</div>';
}

async function verifyTx(txHash, targetId) {
  const target = targetId ? $(targetId) : null;
  if (target) target.innerHTML = '<div class="loading-row"><div class="spinner"></div>Vérification…</div>';
  const [ledger, receipt] = await Promise.all([
    api('/api/ledger/verify/?tx_hash=' + encodeURIComponent(txHash)).catch((err) => Object.assign({ found: false, error: err.message }, err.data || {})),
    api('/api/blockchain/receipt/?tx_hash=' + encodeURIComponent(txHash)).catch((err) => Object.assign({ found: false, error: err.message }, err.data || {})),
  ]);
  const localOk = ledger.found && ledger.verified;
  const chainOk = ledger.chain && ledger.chain.valid;
  const onChain = receipt.found;
  const html = '<div class="verify-box ' + (localOk ? 'ok' : 'bad') + '">' +
    '<b>' + (localOk ? '✔ Entrée locale valide' : '✘ Entrée locale absente ou chaîne invalide') + '</b><br>' +
    'Chaîne locale : ' + (chainOk ? 'valide' : 'rompue') + ' · index ' + esc(ledger.entry ? ledger.entry.index : '—') + '<br>' +
    'EVM : ' + (onChain ? '<span class="ok">' + esc(receipt.status) + '</span> · bloc ' + esc(receipt.block_number) : '<span class="muted">reçu EVM indisponible (' + esc(receipt.reason || receipt.error || 'nœud arrêté') + ')</span>') + '<br>' +
    '<span class="mono">' + esc(txHash) + '</span>' +
    (receipt.contract_address ? '<br><span class="small muted">contrat ' + esc(receipt.contract_address) + ' · chain ' + esc(receipt.chain_id) + '</span>' : '') +
    '</div>';
  if (target) target.innerHTML = html; else toast(localOk ? 'Entrée valide.' : 'Entrée non vérifiée.', localOk ? 'ok' : 'bad');
}

/* ------------------------------------------------------------------ boot */
async function boot() {
  bindAuth();
  $('logoutBtn').addEventListener('click', logout);
  $('refreshBtn').addEventListener('click', () => { S.budgets = {}; refreshCurrent(); });
  window.addEventListener('hashchange', route);

  // 1. Valider d'abord le jeton mémorisé : après `seed_demo --reset`, le
  //    jeton pointe vers un utilisateur supprimé et l'API répond 401.
  let expired = false;
  if (S.token) {
    try {
      S.me = await api('/api/auth/me/');
    } catch (_) {
      // Le jeton d'accès peut avoir simplement expiré : on tente le refresh
      // avant de considérer la session perdue.
      let recovered = false;
      if (S.refresh && (await tryRefresh())) {
        try {
          S.me = await api('/api/auth/me/');
          recovered = true;
        } catch (_) { /* refresh accepté mais profil refusé */ }
      }
      if (!recovered) {
        expired = true;
        clearSession();
        S.me = null;
      }
    }
  }

  // 2. Référentiels publics (municipalités) pour l'inscription et les filtres.
  try {
    S.municipalities = await api('/api/municipalities/');
  } catch (err) {
    showAuth();
    showAuthError('Le serveur ne répond pas : ' + err.message);
    return;
  }
  fillMunicipalitySelect($('regMuni'), false);

  if (S.me) {
    enterApp();
    return;
  }
  showAuth();
  if (expired) showAuthError('Votre session a expiré (base réinitialisée ou jeton périmé). Reconnectez-vous.');
}

/* Les vues sont ajoutées ci-dessous par sections. */
/* ------------------------------------------------------- vue d'ensemble */
async function renderOverview() {
  const host = $('view');
  const [stats, summary, projects] = await Promise.all([
    api('/api/stats/'),
    api('/api/summary/'),
    api('/api/projects/'),
  ]);
  S.summary = summary;
  S.projects = projects;
  const anomalies = canAudit() ? await api('/api/anomalies/').catch(() => []) : [];

  const chainOk = stats.chain && stats.chain.valid;
  const kpis = [
    { label: 'Projets', value: fmt(stats.projects, 0), sub: fmt(stats.municipalities, 0) + ' municipalités', icon: '▤', cls: '' },
    { label: 'Votes citoyens', value: fmt(stats.votes, 0), sub: fmt(stats.citizens, 0) + ' comptes', icon: '✓', cls: 'violet' },
    { label: 'Contribution', value: fmt(stats.contributed_tnd, 0) + ' TND', sub: 'fonds citoyens', icon: '◈', cls: 'ok' },
    { label: 'Matching QF', value: fmt(stats.matching_tnd, 0) + ' TND', sub: 'abondement municipal', icon: '≈', cls: 'ok' },
    { label: 'Anomalies', value: fmt(stats.anomalies, 0), sub: 'règles + IsolationForest', icon: '⚠', cls: stats.anomalies ? 'bad' : '' },
    { label: 'Registre', value: fmt(stats.ledger_entries, 0), sub: chainOk ? 'chaîne valide' : 'chaîne rompue', icon: '⛓', cls: chainOk ? 'ok' : 'bad' },
  ];

  const statusRows = Object.keys(STATUS).map((key) => ({
    key: key,
    label: STATUS[key].label,
    count: Number(stats.status_counts[key] || 0),
  }));
  const statusMax = Math.max(1, ...statusRows.map((row) => row.count));
  const statusBars = statusRows.map((row) =>
    '<div class="bar-row"><span class="bar-label">' + esc(row.label) + '</span>' +
    '<div class="bar-track"><div class="bar-fill ' + (row.key === 'BLOCKED' ? 'warn' : row.key === 'PROPOSED' ? 'violet' : '') + '" style="width:' + Math.round(100 * row.count / statusMax) + '%"></div></div>' +
    '<span class="bar-value">' + row.count + '</span></div>'
  ).join('');

  const catRows = Object.keys(stats.category_counts || {}).map((key) => ({ key: key, count: Number(stats.category_counts[key] || 0) }))
    .sort((a, b) => b.count - a.count).slice(0, 6);
  const catMax = Math.max(1, ...catRows.map((row) => row.count));
  const catBars = catRows.map((row) =>
    '<div class="bar-row"><span class="bar-label">' + esc(catIcon(row.key) + ' ' + catLabel(row.key)) + '</span>' +
    '<div class="bar-track"><div class="bar-fill" style="width:' + Math.round(100 * row.count / catMax) + '%"></div></div>' +
    '<span class="bar-value">' + row.count + '</span></div>'
  ).join('');

  const topRows = (stats.top_projects || []).map((project, index) =>
    '<div class="top-item" data-project="' + esc(project.code) + '">' +
    '<span class="top-rank">' + (index + 1) + '</span>' +
    '<div class="top-main"><b>' + esc(project.title) + '</b><span>' + esc(project.code + ' · ' + project.municipality_code) + '</span></div>' +
    '<div class="top-amount"><b>' + tnd(project.contributed_tnd) + '</b><span>matching ' + tnd(project.matching_tnd) + '</span></div></div>'
  ).join('') || emptyBox('Aucun projet', 'Déposez la première proposition.');

  const anomalyRows = anomalies.slice(0, 5).map((row) =>
    '<div class="top-item" data-project="' + esc(row.project_code) + '">' +
    '<span class="top-rank">!</span><div class="top-main"><b>' + esc(row.project_code + ' · ' + anomalyKind(row.anomaly_type)) + '</b>' +
    '<span>' + esc(dt(row.detected_at) + ' · retard ' + fmt(row.lag_pct) + ' % · z=' + fmt(row.score, 2)) + '</span></div>' +
    '<div class="top-amount">' + severityPill(row.severity) + '</div></div>'
  ).join('');

  host.innerHTML =
    '<section class="kpi-grid">' + kpis.map((kpi) =>
      '<article class="kpi ' + kpi.cls + '"><div class="kpi-head"><span>' + esc(kpi.label) + '</span><span class="kpi-icon">' + kpi.icon + '</span></div>' +
      '<div class="kpi-value">' + esc(kpi.value) + '</div><div class="kpi-sub">' + esc(kpi.sub) + '</div></article>'
    ).join('') + '</section>' +

    '<section class="grid-map section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Carte des municipalités</span><span class="card-sub right">cliquez pour filtrer</span></div>' +
      '<div class="map-flex"><div id="map" class="map-wrap"></div><div id="mapList" class="map-list"></div></div>' +
      '<div class="map-legend"><span><i class="legend-dot" style="background:#1d4ed8"></i>municipalité</span>' +
      '<span><i class="legend-dot" style="background:#b42318"></i>anomalies présentes</span>' +
      '<span class="muted">positions administratives réelles · aucune adresse citoyenne</span></div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Flux temps réel</span><span class="card-sub right">Temps réel</span></div>' +
      '<div id="feed" class="feed"></div></div>' +
    '</section>' +

    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Répartition des statuts</span><span class="card-sub right">' + fmt(stats.projects, 0) + ' projets</span></div>' +
      '<div class="bars">' + statusBars + '</div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Catégories de travaux</span><span class="card-sub right">' + catRows.length + ' catégories</span></div>' +
      '<div class="bars">' + (catBars || emptyBox('Aucune catégorie', '')) + '</div></div>' +
    '</section>' +

    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Projets les plus financés</span><span class="card-sub right">votes + matching</span></div>' +
      '<div class="top-list">' + topRows + '</div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Dernières anomalies</span><span class="card-sub right">' + (canAudit() ? 'audit' : 'résumé public') + '</span></div>' +
      (canAudit() ? ('<div class="top-list">' + (anomalyRows || emptyBox('Aucune anomalie', 'Tous les chantiers sont conformes.')) + '</div>') :
        '<div class="note-warn">Les détails d’audit sont réservés aux auditeurs et administrateurs. ' + fmt(stats.anomalies, 0) + ' anomalie(s) sont enregistrées dans le système.</div>') +
      '</div>' +
    '</section>' +

    '<div class="footer-note"><b>Source des données :</b> API Django (SQLite ou PostgreSQL), événements temps réel, agent LangGraph et registre de hachages. ' +
    'Les positions des municipalités sont administratives ; les relevés issus du simulateur interne sont identifiés comme tels.</div>';

  drawMap();
  renderFeed();
  loadActivity();
  $$('[data-project]', host).forEach((item) => {
    item.addEventListener('click', () => go('projects/' + item.getAttribute('data-project')));
  });
}

function drawMap() {
  const host = $('map');
  if (!host) return;
  const rows = S.summary || [];
  const maxProjects = Math.max(1, ...rows.map((row) => Number(row.project_count || 0)));

  // Contour simplifié de la Tunisie (lon, lat), sens horaire depuis la frontière nord-ouest.
  const outline = [
    [8.57, 36.94], [9.30, 37.35], [9.85, 37.30], [10.30, 37.20], [10.75, 37.10], [11.05, 37.05],
    [10.95, 36.80], [10.75, 36.55], [10.85, 36.20], [11.00, 35.85], [11.10, 35.60], [11.05, 35.30],
    [10.75, 34.90], [10.55, 34.60], [10.35, 34.25], [10.60, 33.95], [10.85, 33.75], [11.10, 33.55],
    [11.40, 33.35], [11.55, 33.10], [11.20, 32.80], [11.45, 32.45], [11.30, 32.10], [10.95, 31.70],
    [10.55, 31.30], [10.15, 30.85], [9.85, 30.35], [9.45, 30.55], [9.10, 30.80], [8.70, 31.20],
    [8.30, 31.60], [7.95, 32.10], [7.60, 32.60], [7.50, 33.10], [7.75, 33.55], [8.00, 34.05],
    [8.20, 34.55], [8.15, 35.05], [7.95, 35.55], [8.20, 36.05], [8.35, 36.55], [8.57, 36.94],
  ];

  // Projection équirectangulaire corrigée en longitude (cos de la latitude médiane)
  // pour ne pas écraser le pays horizontalement.
  const lons = outline.map((point) => point[0]);
  const lats = outline.map((point) => point[1]);
  const lonMin = Math.min(...lons) - 0.15;
  const lonMax = Math.max(...lons) + 0.15;
  const latMin = Math.min(...lats) - 0.15;
  const latMax = Math.max(...lats) + 0.15;
  const kx = Math.cos((((latMin + latMax) / 2) * Math.PI) / 180);
  const width = (lonMax - lonMin) * kx;
  const height = latMax - latMin;
  const pad = Math.max(width, height) * 0.03;
  const vbW = width + pad * 2;
  const vbH = height + pad * 2;

  const x = (lon) => pad + (lon - lonMin) * kx;
  const y = (lat) => pad + (latMax - lat) * 1;

  const path = outline
    .map((point, index) => (index ? 'L ' : 'M ') + x(point[0]).toFixed(3) + ' ' + y(point[1]).toFixed(3))
    .join(' ') + ' Z';

  const dots = rows.map((row) => {
    const radius = Math.max(0.07, Math.min(0.16, 0.07 + (Number(row.project_count || 0) / maxProjects) * 0.09));
    const color = Number(row.anomaly_count || 0) > 0 ? '#b42318' : '#1d4ed8';
    return '<circle class="map-dot" data-muni="' + esc(row.code) + '" cx="' + x(row.lon).toFixed(3) + '" cy="' + y(row.lat).toFixed(3) + '" r="' + radius.toFixed(3) + '" fill="' + color + '" stroke="#ffffff" stroke-width="0.02">' +
      '<title>' + esc(row.code + ' · ' + row.name + ' · ' + row.project_count + ' projets · ' + row.anomaly_count + ' anomalies') + '</title></circle>' +
      '<text class="map-label" x="' + x(row.lon).toFixed(3) + '" y="' + (y(row.lat) - radius - 0.05).toFixed(3) + '" font-size="0.14">' + esc(row.code) + '</text>';
  }).join('');

  host.innerHTML = '<svg class="map-svg" viewBox="0 0 ' + vbW.toFixed(3) + ' ' + vbH.toFixed(3) + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Carte des municipalités tunisiennes">' +
    '<path d="' + path + '" fill="#e4eefb" stroke="#b9cde8" stroke-width="0.03" stroke-linejoin="round"></path>' +
    dots + '</svg>';

  const list = $('mapList');
  if (list) {
    list.innerHTML = rows.slice().sort((a, b) => Number(b.project_count || 0) - Number(a.project_count || 0)).map((row) =>
      '<button type="button" class="map-row" data-muni="' + esc(row.code) + '">' +
        '<span class="map-row-code">' + esc(row.code) + '</span>' +
        '<span class="map-row-name">' + esc(String(row.name || '').replace(/^Municipalité de /, '')) + '</span>' +
        '<span class="map-row-stats"><b>' + fmt(row.project_count, 0) + '</b> projets' +
        (Number(row.anomaly_count || 0) > 0 ? ' <span class="bad">● ' + fmt(row.anomaly_count, 0) + '</span>' : '') +
        '</span></button>'
    ).join('');
  }

  $$('[data-muni]', host.parentNode || host).forEach((dot) => {
    dot.addEventListener('click', () => {
      S.filters.municipality = dot.getAttribute('data-muni');
      go('projects');
    });
  });
}
/* ------------------------------------------------------------- projets */
async function renderProjects() {
  const host = $('view');
  const params = new URLSearchParams();
  ['municipality', 'category', 'status'].forEach((key) => {
    if (S.filters[key]) params.set(key, S.filters[key]);
  });
  const query = params.toString();
  const projects = await api('/api/projects/' + (query ? '?' + query : ''));
  S.projects = projects;

  const muniOptions = ['<option value="">Toutes les municipalités</option>'].concat(
    S.municipalities.map((m) => '<option value="' + esc(m.code) + '"' + (S.filters.municipality === m.code ? ' selected' : '') + '>' + esc(m.code + ' — ' + m.name) + '</option>')
  ).join('');
  const catOptions = ['<option value="">Toutes les catégories</option>'].concat(
    Object.keys(CATS).map((key) => '<option value="' + esc(key) + '"' + (S.filters.category === key ? ' selected' : '') + '>' + esc(CATS[key].icon + ' ' + CATS[key].label) + '</option>')
  ).join('');
  const statusOptions = ['<option value="">Tous les statuts</option>'].concat(
    Object.keys(STATUS).map((key) => '<option value="' + esc(key) + '"' + (S.filters.status === key ? ' selected' : '') + '>' + esc(STATUS[key].label) + '</option>')
  ).join('');

  host.innerHTML =
    '<div class="toolbar">' +
      '<input id="projectSearch" class="input-sm" placeholder="Rechercher un code, un titre…">' +
      '<select id="filterMuni" class="select-sm">' + muniOptions + '</select>' +
      '<select id="filterCat" class="select-sm">' + catOptions + '</select>' +
      '<select id="filterStatus" class="select-sm">' + statusOptions + '</select>' +
    '</div>' +
    '<div class="list-head">' +
      '<span id="projectCount" class="small muted"></span>' +
      '<span class="spacer"></span>' +
      (canPropose() ? '<button id="newProjectBtn" class="btn">＋ Nouveau projet</button>' : '') +
    '</div>' +
    '<div class="card"><div class="table-wrap"><table>' +
      '<thead><tr><th>Projet</th><th>Commune</th><th>Statut</th><th class="num">Coût</th><th class="num">Votants</th><th class="num">Collecté</th><th>Décaissé</th></tr></thead>' +
      '<tbody id="projectRows"></tbody></table></div>' +
      '<div id="projectPager" class="pager"></div></div>' +
    '<div class="footer-note">Les votes sont anonymisés côté registre par un nullifier ; la fiche projet affiche le pseudonyme civique.</div>';

  $('projectSearch').value = S.filters.q;
  $('projectSearch').addEventListener('input', (event) => {
    S.filters.q = event.target.value;
    S.projectsPage = 1;
    paintProjectRows();
  });
  $('filterMuni').addEventListener('change', (event) => { S.filters.municipality = event.target.value; renderProjects(); });
  $('filterCat').addEventListener('change', (event) => { S.filters.category = event.target.value; renderProjects(); });
  $('filterStatus').addEventListener('change', (event) => { S.filters.status = event.target.value; renderProjects(); });
  if ($('newProjectBtn')) $('newProjectBtn').addEventListener('click', () => go('new'));
  paintProjectRows();
}

function paintProjectRows() {
  const tbody = $('projectRows');
  if (!tbody) return;
  const needle = (S.filters.q || '').trim().toLowerCase();
  const rows = S.projects.filter((project) => {
    if (!needle) return true;
    return [project.code, project.title_fr, project.title_darja, project.municipality_code, project.category]
      .join(' ').toLowerCase().indexOf(needle) !== -1;
  });
  const perPage = 15;
  const pages = Math.max(1, Math.ceil(rows.length / perPage));
  const page = Math.min(Math.max(1, S.projectsPage || 1), pages);
  S.projectsPage = page;
  const slice = rows.slice((page - 1) * perPage, page * perPage);

  const count = $('projectCount');
  if (count) {
    count.textContent = rows.length + ' projet(s) · ' + fmt(rows.reduce((sum, row) => sum + Number(row.contributors || 0), 0), 0) + ' votes · ' + tnd(rows.reduce((sum, row) => sum + Number(row.contributed_tnd || 0), 0));
  }
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="7">' + emptyBox('Aucun projet trouvé', 'Modifiez les filtres ou déposez une proposition.') + '</td></tr>';
  } else {
    tbody.innerHTML = slice.map((project) =>
      '<tr class="clickable" data-code="' + esc(project.code) + '">' +
        '<td class="cell-title"><b>' + esc(project.title_fr || project.title_darja) + '</b><span>' + esc(project.code) + ' · ' + esc(catIcon(project.category) + ' ' + catLabel(project.category)) + '</span></td>' +
        '<td>' + esc(project.municipality_code) + '</td>' +
        '<td>' + statusPill(project.status) + '</td>' +
        '<td class="num">' + tnd(project.estimated_cost_tnd) + '</td>' +
        '<td class="num">' + fmt(project.contributors, 0) + '</td>' +
        '<td class="num">' + tnd(project.contributed_tnd) + '</td>' +
        '<td style="min-width:110px"><span class="small">' + pct(project.disbursed_pct) + '</span>' +
        '<div class="bar-track" style="margin-top:4px"><div class="bar-fill" style="width:' + Math.min(100, Number(project.disbursed_pct || 0)) + '%"></div></div></td>' +
      '</tr>'
    ).join('');
    $$('[data-code]', tbody).forEach((tr) => {
      tr.addEventListener('click', () => go('projects/' + tr.getAttribute('data-code')));
    });
  }

  const pager = $('projectPager');
  if (pager) {
    if (pages <= 1) {
      pager.innerHTML = '';
    } else {
      const first = (page - 1) * perPage + 1;
      const last = Math.min(page * perPage, rows.length);
      pager.innerHTML =
        '<span class="small muted">' + first + '–' + last + ' sur ' + rows.length + '</span>' +
        '<span class="spacer"></span>' +
        '<button type="button" class="btn btn-ghost btn-sm" id="pagePrev"' + (page === 1 ? ' disabled' : '') + '>Précédent</button>' +
        '<button type="button" class="btn btn-ghost btn-sm" id="pageNext"' + (page === pages ? ' disabled' : '') + '>Suivant</button>';
      $('pagePrev').addEventListener('click', () => { S.projectsPage = page - 1; paintProjectRows(); });
      $('pageNext').addEventListener('click', () => { S.projectsPage = page + 1; paintProjectRows(); });
    }
  }
}
/* --------------------------------------------------------- fiche projet */
async function renderProjectDetail(code, options) {
  options = options || {};
  const host = $('view');
  const data = await api('/api/projects/' + encodeURIComponent(code) + '/detail/');
  S.detail = data;
  const project = data.project;
  const stats = data.stats;
  setPageTitle('Fiche projet', project.code + ' · ' + project.municipality_code + ' · ' + catLabel(project.category));

  const voteBlock = (() => {
    if (!data.can.vote) return '';
    if (data.my_vote) {
      return '<div class="action-block"><h3>Votre vote</h3><div class="note-ok">Vous avez voté ' + tnd(data.my_vote.amount_tnd) + ' le ' + esc(dt(data.my_vote.created_at)) + '.<br><span class="mono">nullifier ' + esc(shortHash(data.my_vote.nullifier)) + '</span></div></div>';
    }
    if (myMunicipality() && myMunicipality() !== project.municipality_code) {
      return '<div class="action-block"><h3>Voter</h3><div class="note-warn">Votre compte est rattaché à ' + esc(myMunicipality()) + ' ; ce projet appartient à ' + esc(project.municipality_code) + '.</div></div>';
    }
    return '<div class="action-block"><h3>Voter pour ce projet</h3>' +
      '<form id="voteForm" class="action-row">' +
      '<label class="field"><span>Montant (TND)</span><input name="amount" type="number" min="0.5" max="500" step="0.5" value="5" required></label>' +
      '<button class="btn" type="submit">Voter</button></form>' +
      '<div class="hint">Un seul vote par citoyen et par projet. Le matching quadratique récompense la diversité des soutiens.</div></div>';
  })();

  const telemetryBlock = data.can.telemetry
    ? '<div class="action-block"><h3>Ajouter un relevé</h3>' +
      '<form id="telemetryForm" class="stack">' +
      '<div class="action-row"><label class="field"><span>Type</span><select name="metric_type"><option value="PROGRESS">Avancement (%)</option><option value="SPEND">Décaissement (%)</option></select></label>' +
      '<label class="field"><span>Valeur</span><input name="value" type="number" min="0" max="100" step="0.5" value="50" required></label></div>' +
      '<label class="field"><span>Empreinte photo (optionnel)</span><input name="photo_hash" placeholder="sha256…" maxlength="64"></label>' +
      '<button class="btn btn-ghost" type="submit">Enregistrer et détecter</button></form>' +
      '<div class="hint">La règle 20 % et le z-score sont recalculés immédiatement ; une anomalie critique bloque le projet.</div></div>'
    : '';

  const statusBlock = data.can.status
    ? '<div class="action-block"><h3>Statut du projet</h3><form id="statusForm" class="action-row">' +
      '<label class="field"><span>Nouveau statut</span><select name="status">' +
      Object.keys(STATUS).map((key) => '<option value="' + key + '"' + (project.status === key ? ' selected' : '') + '>' + esc(STATUS[key].label) + '</option>').join('') +
      '</select></label><button class="btn btn-ghost" type="submit">Appliquer</button></form></div>'
    : '';

  const agentBlock = data.can.agent
    ? '<div class="action-block"><h3>Audit par l’agent</h3><form id="agentForm" class="stack">' +
      '<label class="field"><span>Texte (optionnel)</span><input name="text" placeholder="route, éclairage, fuite…"></label>' +
      '<button class="btn btn-ghost" type="submit">Lancer l’audit</button></form></div>'
    : '';

  const approveBlock = isAdmin()
    ? '<div class="action-block"><h3>Validation humaine</h3><button id="approveBtn" class="btn" type="button">Approuver & régler</button>' +
      '<div class="hint">Déclenche l’agent puis l’ancrage. Refus automatique si retard, concentration sybil ou matching hors enveloppe.</div></div>'
    : '';

  const noAction = (!data.can.vote && !data.can.telemetry && !data.can.status && !data.can.agent)
    ? '<div class="hint">Votre rôle donne un accès en lecture. Connectez-vous comme citoyen pour voter, auditeur pour la télémétrie, administrateur pour le règlement.</div>'
    : '';

  const contributionRows = data.contributions.map((row) =>
    '<tr><td>' + esc(row.citizen) + '</td><td class="num">' + tnd(row.amount_tnd) + '</td>' +
    '<td class="mono">' + esc(shortHash(row.nullifier)) + '</td><td>' + esc(dt(row.created_at)) + '</td></tr>'
  ).join('') || '<tr><td colspan="4">' + emptyBox('Aucun vote', 'Soyez le premier à soutenir ce projet.') + '</td></tr>';

  const readingRows = data.readings.slice().reverse().map((row) =>
    '<tr><td>' + esc(dt(row.timestamp)) + '</td><td>' + esc(row.metric_type) + '</td><td class="num">' + fmt(row.value, 2) + '</td>' +
    '<td class="mono">' + esc(row.photo_hash ? shortHash(row.photo_hash) : '—') + '</td></tr>'
  ).join('') || '<tr><td colspan="4">' + emptyBox('Aucun relevé', 'La télémétrie gRPC ou manuelle alimentera cette table.') + '</td></tr>';

  const anomalyRows = data.anomalies.map((row) =>
    '<tr><td>' + esc(dt(row.detected_at)) + '</td><td>' + severityPill(row.severity) + '</td>' +
    '<td>' + esc(anomalyKind(row.anomaly_type)) + '</td><td class="num">' + fmt(row.lag_pct) + ' %</td>' +
    '<td class="num">' + fmt(row.score, 2) + '</td><td class="num">' + fmt(row.model_score, 3) + '</td><td>' + esc(row.method) + '</td></tr>'
  ).join('') || '<tr><td colspan="7">' + emptyBox('Aucune anomalie', 'Les règles et le modèle n’ont rien signalé.') + '</td></tr>';

  const anomalyPanel = data.can.audit
    ? '<div class="table-wrap"><table><thead><tr><th>Date</th><th>Sévérité</th><th>Type</th><th class="num">Retard</th><th class="num">z-score</th><th class="num">Modèle</th><th>Méthode</th></tr></thead><tbody>' + anomalyRows + '</tbody></table></div>'
    : restrictedCard('Détails d’audit réservés', 'Les anomalies sont visibles par les auditeurs et administrateurs. Le nombre et la gravité restent affichés dans les statistiques.');

  const runRows = data.agent_runs.map((run) =>
    '<tr><td class="mono" title="' + esc(run.thread_id) + '">' + esc(shortHash(run.thread_id)) + '</td><td>' + esc(run.trigger) + '</td>' +
    '<td>' + esc(run.recommendation || '—') + '</td><td class="num">' + fmt(run.confidence, 2) + '</td>' +
    '<td>' + esc(dt(run.created_at)) + '</td><td><button class="btn btn-ghost btn-sm" data-trace="' + esc(run.thread_id) + '">Trace</button></td></tr>'
  ).join('') || '<tr><td colspan="6">' + emptyBox('Aucune exécution', 'Lancez l’agent depuis la fiche projet.') + '</td></tr>';

  const ledgerRows = data.ledger.map((entry) =>
    '<tr><td class="num">' + esc(entry.index) + '</td><td class="mono">' + esc(shortHash(entry.tx_hash)) + '</td>' +
    '<td class="num">' + tnd(entry.payload && entry.payload.matching_tnd) + '</td><td>' + esc(dt(entry.created_at)) + '</td>' +
    '<td><button class="btn btn-ghost btn-sm" data-tx="' + esc(entry.tx_hash) + '">Vérifier</button></td></tr>'
  ).join('') || '<tr><td colspan="5">' + emptyBox('Aucun règlement ancré', 'L’agent ancre une tranche quand la politique passe.') + '</td></tr>';

  const tracePanel = options.trace
    ? '<div class="action-block"><h3>Résultat de l’audit</h3><div class="note-' + (options.trace.policy_ok ? 'ok' : 'warn') + '">' +
      esc((options.trace.policy_ok ? 'Politique validée' : 'Politique refusée') + ' · ' + (options.trace.recommendation || '')) + '</div>' +
      '<div style="height:8px"></div>' + renderTrace(options.trace.steps) + '</div>'
    : '';

  host.innerHTML =
    '<div class="back"><button class="btn btn-ghost btn-sm" id="backBtn">← Tous les projets</button></div>' +
    '<section class="detail-head"><div class="detail-title">' +
      '<div class="eyebrow">' + esc(catIcon(project.category) + ' ' + catLabel(project.category) + ' · ' + project.municipality_code) + '</div>' +
      '<h2>' + esc(project.title_fr || project.title_darja) + '</h2>' +
      '<div class="darja">' + esc(project.title_darja) + '</div>' +
      '<div class="chips">' + statusPill(project.status) + '<span class="chip">' + esc(project.code) + '</span>' +
      '<span class="chip">' + esc(project.municipality_name || project.municipality_code) + '</span>' +
      '<span class="chip">créé le ' + esc(dt(project.created_at)) + '</span></div>' +
    '</div></section>' +

    '<section class="stat-grid">' +
      statBox('Coût estimé', tnd(project.estimated_cost_tnd), 'barème au m²') +
      statBox('Collecté', tnd(stats.contributed_tnd), stats.contributors + ' votant(s)') +
      statBox('Matching QF', tnd(stats.matching_tnd), 'brut ' + tnd(stats.matching_raw_tnd)) +
      statBox('Enveloppe', tnd(stats.envelope_tnd), 'min(15 % budget, 50 % coût)') +
      statBox('Avancement', pct(stats.progress_pct), 'dernier relevé PROGRESS') +
      statBox('Retard', pct(stats.lag_pct), 'décaissé − avancement') +
      statBox('Décaissé', pct(project.disbursed_pct), 'tranches versées') +
      statBox('Anomalies', fmt(stats.anomaly_count, 0), stats.worst_severity || 'aucune') +
    '</section>' +

    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Courbe d’avancement</span><span class="card-sub right">PROGRESS vs décaissement</span></div>' +
      '<div class="chart-wrap"><canvas id="progressChart" class="chart"></canvas></div>' +
      '<div class="map-legend"><span><i class="legend-dot" style="background:#1d4ed8"></i>avancement réel</span>' +
      '<span><i class="legend-dot" style="background:#b54708"></i>décaissement</span><span class="muted">seuil de retard : 20 points</span></div></div>' +
      '<div class="card action-card"><div class="card-head"><span class="card-title">Actions</span><span class="card-sub right">' + esc(ROLES[role()] || '') + '</span></div>' +
      voteBlock + telemetryBlock + statusBlock + agentBlock + approveBlock + noAction + '</div>' +
    '</section>' +

    '<div class="tabs-bar">' +
      '<button class="tab" data-tab="contributions">Votes (' + data.contributions.length + ')</button>' +
      '<button class="tab" data-tab="readings">Télémétrie (' + data.readings.length + ')</button>' +
      '<button class="tab" data-tab="anomalies">Anomalies (' + stats.anomaly_count + ')</button>' +
      '<button class="tab" data-tab="agent">Agent (' + data.agent_runs.length + ')</button>' +
      '<button class="tab" data-tab="ledger">Registre (' + data.ledger.length + ')</button>' +
    '</div>' +
    '<div class="card">' +
      '<div id="tab-contributions" class="tab-panel"><div class="table-wrap"><table><thead><tr><th>Citoyen</th><th class="num">Montant</th><th>Nullifier</th><th>Date</th></tr></thead><tbody>' + contributionRows + '</tbody></table></div></div>' +
      '<div id="tab-readings" class="tab-panel hidden"><div class="table-wrap"><table><thead><tr><th>Date</th><th>Type</th><th class="num">Valeur</th><th>Photo</th></tr></thead><tbody>' + readingRows + '</tbody></table></div></div>' +
      '<div id="tab-anomalies" class="tab-panel hidden">' + anomalyPanel + '</div>' +
      '<div id="tab-agent" class="tab-panel hidden">' + tracePanel +
        '<div class="table-wrap"><table><thead><tr><th>Thread</th><th>Déclencheur</th><th>Recommandation</th><th class="num">Confiance</th><th>Date</th><th></th></tr></thead><tbody id="agentRunsBox">' + runRows + '</tbody></table></div>' +
        '<div id="traceBox" style="margin-top:10px"></div></div>' +
      '<div id="tab-ledger" class="tab-panel hidden">' +
        '<div class="action-row" style="margin-bottom:10px"><input id="detailTxInput" class="input-sm" placeholder="0x… tx_hash à vérifier">' +
        '<button id="detailVerifyBtn" class="btn btn-ghost" type="button">Vérifier</button></div>' +
        '<div id="verifyResult" style="margin-bottom:10px"></div>' +
        '<div class="table-wrap"><table><thead><tr><th class="num">Index</th><th>Transaction</th><th class="num">Matching</th><th>Date</th><th></th></tr></thead><tbody>' + ledgerRows + '</tbody></table></div></div>' +
    '</div>' +
    '<div class="footer-note"><b>Intégrité :</b> chaque règlement est un commitment keccak chaîné localement ; si Ganache/Anvil répond, la transaction EVM réelle est vérifiée séparément. ' +
    'Un hash local n’est pas présenté comme un reçu blockchain.</div>';

  $('backBtn').addEventListener('click', () => go('projects'));
  bindTabs(options.trace ? 'agent' : 'contributions');
  setTimeout(drawProjectChart, 30);

  if ($('voteForm')) {
    $('voteForm').addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      setBusy(form, true, 'Vote…');
      try {
        const result = await api('/api/votes/', { method: 'POST', body: { project_code: project.code, amount_tnd: Number(form.amount.value) } });
        toast('Vote enregistré · matching ' + tnd(result.matching_tnd) + ' (' + result.contributors + ' votants)', 'ok');
        await renderProjectDetail(code);
      } catch (err) {
        toast(err.message, 'bad');
      } finally {
        setBusy(form, false);
      }
    });
  }

  if ($('telemetryForm')) {
    $('telemetryForm').addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      setBusy(form, true, 'Relevé…');
      try {
        const result = await api('/api/projects/' + encodeURIComponent(code) + '/telemetry/', {
          method: 'POST',
          body: {
            metric_type: form.metric_type.value,
            value: Number(form.value.value),
            photo_hash: form.photo_hash.value.trim(),
          },
        });
        const detection = result.detection || {};
        toast(detection.is_anomaly ? 'Anomalie ' + detection.severity + ' détectée · ' + anomalyKind(detection.anomaly_type) : 'Relevé enregistré · aucune anomalie', detection.is_anomaly ? 'bad' : 'ok');
        await renderProjectDetail(code);
      } catch (err) {
        toast(err.message, 'bad');
      } finally {
        setBusy(form, false);
      }
    });
  }

  if ($('statusForm')) {
    $('statusForm').addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      setBusy(form, true, 'Mise à jour…');
      try {
        await api('/api/projects/' + encodeURIComponent(code) + '/status/', { method: 'POST', body: { status: form.status.value } });
        toast('Statut mis à jour.', 'ok');
        await renderProjectDetail(code);
      } catch (err) {
        toast(err.message, 'bad');
      } finally {
        setBusy(form, false);
      }
    });
  }

  if ($('agentForm')) {
    $('agentForm').addEventListener('submit', async (event) => {
      event.preventDefault();
      const form = event.target;
      setBusy(form, true, 'Audit…');
      try {
        const result = await api('/api/agent/run/', { method: 'POST', body: { project_code: project.code, text: form.text.value.trim() } });
        toast(result.policy_ok ? 'Politique validée · tranche ancrée' : 'Politique refusée · escalade', result.policy_ok ? 'ok' : 'bad');
        await renderProjectDetail(code, { trace: result });
      } catch (err) {
        toast(err.message, 'bad');
      } finally {
        setBusy(form, false);
      }
    });
  }

  if ($('approveBtn')) {
    $('approveBtn').addEventListener('click', async () => {
      if (!window.confirm('Approuver le règlement de ' + project.code + ' ? L’agent vérifiera la politique avant tout ancrage.')) return;
      const btn = $('approveBtn');
      btn.disabled = true;
      btn.textContent = 'Vérification…';
      try {
        const result = await api('/api/projects/' + encodeURIComponent(code) + '/approve/', { method: 'POST' });
        toast(result.policy_ok ? 'Règlement approuvé et ancré' : 'Règlement refusé par la politique', result.policy_ok ? 'ok' : 'bad');
        await renderProjectDetail(code, { trace: result });
      } catch (err) {
        toast(err.message, 'bad');
        btn.disabled = false;
        btn.textContent = 'Approuver & régler';
      }
    });
  }

  $$('[data-trace]', host).forEach((btn) => {
    btn.addEventListener('click', async () => {
      const box = $('traceBox');
      box.innerHTML = skeleton();
      try {
        const run = await api('/api/agent/runs/' + encodeURIComponent(btn.getAttribute('data-trace')) + '/');
        box.innerHTML = '<div class="note-ok">' + esc(run.recommendation || '') + ' · confiance ' + fmt(run.confidence, 2) + '</div><div style="height:8px"></div>' + renderTrace(run.steps);
      } catch (err) {
        box.innerHTML = '<div class="note-warn">' + esc(err.message) + '</div>';
      }
    });
  });

  $$('[data-tx]', host).forEach((btn) => {
    btn.addEventListener('click', () => verifyTx(btn.getAttribute('data-tx'), 'verifyResult'));
  });
  if ($('detailVerifyBtn')) {
    $('detailVerifyBtn').addEventListener('click', () => {
      const value = $('detailTxInput').value.trim();
      if (value) verifyTx(value, 'verifyResult');
    });
  }
}

function statBox(label, value, sub) {
  return '<div class="stat"><div class="stat-label">' + esc(label) + '</div><div class="stat-value">' + esc(value) + '</div><div class="stat-sub">' + esc(sub || '') + '</div></div>';
}

function bindTabs(active) {
  const buttons = $$('.tabs-bar .tab');
  buttons.forEach((btn) => {
    btn.addEventListener('click', () => {
      buttons.forEach((other) => other.classList.toggle('active', other === btn));
      $$('.tab-panel').forEach((panel) => panel.classList.toggle('hidden', panel.id !== 'tab-' + btn.getAttribute('data-tab')));
    });
  });
  const initial = buttons.filter((btn) => btn.getAttribute('data-tab') === active)[0] || buttons[0];
  if (initial) initial.click();
}

function drawProjectChart() {
  const canvas = $('progressChart');
  if (!canvas || !S.detail) return;
  const width = Math.max(320, canvas.getBoundingClientRect().width);
  const height = 270;
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);
  const pad = { left: 46, right: 16, top: 18, bottom: 30 };
  ctx.font = '11px Segoe UI, sans-serif';
  ctx.strokeStyle = '#e4e7ec';
  ctx.fillStyle = '#667085';
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i += 1) {
    const value = i * 25;
    const y = height - pad.bottom - ((height - pad.top - pad.bottom) * value) / 100;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
    ctx.fillText(value + '%', 8, y + 4);
  }
  const readings = S.detail.readings.filter((row) => row.metric_type === 'PROGRESS');
  if (!readings.length) {
    ctx.fillStyle = '#98a2b3';
    ctx.font = '13px Segoe UI, sans-serif';
    ctx.fillText('Aucun relevé d’avancement pour ce projet.', pad.left, height / 2);
    return;
  }
  const xs = (index) => pad.left + (width - pad.left - pad.right) * (readings.length === 1 ? 0.5 : index / (readings.length - 1));
  const ys = (value) => height - pad.bottom - ((height - pad.top - pad.bottom) * Math.max(0, Math.min(100, Number(value)))) / 100;
  ctx.strokeStyle = '#1d4ed8';
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  readings.forEach((row, index) => {
    const px = xs(index);
    const py = ys(row.value);
    if (index) ctx.lineTo(px, py); else ctx.moveTo(px, py);
  });
  ctx.stroke();
  ctx.fillStyle = 'rgba(29, 78, 216, .10)';
  ctx.beginPath();
  ctx.moveTo(xs(0), height - pad.bottom);
  readings.forEach((row, index) => ctx.lineTo(xs(index), ys(row.value)));
  ctx.lineTo(xs(readings.length - 1), height - pad.bottom);
  ctx.closePath();
  ctx.fill();
  readings.forEach((row, index) => {
    ctx.fillStyle = '#1d4ed8';
    ctx.beginPath();
    ctx.arc(xs(index), ys(row.value), 2.2, 0, Math.PI * 2);
    ctx.fill();
  });
  const disbursed = Math.max(0, Math.min(100, Number(S.detail.project.disbursed_pct || 0)));
  const dy = ys(disbursed);
  ctx.strokeStyle = '#b54708';
  ctx.setLineDash([6, 5]);
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(pad.left, dy);
  ctx.lineTo(width - pad.right, dy);
  ctx.stroke();
  ctx.setLineDash([]);
  ctx.fillStyle = '#b54708';
  ctx.fillText('décaissé ' + fmt(disbursed) + '%', width - pad.right - 96, dy - 6);
  ctx.fillStyle = '#667085';
  ctx.fillText('relevés de chantier', pad.left, height - 8);
  ctx.textAlign = 'right';
  ctx.fillText(dt(readings[readings.length - 1].timestamp), width - pad.right, height - 8);
  ctx.textAlign = 'left';
}
/* -------------------------------------------------------- nouveau projet */
async function renderNewProject() {
  if (!canPropose()) { restrictedCard('Dépôt réservé', 'Les citoyens, auditeurs et administrateurs peuvent déposer une proposition.'); return; }
  const host = $('view');
  // Un citoyen dépose uniquement dans sa municipalité ; un auditeur ou un
  // administrateur peut choisir n'importe quelle municipalité (comme l'API).
  const own = role() === 'CITIZEN' ? myMunicipality() : null;
  const defaultCode = own || (S.municipalities[0] ? S.municipalities[0].code : '');
  const muniOptions = S.municipalities.map((m) =>
    '<option value="' + esc(m.code) + '"' + (m.code === defaultCode ? ' selected' : '') + '>' + esc(m.code + ' — ' + m.name) + '</option>'
  ).join('');
  const governorates = Array.from(new Set(S.municipalities.map((m) => m.governorate))).sort();
  const govOptions = governorates.map((gov) => '<option value="' + esc(gov) + '">' + esc(gov) + '</option>').join('');
  const catOptions = Object.keys(CATS).map((key) => '<option value="' + esc(key) + '">' + esc(CATS[key].icon + ' ' + CATS[key].label) + '</option>').join('');

  host.innerHTML =
    '<div class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Déposer une proposition</span><span class="card-sub right">' + esc(ROLES[role()] || '') + '</span></div>' +
      '<form id="newProjectForm" class="stack form-narrow">' +
        '<div class="grid-2">' +
          '<label class="field"><span>Municipalité</span><select name="municipality" id="npMuni"' + (own ? ' disabled' : '') + '>' + muniOptions + '</select></label>' +
          '<label class="field"><span>Catégorie</span><select name="category">' + catOptions + '</select></label>' +
        '</div>' +
        (own ? '<div class="hint">Votre compte est rattaché à ' + esc(own) + ' : le dépôt se fait dans cette municipalité.</div>' : '') +
        '<label class="field"><span>Titre en français</span><input name="title_fr" maxlength="200" placeholder="Réfection de la route de l’école"></label>' +
        '<label class="field"><span>Description en derja (5 caractères minimum)</span><textarea name="title_darja" maxlength="500" placeholder="tari9 el madrasa mhabel, lezmna nislihouha" required></textarea></label>' +
        '<div class="grid-3">' +
          '<label class="field"><span>Surface (m²)</span><input name="surface_m2" type="number" min="1" step="1" value="100"></label>' +
          '<label class="field"><span>Gouvernorat</span><select name="governorate" id="npGov">' + govOptions + '</select></label>' +
          '<div class="field"><span>&nbsp;</span><button id="estimateBtn" type="button" class="btn btn-ghost">Estimer le coût</button></div>' +
        '</div>' +
        '<label class="field"><span>Coût estimé (TND)</span><input name="estimated_cost_tnd" type="number" min="1000" step="100" value="18000" required></label>' +
        '<div id="estimateInfo" class="hint">Le barème est déterministe : coût au m² × coefficient régional.</div>' +
        '<div id="envelopePreview" class="note-ok"></div>' +
        '<button type="submit" class="primary">Déposer la proposition</button>' +
      '</form></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Comment ça marche</span></div>' +
        '<div class="stack small">' +
          '<div class="note-ok"><b>1. Coût.</b> Le barème au m² est identique à l’outil MCP <span class="mono">estimate_works_cost</span>.</div>' +
          '<div class="note-ok"><b>2. Enveloppe.</b> Le matching maximal vaut min(15 % du budget annuel, 50 % du coût).</div>' +
          '<div class="note-ok"><b>3. Votes.</b> Chaque citoyen vote une fois ; le matching quadratique récompense plusieurs soutiens.</div>' +
          '<div class="note-ok"><b>4. Contrôle.</b> L’agent vérifie retard, sybil et enveloppe avant tout règlement.</div>' +
          '<div class="note-warn">Une proposition créée ici est réelle : elle apparaît immédiatement dans la liste et peut recevoir des votes.</div>' +
        '</div>' +
        '<div class="footer-note">Aucune donnée personnelle n’est publiée on-chain : seuls le code projet, le montant et un commitment sont ancrés.</div>' +
      '</div>' +
    '</div>';

  const form = $('newProjectForm');
  const muniSelect = $('npMuni');
  const costInput = form.estimated_cost_tnd;
  const govSelect = $('npGov');

  function syncGovernorate() {
    const row = S.municipalities.filter((m) => m.code === muniSelect.value)[0];
    if (row && row.governorate) govSelect.value = row.governorate;
  }

  async function updatePreview() {
    const box = $('envelopePreview');
    const cost = Number(costInput.value || 0);
    if (!cost || cost < 1000) { box.textContent = 'Saisissez un coût pour voir l’enveloppe de matching.'; return; }
    try {
      const budget = await getBudget(muniSelect.value);
      const envelope = Math.min(Number(budget.annual_tnd) * 0.15, cost * 0.5);
      box.innerHTML = 'Enveloppe de matching : <b>' + tnd(envelope) + '</b> · budget annuel ' + tnd(budget.annual_tnd) +
        ' · disponible ' + tnd(budget.available_tnd) + '.<br><span class="muted">Le plafond retenu est le plus bas des deux limites.</span>';
    } catch (err) {
      box.textContent = 'Enveloppe indisponible : ' + err.message;
    }
  }

  $('estimateBtn').addEventListener('click', async () => {
    const btn = $('estimateBtn');
    btn.disabled = true;
    btn.textContent = 'Estimation…';
    try {
      const params = new URLSearchParams({
        category: form.category.value,
        surface_m2: String(form.surface_m2.value || 0),
        governorate: govSelect.value,
      });
      const result = await api('/api/projects/estimate/?' + params.toString());
      costInput.value = result.estimated_cost_tnd;
      $('estimateInfo').innerHTML = 'Barème : <b>' + fmt(result.unit_cost_tnd_m2) + ' TND/m²</b> × ' +
        fmt(result.surface_m2) + ' m² × coef ' + fmt(result.coef, 2) + ' (' + esc(result.governorate) + ') = <b>' + tnd(result.estimated_cost_tnd) + '</b>';
      updatePreview();
    } catch (err) {
      toast(err.message, 'bad');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Estimer le coût';
    }
  });

  muniSelect.addEventListener('change', () => { syncGovernorate(); updatePreview(); });
  costInput.addEventListener('input', updatePreview);
  syncGovernorate();
  updatePreview();

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    setBusy(form, true, 'Dépôt…');
    try {
      const payload = {
        municipality: muniSelect.value,
        category: form.category.value,
        title_darja: form.title_darja.value.trim(),
        title_fr: form.title_fr.value.trim(),
        estimated_cost_tnd: Number(costInput.value),
      };
      const result = await api('/api/projects/create/', { method: 'POST', body: payload });
      toast('Proposition ' + result.project.code + ' déposée.', 'ok');
      go('projects/' + result.project.code);
    } catch (err) {
      toast(err.message, 'bad');
    } finally {
      setBusy(form, false);
    }
  });
}
/* ----------------------------------------------------------------- audit */
async function renderAudit() {
  if (!canAudit()) { restrictedCard('Audit réservé', 'Les détails d’anomalies et les métriques du modèle sont réservés aux auditeurs et administrateurs.'); return; }
  const host = $('view');
  const [report, anomalies, runs] = await Promise.all([
    api('/api/ml/report/'),
    api('/api/anomalies/'),
    api('/api/agent/runs/?limit=25'),
  ]);
  const anomaly = report.per_class.anomalie;
  const normal = report.per_class.normal;
  const matrix = report.confusion_matrix.rows_true_columns_pred;

  const rows = anomalies.map((row) =>
    '<tr><td>' + esc(dt(row.detected_at)) + '</td><td>' + severityPill(row.severity) + '</td>' +
    '<td class="mono">' + esc(row.project_code) + '</td><td>' + esc(anomalyKind(row.anomaly_type)) + '</td>' +
    '<td class="num">' + fmt(row.lag_pct) + ' %</td><td class="num">' + fmt(row.score, 2) + '</td>' +
    '<td class="num">' + fmt(row.model_score, 3) + '</td><td>' + esc(row.method) + '</td>' +
    '<td><button class="btn btn-ghost btn-sm" data-open="' + esc(row.project_code) + '">Fiche</button></td></tr>'
  ).join('') || '<tr><td colspan="9">' + emptyBox('Aucune anomalie', 'Les chantiers respectent les seuils.') + '</td></tr>';

  const runRows = (runs.runs || []).map((run) =>
    '<tr><td class="mono" title="' + esc(run.thread_id) + '">' + esc(shortHash(run.thread_id)) + '</td><td class="mono">' + esc(run.project_code) + '</td>' +
    '<td>' + esc(run.trigger) + '</td><td>' + esc(run.recommendation || '—') + '</td>' +
    '<td class="num">' + fmt(run.confidence, 2) + '</td><td>' + esc(dt(run.created_at)) + '</td>' +
    '<td><button class="btn btn-ghost btn-sm" data-trace="' + esc(run.thread_id) + '">Trace</button></td></tr>'
  ).join('') || '<tr><td colspan="7">' + emptyBox('Aucune exécution', 'Lancez l’agent depuis une fiche projet.') + '</td></tr>';

  host.innerHTML =
    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Modèle IsolationForest</span><span class="card-sub right">' + fmt(report.n_samples, 0) + ' échantillons test</span></div>' +
        '<div class="stat-grid" style="grid-template-columns:repeat(4,1fr);margin-bottom:12px">' +
          statBox('Macro F1', fmt(report.macro_f1, 3), 'test tenu à l’écart') +
          statBox('Précision', fmt(anomaly.precision, 3), 'classe anomalie') +
          statBox('Rappel', fmt(anomaly.recall, 3), 'classe anomalie') +
          statBox('F1', fmt(anomaly.f1, 3), 'classe anomalie') +
        '</div>' +
        '<div class="table-wrap"><table><thead><tr><th>Classe</th><th class="num">Précision</th><th class="num">Rappel</th><th class="num">F1</th><th class="num">Support</th></tr></thead><tbody>' +
          '<tr><td>Anomalie</td><td class="num">' + fmt(anomaly.precision, 3) + '</td><td class="num">' + fmt(anomaly.recall, 3) + '</td><td class="num">' + fmt(anomaly.f1, 3) + '</td><td class="num">' + fmt(anomaly.support, 0) + '</td></tr>' +
          '<tr><td>Normal</td><td class="num">' + fmt(normal.precision, 3) + '</td><td class="num">' + fmt(normal.recall, 3) + '</td><td class="num">' + fmt(normal.f1, 3) + '</td><td class="num">' + fmt(normal.support, 0) + '</td></tr>' +
        '</tbody></table></div>' +
        '<div class="hint">Entraînement non supervisé (seed 42), évaluation sur un jeu distinct (seed 7). Les règles 20 % restent la décision ; le modèle corrobore.</div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Matrice de confusion</span><span class="card-sub right">lignes = vérité</span></div>' +
        '<div class="table-wrap"><table><thead><tr><th></th><th class="num">prédit normal</th><th class="num">prédit anomalie</th></tr></thead><tbody>' +
          '<tr><td><b>réel normal</b></td><td class="num">' + matrix[0][0] + '</td><td class="num">' + matrix[0][1] + '</td></tr>' +
          '<tr><td><b>réel anomalie</b></td><td class="num">' + matrix[1][0] + '</td><td class="num">' + matrix[1][1] + '</td></tr>' +
        '</tbody></table></div>' +
        '<div class="hint">Features : ' + esc((report.features || []).join(', ')) + '. Contamination ' + fmt(report.contamination * 100, 0) + ' %.</div>' +
        '<div class="note-warn" style="margin-top:10px">Les faux positifs déclenchent une vérification humaine inutile ; les faux négatifs laissent passer un chantier en retard. Le seuil métier reste explicite et configurable.</div></div>' +
    '</section>' +

    '<section class="section"><div class="card"><div class="card-head"><span class="card-title">Anomalies détectées</span>' +
      '<select id="severityFilter" class="select-sm right"><option value="">Toutes les sévérités</option><option value="CRITICAL">Critique</option><option value="MEDIUM">Moyenne</option><option value="LOW">Faible</option></select></div>' +
      '<div class="table-wrap"><table><thead><tr><th>Date</th><th>Sévérité</th><th>Projet</th><th>Type</th><th class="num">Retard</th><th class="num">z-score</th><th class="num">Modèle</th><th>Méthode</th><th></th></tr></thead><tbody id="anomalyRows">' + rows + '</tbody></table></div></div></section>' +

    '<section class="section"><div class="card"><div class="card-head"><span class="card-title">Exécutions de l’agent</span><span class="card-sub right">' + fmt(runs.count, 0) + ' au total</span></div>' +
      '<div class="table-wrap"><table><thead><tr><th>Thread</th><th>Projet</th><th>Déclencheur</th><th>Recommandation</th><th class="num">Confiance</th><th>Date</th><th></th></tr></thead><tbody>' + runRows + '</tbody></table></div>' +
      '<div id="auditTrace" style="margin-top:10px"></div></div></section>';

  const filter = $('severityFilter');
  filter.addEventListener('change', () => {
    const value = filter.value;
    $$('#anomalyRows tr').forEach((tr) => {
      const pill = tr.querySelector('.pill');
      tr.style.display = !value || (pill && pill.textContent.trim() === ({ CRITICAL: 'CRITICAL', MEDIUM: 'MEDIUM', LOW: 'LOW' }[value])) ? '' : 'none';
    });
  });
  $$('[data-open]', host).forEach((btn) => btn.addEventListener('click', () => go('projects/' + btn.getAttribute('data-open'))));
  $$('[data-trace]', host).forEach((btn) => btn.addEventListener('click', async () => {
    const box = $('auditTrace');
    box.innerHTML = skeleton();
    try {
      const run = await api('/api/agent/runs/' + encodeURIComponent(btn.getAttribute('data-trace')) + '/');
      box.innerHTML = '<div class="note-ok">' + esc(run.recommendation || '') + ' · confiance ' + fmt(run.confidence, 2) + '</div><div style="height:8px"></div>' + renderTrace(run.steps);
    } catch (err) {
      box.innerHTML = '<div class="note-warn">' + esc(err.message) + '</div>';
    }
  }));
}
/* --------------------------------------------------------------- registre */
async function renderLedger() {
  const host = $('view');
  const ledger = await api('/api/ledger/');
  const chain = ledger.chain || {};
  const entries = ledger.entries || [];

  const rows = entries.slice().reverse().map((entry) =>
    '<tr><td class="num">' + esc(entry.index) + '</td>' +
    '<td class="mono">' + esc(shortHash(entry.tx_hash)) + '</td>' +
    '<td>' + (entry.payload && entry.payload.project ? '<button class="btn btn-ghost btn-sm" data-project="' + esc(entry.payload.project) + '">' + esc(entry.payload.project) + '</button>' : '—') + '</td>' +
    '<td class="num">' + tnd(entry.payload && entry.payload.matching_tnd) + '</td>' +
    '<td>' + esc(dt(entry.created_at)) + '</td>' +
    '<td><button class="btn btn-ghost btn-sm" data-tx="' + esc(entry.tx_hash) + '">Vérifier</button></td></tr>'
  ).join('') || '<tr><td colspan="6">' + emptyBox('Registre vide', 'Aucune tranche n’a encore été ancrée.') + '</td></tr>';

  host.innerHTML =
    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Chaîne locale</span><span class="card-sub right">keccak256</span></div>' +
        (chain.valid
          ? '<div class="note-ok"><b>✔ Chaîne valide</b> · ' + fmt(chain.entries, 0) + ' entrées recalculées.</div>'
          : '<div class="note-warn"><b>✘ Chaîne rompue</b> à l’index ' + esc(chain.broken_at) + ' (' + fmt(chain.checked, 0) + ' entrées vérifiées).</div>') +
        '<div class="hint">Chaque entrée contient le commitment précédent, le payload et un hash keccak. Modifier une entrée casse toute la suite.</div>' +
        '<div class="kv" style="margin-top:12px"><dt>Entrées</dt><dd>' + fmt(ledger.count, 0) + '</dd>' +
        '<dt>Vérification</dt><dd>' + (chain.valid ? 'intègre' : 'compromise') + '</dd>' +
        '<dt>Usage</dt><dd>reçus de règlement et preuves de tranche</dd></div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Nœud EVM & contrat</span><span class="card-sub right">Web3.py</span></div>' +
        '<div id="bcCard"><div class="loading-row"><div class="spinner"></div>Lecture du nœud…</div></div></div>' +
    '</section>' +

    '<section class="section"><div class="card"><div class="card-head"><span class="card-title">Vérifier une transaction</span><span class="card-sub right">local + EVM</span></div>' +
      '<div class="action-row"><input id="ledgerTxInput" class="input-sm" placeholder="0x… tx_hash">' +
      '<button id="ledgerVerifyBtn" class="btn" type="button">Vérifier</button></div>' +
      '<div id="ledgerVerifyResult" style="margin-top:10px"></div>' +
      '<div class="hint">La vérification locale recalcule la chaîne. La vérification EVM lit un vrai reçu et n’affiche CONFIRMED que si le statut vaut 1.</div></div></section>' +

    '<section class="section"><div class="card"><div class="card-head"><span class="card-title">Entrées du registre</span><span class="card-sub right">' + fmt(entries.length, 0) + ' affichées</span></div>' +
      '<div class="table-wrap"><table><thead><tr><th class="num">Index</th><th>Transaction</th><th>Projet</th><th class="num">Matching</th><th>Date</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div></div></section>' +
    '<div class="footer-note"><b>Honnêteté :</b> le hash local est une chaîne de hachages vérifiable, pas une blockchain. Quand Ganache/Anvil est lancé et le contrat déployé, la transaction EVM réelle est affichée avec son numéro de bloc.</div>';

  api('/api/blockchain/status/').then((info) => {
    const card = $('bcCard');
    if (!card) return;
    if (info.available) {
      card.innerHTML = '<div class="note-ok"><b>✔ Nœud connecté</b> · bloc ' + fmt(info.block_number, 0) + '</div>' +
        '<div class="kv" style="margin-top:12px"><dt>RPC</dt><dd class="mono">' + esc(info.rpc_url) + '</dd>' +
        '<dt>Chain ID</dt><dd>' + esc(info.chain_id) + '</dd>' +
        '<dt>Contrat</dt><dd class="mono">' + esc(info.contract_address) + '</dd>' +
        '<dt>ABI</dt><dd>' + (info.abi_loaded ? 'chargée' : 'absente') + '</dd></div>';
    } else {
      card.innerHTML = '<div class="note-warn"><b>Nœud EVM indisponible</b><br>' + esc(info.reason || 'Ganache/Anvil non démarré.') + '</div>' +
        '<div class="kv" style="margin-top:12px"><dt>RPC attendu</dt><dd class="mono">' + esc(info.rpc_url) + '</dd>' +
        '<dt>Chain ID</dt><dd>' + esc(info.chain_id) + '</dd>' +
        '<dt>Contrat</dt><dd class="mono">' + esc(info.contract_address || 'non déployé') + '</dd></div>' +
        '<div class="hint">La chaîne locale reste valide et vérifiable : l’application ne fabrique pas de faux reçu.</div>';
    }
  }).catch((err) => {
    const card = $('bcCard');
    if (card) card.innerHTML = '<div class="note-warn">' + esc(err.message) + '</div>';
  });

  $$('[data-project]', host).forEach((btn) => btn.addEventListener('click', () => go('projects/' + btn.getAttribute('data-project'))));
  $$('[data-tx]', host).forEach((btn) => btn.addEventListener('click', () => verifyTx(btn.getAttribute('data-tx'), 'ledgerVerifyResult')));
  $('ledgerVerifyBtn').addEventListener('click', () => {
    const value = $('ledgerTxInput').value.trim();
    if (value) verifyTx(value, 'ledgerVerifyResult');
  });
}
/* ------------------------------------------------------------------ agent */
async function renderAgent() {
  if (!canAgent()) { restrictedCard('Agent réservé', 'L’audit automatisé est réservé aux auditeurs, administrateurs et au compte agent.'); return; }
  const host = $('view');
  const [projects, runs] = await Promise.all([
    api('/api/projects/'),
    api('/api/agent/runs/?limit=25'),
  ]);
  const projectOptions = projects.map((project) =>
    '<option value="' + esc(project.code) + '">' + esc(project.code + ' · ' + (project.title_fr || project.title_darja)) + '</option>'
  ).join('');

  host.innerHTML =
    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Lancer un audit</span><span class="card-sub right">LangGraph</span></div>' +
        '<form id="agentPageForm" class="stack">' +
          '<label class="field"><span>Projet</span><select name="project_code">' + projectOptions + '</select></label>' +
          '<label class="field"><span>Texte de proposition (optionnel)</span><input name="text" placeholder="tari9 mhabel, éclairage, fuite d’eau…"></label>' +
          '<button type="submit" class="primary">Exécuter l’agent</button>' +
        '</form>' +
        '<div id="agentResult" style="margin-top:14px"></div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Boucle de décision</span><span class="card-sub right">6 nœuds + correction</span></div>' +
        '<div class="stack small">' +
          '<div class="note-ok"><b>intake</b> · classification derja/français + cluster de similarité.</div>' +
          '<div class="note-ok"><b>context</b> · budget, enveloppe, QF et preuve de résidence Merkle.</div>' +
          '<div class="note-ok"><b>ml_verify</b> · règles 20 %, z-score et IsolationForest.</div>' +
          '<div class="note-ok"><b>policy_gate</b> · retard, concentration sybil, matching hors enveloppe.</div>' +
          '<div class="note-ok"><b>replan</b> · plafonne un matching réparable, sinon escalade.</div>' +
          '<div class="note-ok"><b>settle</b> · ancre la tranche uniquement si la politique passe.</div>' +
        '</div>' +
        '<div class="note-warn" style="margin-top:10px">Le LLM ne calcule jamais un montant, un score ou un hash : ces valeurs viennent de fonctions déterministes et de services réels.</div></div>' +
    '</section>' +
    '<section class="section"><div class="card"><div class="card-head"><span class="card-title">Exécutions récentes</span><span class="card-sub right">' + fmt(runs.count, 0) + ' au total</span></div>' +
      '<div class="table-wrap"><table><thead><tr><th>Thread</th><th>Projet</th><th>Déclencheur</th><th>Recommandation</th><th class="num">Confiance</th><th>Date</th><th></th></tr></thead><tbody id="agentRunRows"></tbody></table></div>' +
      '<div id="agentTrace" style="margin-top:10px"></div></div></section>';

  paintAgentRuns(runs.runs || []);

  $('agentPageForm').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    setBusy(form, true, 'Exécution…');
    $('agentResult').innerHTML = skeleton();
    try {
      const result = await api('/api/agent/run/', {
        method: 'POST',
        body: { project_code: form.project_code.value, text: form.text.value.trim() },
      });
      $('agentResult').innerHTML = agentResultBox(result);
      $('agentTrace').innerHTML = renderTrace(result.steps);
      toast(result.policy_ok ? 'Politique validée · tranche ancrée' : 'Politique refusée · escalade', result.policy_ok ? 'ok' : 'bad');
      const refreshed = await api('/api/agent/runs/?limit=25');
      paintAgentRuns(refreshed.runs || []);
    } catch (err) {
      $('agentResult').innerHTML = '<div class="note-warn">' + esc(err.message) + '</div>';
      toast(err.message, 'bad');
    } finally {
      setBusy(form, false);
    }
  });
}

function paintAgentRuns(runs) {
  const tbody = $('agentRunRows');
  if (!tbody) return;
  tbody.innerHTML = runs.map((run) =>
    '<tr><td class="mono" title="' + esc(run.thread_id) + '">' + esc(shortHash(run.thread_id)) + '</td><td class="mono">' + esc(run.project_code) + '</td>' +
    '<td>' + esc(run.trigger) + '</td><td>' + esc(run.recommendation || '—') + '</td>' +
    '<td class="num">' + fmt(run.confidence, 2) + '</td><td>' + esc(dt(run.created_at)) + '</td>' +
    '<td><button class="btn btn-ghost btn-sm" data-trace="' + esc(run.thread_id) + '">Trace</button></td></tr>'
  ).join('') || '<tr><td colspan="7">' + emptyBox('Aucune exécution', 'Lancez le premier audit.') + '</td></tr>';
  $$('[data-trace]', tbody).forEach((btn) => btn.addEventListener('click', async () => {
    const box = $('agentTrace');
    box.innerHTML = skeleton();
    try {
      const run = await api('/api/agent/runs/' + encodeURIComponent(btn.getAttribute('data-trace')) + '/');
      box.innerHTML = '<div class="note-ok">' + esc(run.recommendation || '') + ' · confiance ' + fmt(run.confidence, 2) + '</div><div style="height:8px"></div>' + renderTrace(run.steps);
    } catch (err) {
      box.innerHTML = '<div class="note-warn">' + esc(err.message) + '</div>';
    }
  }));
}

function agentResultBox(result) {
  const ml = result.ml || {};
  const qf = result.qf || {};
  const ledger = result.ledger || {};
  return '<div class="note-' + (result.policy_ok ? 'ok' : 'warn') + '"><b>' +
    (result.policy_ok ? 'Politique validée' : 'Politique refusée') + '</b> · ' + esc(result.recommendation || '') + '</div>' +
    '<div class="stat-grid" style="grid-template-columns:repeat(2,1fr);margin-top:10px">' +
      statBox('Thread', result.thread_id || '—', 'confiance ' + fmt(result.confidence, 2)) +
      statBox('Matching', tnd(qf.matching), 'enveloppe ' + tnd(qf.envelope)) +
      statBox('Retard', pct(ml.lag_pct), 'z-score ' + fmt(ml.z_score, 2)) +
      statBox('Règlement', ledger.tx_hash ? shortHash(ledger.tx_hash) : 'aucun', ledger.on_chain ? 'on-chain' : 'chaîne locale') +
    '</div>';
}
/* ---------------------------------------------------------------- profil */
async function renderProfile() {
  const host = $('view');
  const me = S.me || {};
  const citizen = me.citizen || {};
  const city = citizen.municipality || null;
  let budget = null;
  let budgetError = '';
  if (city) {
    try { budget = await getBudget(city); } catch (err) { budgetError = err.message; }
  }

  const capabilities = {
    CITIZEN: ['Déposer une proposition dans sa municipalité', 'Voter une fois par projet', 'Consulter projets, registre et flux live'],
    AUDITOR: ['Voir les anomalies et les métriques ML', 'Ajouter de la télémétrie', 'Lancer l’agent et consulter les traces', 'Déposer une proposition'],
    ADMIN: ['Tout voir, y compris l’audit', 'Changer le statut d’un projet', 'Approuver et déclencher le règlement', 'Ajouter de la télémétrie et lancer l’agent'],
    AGENT: ['Ajouter de la télémétrie', 'Lancer l’agent d’audit', 'Consulter les traces', 'Lecture seule sur les votes'],
  }[me.role] || [];

  const catRows = budget ? Object.keys(budget.by_category || {}).map((key) => ({ key: key, value: Number(budget.by_category[key] || 0) }))
    .sort((a, b) => b.value - a.value) : [];
  const catMax = Math.max(1, ...catRows.map((row) => row.value));

  host.innerHTML =
    '<section class="grid-2 section">' +
      '<div class="card"><div class="card-head"><span class="card-title">Compte</span><span class="card-sub right">JWT · 8 h</span></div>' +
        '<div style="display:flex;align-items:center;gap:14px;margin-bottom:14px">' +
          '<div class="avatar" style="width:52px;height:52px;font-size:20px">' + esc((me.username || '').slice(0, 2)) + '</div>' +
          '<div><div style="font-size:18px;font-weight:800">' + esc(me.username || '—') + '</div>' +
          '<div class="small muted">' + esc(ROLES[me.role] || me.role || '—') + (city ? ' · ' + esc(city) : '') + '</div></div></div>' +
        '<div class="kv"><dt>Nom d’utilisateur</dt><dd>' + esc(me.username || '—') + '</dd>' +
        '<dt>Rôle</dt><dd>' + esc(ROLES[me.role] || me.role || '—') + '</dd>' +
        '<dt>Municipalité</dt><dd>' + esc(city || 'non rattachée') + '</dd>' +
        '<dt>Statut du compte</dt><dd>Actif</dd></div>' +
        '<div style="margin-top:14px"><button id="profileLogout" class="btn btn-ghost" type="button">Se déconnecter</button></div></div>' +
      '<div class="card"><div class="card-head"><span class="card-title">Ce que votre rôle autorise</span></div>' +
        '<div class="stack small">' + capabilities.map((text) => '<div class="note-ok">✔ ' + esc(text) + '</div>').join('') + '</div>' +
        '<div class="hint">Les permissions sont vérifiées côté Django. L’interface masque seulement les actions ; un appel direct hors rôle renvoie 401/403.</div></div>' +
    '</section>' +

    (budget ? '<section class="section"><div class="card"><div class="card-head"><span class="card-title">Enveloppe municipale · ' + esc(budget.code) + '</span><span class="card-sub right">' + esc(budget.governorate) + '</span></div>' +
      '<div class="stat-grid" style="grid-template-columns:repeat(3,1fr)">' +
        statBox('Budget annuel', tnd(budget.annual_tnd), budget.name) +
        statBox('Consommé', tnd(budget.consumed_tnd), 'décaissements cumulés') +
        statBox('Disponible', tnd(budget.available_tnd), 'solde théorique') +
      '</div>' +
      '<div class="bars" style="margin-top:14px">' + (catRows.length ? catRows.map((row) =>
        '<div class="bar-row"><span class="bar-label">' + esc(catLabel(row.key)) + '</span>' +
        '<div class="bar-track"><div class="bar-fill" style="width:' + Math.round(100 * row.value / catMax) + '%"></div></div>' +
        '<span class="bar-value">' + tnd(row.value) + '</span></div>'
      ).join('') : '<div class="empty">Aucune dépense enregistrée.</div>') + '</div>' +
      '<div class="hint">Le budget consommé est calculé comme coût estimé × pourcentage décaissé. Cette valeur est indicative et ne remplace pas la comptabilité officielle.</div></div></section>'
      : '<section class="section"><div class="card">' + emptyBox('Aucune municipalité rattachée', budgetError || 'Ce compte n’a pas de profil citoyen.') + '</div></section>') +

    '<div class="footer-note"><b>Sécurité :</b> le mot de passe est haché par Django ; le jeton porte le rôle et la municipalité. Aucune clé privée blockchain n’est exposée au navigateur.</div>';

  if ($('profileLogout')) $('profileLogout').addEventListener('click', logout);
}

/* Démarrage : le script est chargé en fin de page, les fonctions sont prêtes. */
boot();
