/* NEXUS-AI Control Centre — static dashboard frontend.
   Works both against the local Python backend (127.0.0.1:8000) and as a
   standalone GitHub Pages static preview. Backend-dependent sections show
   honest "backend unavailable" status when the Python server is not running.
*/
(() => {
  'use strict';

  const $ = id => document.getElementById(id);
  let token = '';
  let uiRole = '';
  let session = 0;
  let backendAvailable = null;

  const operatorButtons = ['btnCycle','btnBacktest'];
  const readerButtons = ['btnRefresh','btnDataHealth'];
  const protectedOutputs = ['output','sysStatus','sysSub','ksStatus','ksSub',
    'mdSource','mdLabel','acctCash','acctEquity','pnlTotal','pnlUnrealised','pnlRealised',
    'positionsList','ordersList','riskList','errorsList','cycleOutput'];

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

  function htmlEscape(text) {
    const d = document.createElement('div');
    d.textContent = text;
    return d.innerHTML;
  }

  function renderList(id, items, emptyMsg, rowFn) {
    const el = $(id);
    if (!items || items.length === 0) {
      el.innerHTML = '<div class="empty">' + htmlEscape(emptyMsg) + '</div>';
      return;
    }
    el.innerHTML = items.map(rowFn).join('');
  }

  function fmtMoney(v) {
    if (v === null || v === undefined || typeof v !== 'number') return '—';
    return (v >= 0 ? '+' : '–') + '$' + Math.abs(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function fmtNum(v, dec = 2) {
    if (v === null || v === undefined || typeof v !== 'number') return '—';
    return v.toLocaleString(undefined, { minimumFractionDigits: dec, maximumFractionDigits: dec });
  }

  function probeBackend() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 3000);
    return fetch('/api/health', { signal: controller.signal, cache: 'no-store' })
      .then(() => { clearTimeout(timeout); backendAvailable = true; })
      .catch(() => { clearTimeout(timeout); backendAvailable = false; })
      .finally(() => updateBackendUI());
  }

  function updateBackendUI() {
    const tag = $('backendTag');
    const dot = $('sysDot');
    if (backendAvailable === true) {
      tag.textContent = 'BACKEND ONLINE — LOCAL SERVER';
      tag.className = 'tag ok';
      if (dot) dot.className = 'dot ok';
    } else if (backendAvailable === false) {
      tag.textContent = 'BACKEND OFFLINE — STATIC PREVIEW';
      tag.className = 'tag alert';
      if (dot) dot.className = 'dot bad';
    } else {
      tag.textContent = 'PROBING BACKEND…';
      tag.className = 'tag warn';
      if (dot) dot.className = 'dot warn';
    }
  }

  function setDotById(id, kind) {
    const el = $(id + 'Dot');
    if (el) el.className = 'dot ' + (kind || 'gray');
  }

  function request(path, method = 'GET', body) {
    if (backendAvailable === false) {
      return Promise.reject(new Error('Backend unavailable — static preview only'));
    }
    if (!token) throw new Error('Dashboard locked. Enter a token and unlock.');
    const requestSession = session;
    const url = new URL(path, window.location.origin);
    if (url.origin !== window.location.origin || url.hash || url.username || url.password) {
      throw new Error('Unsupported endpoint.');
    }
    if (method !== 'GET' && uiRole !== 'operator') throw new Error('Operator interface required.');
    const headers = { 'X-Api-Token': token };
    if (method !== 'GET') headers['Content-Type'] = 'application/json';
    return fetch(url.pathname + url.search, {
      method, headers, cache: 'no-store', credentials: 'omit', redirect: 'error',
      ...(method === 'GET' ? {} : { body: JSON.stringify(body || {}) })
    }).then(async r => {
      if (requestSession !== session) throw new Error('Session changed.');
      if (!r.ok) throw new Error('Request rejected (HTTP ' + r.status + ').');
      return r.json();
    }).then(data => {
      if (requestSession !== session) throw new Error('Session changed.');
      return data;
    });
  }

  function act(id, fn) {
    $(id).onclick = async () => {
      const actionSession = session;
      try {
        const result = await fn();
        if (actionSession === session && token && result) display('output', result);
      } catch (_) {
        if (actionSession === session && token) {
          display('output', 'Request failed or was rejected. Check your role, token, and local configuration.');
        }
      }
    };
  }

  function show(targetId, path) {
    const el = $(targetId);
    if (!el) return;
    el.innerHTML = '<div style="color:var(--muted);font-size:12.5px">Loading…</div>';
    request(path).then(data => {
      el.innerHTML = '<pre>' + JSON.stringify(data, null, 2) + '</pre>';
    }).catch(error => {
      el.innerHTML = '<div class="empty" style="color:var(--red)">' + htmlEscape(error.message) + '</div>';
    });
  }

  function post(path, body) {
    request(path, 'POST', body).then(data => {
      display('output', data);
    }).catch(error => {
      display('output', 'Request failed: ' + htmlEscape(error.message));
    });
  }

  function display(id, value) {
    const el = $(id);
    if (!el) return;
    if (typeof value === 'string') el.textContent = value;
    else if (value && typeof value === 'object') el.innerHTML = '<pre>' + JSON.stringify(value, null, 2) + '</pre>';
    else el.textContent = String(value);
  }

  function clearViews() {
    for (const id of protectedOutputs) {
      const el = $(id);
      if (el) el.innerHTML = '';
    }
    const sys = $('sysStatus');
    if (sys) sys.textContent = '—';
  }

  async function refresh() {
    if (!backendAvailable) {
      showStaticState();
      return;
    }
    try {
      const s = await request('/api/state');
      $('sysStatus').textContent = s.system + ' · ' + s.version;
      $('sysSub').textContent = 'Feed: ' + s.feed_label + ' · Source: ' + s.feed_source;
      setDotById('sys', 'ok');
      $('ksStatus').textContent = s.kill_switch_active ? 'ACTIVE — ORDERS BLOCKED' : 'INACTIVE';
      setDotById('ks', s.kill_switch_active ? 'bad' : 'ok');
      $('mdSource').textContent = 'SYNTHETIC_REPLAY (not live)';
      $('mdLabel').textContent = 'Deterministic test feed — prices are synthetic';
      setDotById('md', 'gray');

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
      renderList('positionsList', positions, 'No open positions', p => {
        const pnl = typeof p.unrealised_pnl === 'number' ? p.unrealised_pnl : 0;
        const kind = pnl >= 0 ? 'ok' : 'bad';
        return '<tr><td>' + htmlEscape(p.instrument_id) + '</td>' +
               '<td>' + fmtNum(p.qty, 4) + '</td>' +
               '<td>$' + fmtNum(p.avg_cost, 4) + '</td>' +
               '<td class="kpi ' + kind + '">' + fmtMoney(pnl) + '</td></tr>';
      });

      const orders = s.recent_orders || [];
      renderList('ordersList', orders, 'No recent orders', o => {
        const payload = typeof o.payload === 'string' ? JSON.parse(o.payload) : o.payload;
        return '<tr><td>' + htmlEscape(o.ts) + '</td>' +
               '<td>' + htmlEscape(payload.client_order_id || '') + '</td>' +
               '<td>' + htmlEscape(payload.state || '') + '</td>' +
               '<td>' + htmlEscape(payload.side || '') + ' ' + fmtNum(payload.qty || 0, 4) + '</td>' +
               '<td>' + fmtNum(payload.filled_qty || 0, 4) + '</td></tr>';
      });

      const rp = s.risk_policy || {};
      renderList('riskList', [
        { label: 'Max order notional', value: '$' + (rp.max_order_notional || 0).toLocaleString() },
        { label: 'Max position notional', value: '$' + (rp.max_position_notional || 0).toLocaleString() },
        { label: 'Max gross exposure', value: '$' + (rp.max_gross_exposure || 0).toLocaleString() },
        { label: 'Kill switch', value: rp.kill_switch_active ? 'ACTIVE' : 'OFF' },
        { label: 'Live trading', value: rp.live_trading_enabled ? 'ENABLED' : 'DISABLED' }
      ], 'No risk data', r => '<tr><td>' + htmlEscape(r.label) + '</td><td>' + htmlEscape(r.value) + '</td></tr>');

      const incidents = s.recent_audit || [];
      const errorItems = incidents.filter(i => {
        const p = typeof i.payload === 'string' ? JSON.parse(i.payload) : i.payload;
        return p && (p.state === 'REJECTED' || p.kind === 'incident');
      });
      renderList('errorsList', errorItems, 'No errors or incidents', i => {
        const p = typeof i.payload === 'string' ? JSON.parse(i.payload) : i.payload;
        return '<tr><td>' + htmlEscape(i.ts) + '</td>' +
               '<td>' + htmlEscape(i.kind || '') + '</td>' +
               '<td>' + htmlEscape(String(p.reason || p.kind || '')) + '</td></tr>';
      });

      const opPanel = $('operatorPanel');
      if (opPanel) opPanel.style.display = (token && uiRole === 'operator') ? 'block' : 'none';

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
      showStaticState();
      display('output', 'Refresh failed: ' + htmlEscape(e.message));
    }
  }

  function showStaticState() {
    $('sysStatus').textContent = 'Backend offline';
    $('sysSub').textContent = 'Run locally: python3 -m nexus_ai.server';
    setDotById('sys', 'bad');
    $('ksStatus').textContent = 'UNKNOWN';
    setDotById('ks', 'gray');
    $('mdSource').textContent = 'UNAVAILABLE';
    $('mdLabel').textContent = 'Backend required for market data';
    setDotById('md', 'gray');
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
    display('output', 'Backend not available. This is a static GitHub Pages preview.');
  }

  $('unlock').onclick = async () => {
    const unlockSession = ++session;
    clearViews();
    token = $('accessToken').value.trim();
    $('accessToken').value = '';
    uiRole = $('accessRole').value === 'operator' ? 'operator' : 'reader';
    $('accessState').textContent = token ? 'Token in memory; server verifies role on every request.' : 'Locked. No protected requests are sent.';
    if (token) {
      if (!backendAvailable) {
        display('output', 'Backend unavailable — cannot authenticate. Run the server locally.');
      } else {
        try {
          await probeBackend();
          await refresh();
        } catch (_) {
          if (unlockSession === session && token) display('output', 'Access denied or service unavailable.');
        }
      }
    }
  };

  $('lock').onclick = () => {
    ++session; token = ''; uiRole = '';
    $('accessToken').value = '';
    clearViews();
    $('accessState').textContent = 'Locked. No protected requests are sent.';
    showStaticState();
  };

  act('btnRefresh', refresh);
  act('btnDataHealth', () => show('output', '/api/data/health'));
  act('btnKill', () => window.confirm('Emergency stop: block all new orders?') ? post('/api/kill-switch', { active: true }) : null);
  act('btnKillOff', () => window.prompt('Type CONFIRM to reset the emergency stop:') === 'CONFIRM' ? post('/api/kill-switch', { active: false, confirm: 'CONFIRM' }) : null);
  act('btnCycle', () => post('/api/cycle', {}));
  act('btnBacktest', () => post('/api/backtest', { instrument_id: 'EURUSD.SPOT' }));

  updateBackendUI();
  probeBackend();
  showStaticState();
})();