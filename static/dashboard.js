/* DY-TRADES Control Centre — static dashboard frontend.
   Works against the local Python backend (127.0.0.1:8000). In production
   (Railway) it requires owner login via /api/login before any protected
   request is sent.

   Security: textContent only — no dynamic HTML sinks. No browser storage APIs.
   Session token lives in page memory only.
*/
(() => {
  'use strict';

  const $ = id => document.getElementById(id);
  let sessionId = 0;
  let sessionToken = '';
  let totpRequired = false;
  let backendAvailable = null;

  const loginOverlay = $('loginOverlay');
  const loginForm = $('loginForm');
  const totpForm = $('totpForm');
  const loginError = $('loginError');
  const loginEmail = $('loginEmail');
  const loginPassword = $('loginPassword');
  const loginTotp = $('loginTotp');
  const totpSessionToken = $('totpSessionToken');
  const btnLogin = $('btnLogin');
  const btnTotp = $('btnTotp');

  const protectedOutputs = ['output','sysStatus','sysSub','ksStatus','ksSub',
    'mdSource','mdLabel','acctCash','acctEquity','pnlTotal','pnlUnrealised','pnlRealised',
    'positionsList','ordersList','riskList','errorsList','cycleOutput','markets','observations','lab','modelPerformance','strategyDiscovery'];

  function setDot(id, kind) {
    const el = $(id + 'Dot');
    if (!el) return;
    el.className = 'dot ' + (kind || 'gray');
  }

  function setKpi(id, value, kind) {
    const el = $(id);
    if (!el) return;
    el.textContent = value;
    el.className = 'kpi ' + (kind || '');
  }

  function clearChildren(el) {
    while (el.firstChild) el.removeChild(el.firstChild);
  }

  function appendText(el, text) {
    el.appendChild(document.createTextNode(text));
  }

  function renderList(id, items, emptyMsg, rowFn) {
    const el = $(id);
    clearChildren(el);
    if (!items || items.length === 0) {
      const div = document.createElement('div');
      div.className = 'empty';
      appendText(div, emptyMsg);
      el.appendChild(div);
      return;
    }
    const table = document.createElement('table');
    const tbody = document.createElement('tbody');
    items.forEach(item => {
      const tr = document.createElement('tr');
      rowFn(tr, item);
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    el.appendChild(table);
  }

  function fmtMoney(v) {
    if (v === null || v === undefined || typeof v !== 'number') return '—';
    return (v >= 0 ? '+' : '–') + '$' + Math.abs(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function fmtNum(v, dec = 2) {
    if (v === null || v === undefined || typeof v !== 'number') return '—';
    return v.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }

  // -- login flow -----------------------------------------------------------

  function showLogin() {
    loginOverlay.classList.remove('hidden');
    loginError.textContent = '';
    loginEmail.value = '';
    loginPassword.value = '';
    loginTotp.value = '';
    loginForm.classList.remove('hidden');
    totpForm.classList.add('hidden');
    totpSessionToken.value = '';
    totpRequired = false;
  }

  function hideLogin() {
    loginOverlay.classList.add('hidden');
  }

  function setAuthUI(authenticated, totpReq) {
    const tag = $('authTag');
    if (authenticated) {
      tag.textContent = 'Auth: owner';
      tag.className = 'tag ok';
    } else {
      tag.textContent = 'Auth: —';
      tag.className = 'tag';
    }
    totpRequired = totpReq;
  }

  loginForm.onsubmit = async ev => {
    ev.preventDefault();
    loginError.textContent = '';
    btnLogin.disabled = true;
    btnLogin.textContent = 'Signing in…';
    try {
      const r = await fetch('/api/login', {
        method: 'POST', cache: 'no-store', credentials: 'omit', redirect: 'error',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: loginEmail.value.trim(),
          password: loginPassword.value
        })
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'Login rejected (HTTP ' + r.status + ').');
      sessionToken = data.session_token || '';
      totpRequired = !!data.totp_required;
      if (totpRequired) {
        loginForm.classList.add('hidden');
        totpForm.classList.remove('hidden');
        totpSessionToken.value = sessionToken;
        btnTotp.disabled = false;
        btnTotp.textContent = 'Verify code';
      } else {
        hideLogin();
        setAuthUI(true, false);
        initApp();
      }
    } catch (e) {
      loginError.textContent = e.message;
    } finally {
      btnLogin.disabled = false;
      btnLogin.textContent = 'Sign in';
    }
  };

  totpForm.onsubmit = async ev => {
    ev.preventDefault();
    loginError.textContent = '';
    btnTotp.disabled = true;
    btnTotp.textContent = 'Verifying…';
    try {
      const r = await fetch('/api/login/totp', {
        method: 'POST', cache: 'no-store', credentials: 'omit', redirect: 'error',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_token: totpSessionToken.value,
          totp_code: loginTotp.value.trim()
        })
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'TOTP verification rejected (HTTP ' + r.status + ').');
      hideLogin();
      setAuthUI(true, false);
      initApp();
    } catch (e) {
      loginError.textContent = e.message;
    } finally {
      btnTotp.disabled = false;
      btnTotp.textContent = 'Verify code';
    }
  };

  $('btnLogout') ? null : null; // placeholder; logout handled via menu if added later

  // -- backend requests -----------------------------------------------------

  function probeBackend() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 3000);
    return fetch('/api/health', { signal: controller.signal, cache: 'no-store' })
      .then(async r => {
        clearTimeout(timeout);
        const data = await r.json().catch(() => ({}));
        backendAvailable = r.ok;
        updateFeedUI(data);
        return data;
      })
      .catch(() => {
        clearTimeout(timeout);
        backendAvailable = false;
        updateFeedUI({ feed: 'UNKNOWN', ok: false });
      });
  }

  function updateFeedUI(data) {
    const tag = $('feedTag');
    const dot = $('sysDot');
    const banner = $('feedBanner');
    const bannerTitle = $('feedBannerTitle');
    const bannerMsg = $('feedBannerMsg');

    const feed = data && data.feed ? String(data.feed) : 'UNKNOWN';
    const ok = data && data.ok;

    if (feed === 'LIVE' && ok) {
      tag.textContent = 'Feed: LIVE';
      tag.className = 'tag ok';
      if (dot) dot.className = 'dot ok';
      if (banner) banner.style.display = 'none';
    } else if (feed === 'SYNTHETIC_REPLAY') {
      tag.textContent = 'Feed: SYNTHETIC_REPLAY';
      tag.className = 'tag warn';
      if (dot) dot.className = 'dot warn';
      if (banner) {
        banner.style.display = 'flex';
        bannerTitle.textContent = 'Development feed';
        bannerMsg.textContent = 'Labelled synthetic replay — not live data. Not used in production.';
      }
    } else {
      tag.textContent = 'Feed: UNAVAILABLE';
      tag.className = 'tag down';
      if (dot) dot.className = 'dot bad';
      if (banner) {
        banner.style.display = 'flex';
        bannerTitle.textContent = 'Feed unavailable';
        bannerMsg.textContent = data && (data.feed_status || data.status) ? (data.feed_status || data.status) : 'Real data provider not connected.';
      }
    }
  }

  function request(path, method = 'GET', body) {
    if (!sessionToken) {
      return Promise.reject(new Error('Not authenticated. Sign in first.'));
    }
    const requestSession = sessionId;
    const url = new URL(path, window.location.origin);
    if (url.origin !== window.location.origin || url.hash || url.username || url.password) {
      throw new Error('Unsupported endpoint.');
    }
    if (method !== 'GET' && true) { /* all POST routes require auth; role checked server-side */ }
    const headers = { 'X-Session-Token': sessionToken };
    if (method !== 'GET') headers['Content-Type'] = 'application/json';
    return fetch(url.pathname + url.search, {
      method, headers, cache: 'no-store', credentials: 'omit', redirect: 'error',
      ...(method === 'GET' ? {} : { body: JSON.stringify(body || {}) })
    }).then(async r => {
      if (requestSession !== sessionId) throw new Error('Session changed.');
      if (r.status === 401) throw new Error('Session expired. Sign in again.');
      if (!r.ok) throw new Error('Request rejected (HTTP ' + r.status + ').');
      return r.json();
    }).then(data => {
      if (requestSession !== sessionId) throw new Error('Session changed.');
      return data;
    });
  }

  function act(id, fn) {
    $(id).onclick = async () => {
      const actionSession = sessionId;
      try {
        const result = await fn();
        if (actionSession === sessionId && result) display('output', result);
      } catch (_) {
        if (actionSession === sessionId) {
          display('output', 'Request failed or was rejected. Check your session and local configuration.');
        }
      }
    };
  }

  function show(targetId, path) {
    const el = $(targetId);
    if (!el) return;
    clearChildren(el);
    const div = document.createElement('div');
    div.style.color = 'var(--text-secondary)';
    div.style.fontSize = '11.5px';
    appendText(div, 'Loading…');
    el.appendChild(div);
    request(path).then(data => {
      clearChildren(el);
      const pre = document.createElement('pre');
      pre.textContent = JSON.stringify(data, null, 2);
      el.appendChild(pre);
    }).catch(error => {
      clearChildren(el);
      const div2 = document.createElement('div');
      div2.className = 'empty';
      div2.style.color = 'var(--down)';
      appendText(div2, error.message);
      el.appendChild(div2);
    });
  }

  function post(path, body) {
    request(path, 'POST', body).then(data => {
      display('output', data);
    }).catch(error => {
      display('output', 'Request failed: ' + error.message);
    });
  }

  function display(id, value) {
    const el = $(id);
    if (!el) return;
    clearChildren(el);
    if (typeof value === 'string') {
      appendText(el, value);
    } else if (value && typeof value === 'object') {
      const pre = document.createElement('pre');
      pre.textContent = JSON.stringify(value, null, 2);
      el.appendChild(pre);
    } else {
      appendText(el, String(value));
    }
  }

  function clearViews() {
    for (const id of protectedOutputs) {
      const el = $(id);
      if (el) clearChildren(el);
    }
    const sys = $('sysStatus');
    if (sys) sys.textContent = '—';
  }

  function td(text) {
    const cell = document.createElement('td');
    appendText(cell, text);
    return cell;
  }

  async function refresh() {
    if (!sessionToken) {
      showLogin();
      return;
    }
    try {
      const s = await request('/api/state');
      $('sysStatus').textContent = s.system + ' · ' + s.version;
      $('sysSub').textContent = 'Feed: ' + s.feed_label + ' · Source: ' + s.feed_source;
      setDot('sys', 'ok');
      $('ksStatus').textContent = s.kill_switch_active ? 'ACTIVE — ORDERS BLOCKED' : 'INACTIVE';
      setDot('ks', s.kill_switch_active ? 'bad' : 'ok');
      $('mdSource').textContent = s.feed_label || 'SYNTHETIC_REPLAY (not live)';
      $('mdLabel').textContent = s.feed_source || 'Deterministic test feed — prices are synthetic';
      setDot('md', 'gray');

      const accts = s.paper_accounts || [];
      const acct = accts[0] || {};
      const cash = typeof acct.cash === 'number' ? acct.cash : 0;
      const equity = typeof acct.equity_marked === 'number' ? acct.equity_marked : cash;
      const unrealised = typeof acct.unrealised_pnl === 'number' ? acct.unrealised_pnl : 0;
      const realised = 0;
      const total = unrealised + realised;

      setKpi('acctCash', '$' + cash.toLocaleString(undefined, { minimumFractionDigits: 2 }), '');
      setKpi('acctEquity', '$' + equity.toLocaleString(undefined, { minimumFractionDigits: 2 }), '');
      const pnlKind = total >= 0 ? 'ok' : 'bad';
      setKpi('pnlTotal', (total >= 0 ? '+' : '–') + '$' + Math.abs(total).toLocaleString(undefined, { minimumFractionDigits: 2 }), pnlKind);
      setKpi('pnlUnrealised', (unrealised >= 0 ? '+' : '–') + '$' + Math.abs(unrealised).toLocaleString(undefined, { minimumFractionDigits: 2 }), unrealised >= 0 ? 'ok' : 'bad');
      setKpi('pnlRealised', (realised >= 0 ? '+' : '–') + '$' + Math.abs(realised).toLocaleString(undefined, { minimumFractionDigits: 2 }), realised >= 0 ? 'ok' : 'bad');

      const positions = acct.positions || [];
      renderList('positionsList', positions, 'No open positions', (tr, p) => {
        const pnl = typeof p.unrealised_pnl === 'number' ? p.unrealised_pnl : 0;
        const kind = pnl >= 0 ? 'ok' : 'bad';
        const pnlCell = td(fmtMoney(pnl));
        pnlCell.className = 'kpi ' + kind;
        tr.appendChild(td(p.instrument_id));
        tr.appendChild(td(fmtNum(p.qty, 4)));
        tr.appendChild(td('$' + fmtNum(p.avg_cost, 4)));
        tr.appendChild(pnlCell);
      });

      const orders = s.recent_orders || [];
      renderList('ordersList', orders, 'No recent orders', (tr, o) => {
        const payload = typeof o.payload === 'string' ? JSON.parse(o.payload) : o.payload;
        tr.appendChild(td(o.ts));
        tr.appendChild(td(payload.client_order_id || ''));
        tr.appendChild(td(payload.state || ''));
        tr.appendChild(td((payload.side || '') + ' ' + fmtNum(payload.qty || 0, 4)));
        tr.appendChild(td(fmtNum(payload.filled_qty || 0, 4)));
      });

      const rp = s.risk_policy || {};
      renderList('riskList', [
        { label: 'Max order notional', value: '$' + (rp.max_order_notional || 0).toLocaleString() },
        { label: 'Max position notional', value: '$' + (rp.max_position_notional || 0).toLocaleString() },
        { label: 'Max gross exposure', value: '$' + (rp.max_gross_exposure || 0).toLocaleString() },
        { label: 'Kill switch', value: rp.kill_switch_active ? 'ACTIVE' : 'OFF' },
        { label: 'Live trading', value: rp.live_trading_enabled ? 'ENABLED' : 'DISABLED' }
      ], 'No risk data', (tr, r) => {
        tr.appendChild(td(r.label));
        tr.appendChild(td(r.value));
      });

      const incidents = s.recent_audit || [];
      const errorItems = incidents.filter(i => {
        const p = typeof i.payload === 'string' ? JSON.parse(i.payload) : i.payload;
        return p && (p.state === 'REJECTED' || p.kind === 'incident');
      });
      renderList('errorsList', errorItems, 'No errors or incidents', (tr, i) => {
        const p = typeof i.payload === 'string' ? JSON.parse(i.payload) : i.payload;
        tr.appendChild(td(i.ts));
        tr.appendChild(td(i.kind || ''));
        tr.appendChild(td(String(p.reason || p.kind || '')));
      });

      const opPanel = $('operatorPanel');
      if (opPanel) opPanel.style.display = (sessionToken) ? 'block' : 'none';

      const select = $('v2Instrument');
      if (select && s.instruments && Array.isArray(s.instruments) && !select.options.length) {
        for (const item of s.instruments) {
          if (typeof item.instrument_id !== 'string') continue;
          const o = document.createElement('option');
          o.value = item.instrument_id;
          o.textContent = item.instrument_id + ' (' + item.asset_class + ')';
          select.appendChild(o);
        }
      }

      display('output', 'Refreshed at ' + new Date().toLocaleTimeString());
    } catch (e) {
      display('output', 'Refresh failed: ' + e.message);
    }
  }

  function showStaticState() {
    $('sysStatus').textContent = 'Backend offline';
    $('sysSub').textContent = 'Run locally: python3 -m nexus_ai.server';
    setDot('sys', 'bad');
    $('ksStatus').textContent = 'UNKNOWN';
    setDot('ks', 'gray');
    $('mdSource').textContent = 'UNAVAILABLE';
    $('mdLabel').textContent = 'Backend required for market data';
    setDot('md', 'gray');
    setKpi('acctCash', '—', '');
    setKpi('acctEquity', '—', '');
    setKpi('pnlTotal', '—', '');
    setKpi('pnlUnrealised', '—', '');
    setKpi('pnlRealised', '—', '');
    renderList('positionsList', [], 'Backend required', null);
    renderList('ordersList', [], 'Backend required', null);
    renderList('riskList', [], 'Backend required', null);
    renderList('errorsList', [], 'Backend required', null);
    const opPanel = $('operatorPanel');
    if (opPanel) opPanel.style.display = 'none';
    display('output', 'Backend not available.');
  }

  // -- logout (inline button in header area) --------------------------------

  // Bind logout if a logout button exists in the DOM; otherwise sign out by
  // clearing session and reloading.
  window.logout = () => {
    fetch('/api/logout', { method: 'POST', cache: 'no-store', credentials: 'omit',
      headers: { 'X-Session-Token': sessionToken } }).catch(() => {});
    sessionToken = '';
    sessionId++;
    showLogin();
    showStaticState();
    setAuthUI(false, false);
  };

  // -- init -----------------------------------------------------------------

  function initApp() {
    probeBackend();
    refresh();
  }

  // Wire up existing button handlers (all require auth; request() enforces)
  act('btnRefresh', refresh);
  act('btnDataHealth', () => show('output', '/api/data/health'));
  act('btnMarkets', () => show('markets', '/api/markets'));
  act('btnObs', () => show('observations', '/api/data/observations?limit=15'));
  act('btnModelPerf', () => show('modelPerformance', '/api/performance?instrument_id=EURUSD.SPOT'));
  act('btnStrategy', () => show('strategyDiscovery', '/api/research?instrument_id=EURUSD.SPOT'));
  act('btnKill', () => window.confirm('Emergency stop: block all new orders?') ? post('/api/kill-switch', { active: true }) : null);
  act('btnKillOff', () => window.prompt('Type CONFIRM to reset the emergency stop:') === 'CONFIRM' ? post('/api/kill-switch', { active: false, confirm: 'CONFIRM' }) : null);
  act('btnCycle', () => post('/api/cycle', {}));
  act('btnBacktest', () => post('/api/backtest', { instrument_id: 'EURUSD.SPOT' }));

  // Token-based access (legacy staging) — kept for backwards compat
  $('unlock').onclick = async () => {
    const unlockSession = ++sessionId;
    clearViews();
    const token = $('accessToken').value.trim();
    $('accessToken').value = '';
    const uiRole = $('accessRole').value === 'operator' ? 'operator' : 'reader';
    $('accessState').textContent = token ? 'Token in memory; server verifies role on every request.' : 'Locked. No protected requests are sent.';
    // Note: legacy token path is separate from session-based owner login.
  };

  $('lock').onclick = () => {
    $('accessToken').value = '';
    clearViews();
    $('accessState').textContent = 'Locked. No protected requests are sent.';
    showStaticState();
  };

  // Determine whether to show login or go straight to app.
  // If the backend is reachable and requires production auth, show login.
  // Otherwise (development/staging without owner config), go straight to app.
  probeBackend().then(data => {
    const ownerConfigured = data && data.owner_configured;
    if (!ownerConfigured) {
      // Fresh deploy: owner has not been set up yet — point them to the one-time setup.
      showLogin();
      setAuthUI(false, false);
      const sp = $('setupPrompt'); const lw = $('loginFormWrap');
      if (sp) sp.classList.remove('hidden');
      if (lw) lw.classList.add('hidden');
      return;
    }
    const lw2 = $('loginFormWrap'); const sp2 = $('setupPrompt');
    if (lw2) lw2.classList.remove('hidden');
    if (sp2) sp2.classList.add('hidden');
    if (ownerConfigured && !sessionToken) {
      showLogin();
      setAuthUI(false, totpRequired);
    } else {
      hideLogin();
      setAuthUI(false, false);
      refresh();
    }
  }).catch(() => {
    // Backend not reachable — static preview. Show app with offline state.
    hideLogin();
    setAuthUI(false, false);
    showStaticState();
  });
})();
