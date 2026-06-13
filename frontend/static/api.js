// Shared API client — reads auth from localStorage
const API = {
  base: '/api/v1',

  getKey() { return localStorage.getItem('api_key'); },
  getUser() {
    try { return JSON.parse(localStorage.getItem('user') || 'null'); } catch { return null; }
  },

  headers(extra = {}) {
    const h = { 'Content-Type': 'application/json', ...extra };
    const key = this.getKey();
    if (key) h['Authorization'] = `Bearer ${key}`;
    return h;
  },

  async request(method, path, body) {
    const opts = { method, headers: this.headers() };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const r = await fetch(this.base + path, opts);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw { status: r.status, data };
    return data;
  },

  get(path) { return this.request('GET', path); },
  post(path, body) { return this.request('POST', path, body); },
  put(path, body) { return this.request('PUT', path, body); },
  del(path) { return this.request('DELETE', path); },

  async uploadFile(path, file) {
    const fd = new FormData();
    fd.append('file', file);
    const r = await fetch(this.base + path, {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${this.getKey()}` },
      body: fd,
    });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw { status: r.status, data };
    return data;
  },

  openStream(path, onToken, onEvent) {
    const key = this.getKey();
    const url = this.base + path + (key ? `?api_key=${encodeURIComponent(key)}` : '');
    const es = new EventSource(url);
    es.addEventListener('token', e => onToken(e.data));
    es.addEventListener('step_start', e => onEvent && onEvent('step_start', JSON.parse(e.data)));
    es.addEventListener('step_done', e => onEvent && onEvent('step_done', JSON.parse(e.data)));
    es.addEventListener('done', e => { onEvent && onEvent('done', JSON.parse(e.data)); es.close(); });
    es.addEventListener('error', e => { onEvent && onEvent('error', e.data); es.close(); });
    return es;
  },

  isLoggedIn() { return !!this.getKey(); },

  login(apiKey, user) {
    localStorage.setItem('api_key', apiKey);
    localStorage.setItem('user', JSON.stringify(user));
  },

  logout() {
    localStorage.removeItem('api_key');
    localStorage.removeItem('user');
    window.location.href = '/marketplace.html';
  },
};

// Shared toast
function showToast(msg, type = 'success') {
  let el = document.getElementById('toast');
  if (!el) {
    el = document.createElement('div');
    el.id = 'toast';
    document.body.appendChild(el);
  }
  el.textContent = msg;
  el.className = `show toast-${type}`;
  setTimeout(() => el.className = '', 2500);
}

// Format cents as $x.xx
function formatCents(c) {
  if (c == null) return '—';
  return '$' + (c / 100).toFixed(4);
}

// Format mtoken price as $/M
function formatPrice(p) {
  if (p == null) return '—';
  return '$' + (p / 1000).toFixed(2) + '/M tok';
}

// Auth guard — call on pages that require login
function requireAuth() {
  if (!API.isLoggedIn()) {
    showAuthModal();
    return false;
  }
  return true;
}

// Render auth modal
function showAuthModal(onSuccess) {
  if (document.getElementById('auth-overlay')) return;

  const overlay = document.createElement('div');
  overlay.id = 'auth-overlay';
  overlay.innerHTML = `
    <div class="auth-box">
      <h2>Sign in to Skills Marketplace</h2>
      <div class="auth-tabs">
        <button class="auth-tab active" onclick="switchAuthTab('login')">Sign In</button>
        <button class="auth-tab" onclick="switchAuthTab('register')">Register</button>
      </div>
      <div id="auth-error" class="alert alert-error hidden"></div>
      <form id="auth-form" onsubmit="submitAuth(event)">
        <div class="form-group" id="name-field" style="display:none">
          <label>Display Name</label>
          <input id="auth-name" placeholder="Your name" />
        </div>
        <div class="form-group">
          <label>Email</label>
          <input id="auth-email" type="email" placeholder="you@example.com" required />
        </div>
        <div class="form-group">
          <label>Password</label>
          <input id="auth-password" type="password" placeholder="Password" required />
        </div>
        <button type="submit" class="btn btn-primary" style="width:100%">
          <span id="auth-btn-text">Sign In</span>
        </button>
      </form>
    </div>
  `;
  document.body.appendChild(overlay);
  window._authSuccess = onSuccess;
}

function switchAuthTab(mode) {
  window._authMode = mode;
  document.querySelectorAll('.auth-tab').forEach((t, i) => {
    t.classList.toggle('active', (i === 0 && mode === 'login') || (i === 1 && mode === 'register'));
  });
  document.getElementById('name-field').style.display = mode === 'register' ? 'block' : 'none';
  document.getElementById('auth-btn-text').textContent = mode === 'register' ? 'Create Account' : 'Sign In';
}

async function submitAuth(e) {
  e.preventDefault();
  const mode = window._authMode || 'login';
  const errEl = document.getElementById('auth-error');
  errEl.classList.add('hidden');

  const body = {
    email: document.getElementById('auth-email').value,
    password: document.getElementById('auth-password').value,
  };
  if (mode === 'register') {
    body.display_name = document.getElementById('auth-name').value;
    body.role = 'both';
  }

  try {
    const data = await API.post(`/auth/${mode}`, body);
    API.login(data.api_key, data);
    document.getElementById('auth-overlay')?.remove();
    if (window._authSuccess) window._authSuccess(data);
    else location.reload();
  } catch (err) {
    errEl.textContent = err.data?.detail || 'Authentication failed';
    errEl.classList.remove('hidden');
  }
}

// Render nav
function renderNav(active) {
  const user = API.getUser();
  const nav = document.querySelector('nav');
  if (!nav) return;

  nav.innerHTML = `
    <span class="nav-brand">skills<span>market</span></span>
    <div class="nav-links">
      <a href="/marketplace.html" class="${active === 'marketplace' ? 'active' : ''}">Marketplace</a>
      <a href="/build.html" class="${active === 'build' ? 'active' : ''}">Build</a>
      <a href="/contribute.html" class="${active === 'contribute' ? 'active' : ''}">Contribute</a>
      <a href="/account.html" class="${active === 'account' ? 'active' : ''}">Account</a>
    </div>
    <div class="nav-right" id="nav-right">
      ${user
        ? `<span class="balance-chip" id="nav-balance">...</span>
           <span>${user.display_name || user.email}</span>
           <button class="btn btn-sm btn-secondary" onclick="API.logout()">Sign out</button>`
        : `<button class="btn btn-sm btn-primary" onclick="showAuthModal()">Sign in</button>`
      }
    </div>
  `;

  if (user) {
    API.get('/auth/me').then(me => {
      const el = document.getElementById('nav-balance');
      if (el) el.textContent = `$${(me.balance_cents / 100).toFixed(2)}`;
    }).catch(() => {});
  }
}
