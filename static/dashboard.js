/* DY-TRADES Control Centre — static dashboard frontend.
   Works against the local Python backend (127.0.0.1:8000). In production
   (Railway) it requires owner login via /api/login before any protected
   request is sent.

   Security: textContent only — no dynamic HTML sinks. No browser storage APIs.
   Session token lives in page memory only. No requests are made before the
   user unlocks the dashboard (owner login or local token), and locked or
   changed credentials invalidate every in-flight response.
*/
(() => {
  'use strict';

  const $ = id => document.getElementById(id);

  // -- in-memory auth state (never storage, never URL, never logs) --
  let token = '';              // legacy staging token (legacy token path)
  let legacyRole = '';         // legacy role from the selector: 'reader' | 'operator'
  let sessionToken = '';       // owner session token from /api/login (production)
  let uiRole = '';             // legacy selector role (controls gate)
  let session = 0;             // invalidate in-flight responses when locking or changing token

  // -- reader/operator gated controls (server re-checks role on every request) --
  const operatorButtons = ['btnCycle', 'btnBacktest', 'btnKill', 'btnKillOff', 'btnLab'];
  const readerButtons = ['btnRefresh', 'btnMarkets', 'btnPredictions', 'btnDataHealth',
    'btnObs', 'btnResearch3', 'btnModelPerf', 'archiveReport', 'p4bArchive'];
  const protectedOutputs = ['output', 'sysline', 'sysStatus', 'sysSub', 'ksStatus', 'ksSub',
    'mdSource', 'mdLabel', 'acctCash', 'acctEquity', 'pnlTotal', 'pnlUnrealised', 'pnlRealised',
    'positionsList', 'ordersList', 'riskList', 'errorsList', 'cycleOutput', 'markets',
    'observations', 'lab', 'modelPerformance', 'research3', 'predictions', 'accounts',
    'archivePredictionResult', 'p4bArchiveResult'];

  const allowedPaths = new Set(['/api/state', '/api/markets', '/api/predictions',
    '/api/predictions/archive/performance', '/api/data/health', '/api/lab',
    '/api/data/observations', '/api/research', '/api/models/performance',
    '/api/data/archive-status', '/api/cycle', '/api/backtest', '/api/kill-switch']);

  function authorityRole() {
    if (sessionToken) return 'operator';
    return legacyRole || uiRole || 'reader';
  }

  function controls() {
    const hasAuthority = !!(sessionToken || token);
    const role = authorityRole();
    for (const id of readerButtons) { const el = $(id); if (el) el.disabled = !hasAuthority; }
    for (const id of operatorButtons) { const el = $(id); if (el) el.disabled = !hasAuthority || role !== 'operator'; }
  }

  // -- redaction helpers (defense in depth before any value is displayed) --

  function redact(key, value) {
    if (/password|secret|token|api.?key|authorization|credential|private.?key|raw.?body|request_description|error|exception|traceback/i.test(key)) return '[redacted]';
    if (typeof value !== 'string') return value;
    let text = token ? value.split(token).join('[redacted]') : value;
    if (sessionToken) text = text.split(sessionToken).join('[redacted]');
    return text.replace(/\b(password|secret|token|api[_-]?key|authorization)=([^\s&]+)/gi, '$1=[redacted]');
  }

  function clean(value, depth = 0) {
    if (depth > 32) return '[depth limit]';
    if (Array.isArray(value)) return value.map(item => clean(item, depth + 1));
    if (value && typeof value === 'object') {
      const result = Object.create(null);
      for (const [key, item] of Object.entries(value)) {
        const safeKey = redact('', key);
        const safeValue = redact(key, item);
        result[safeKey] = safeValue === item ? clean(item, depth + 1) : safeValue;
      }
      return result;
    }
    return redact('', value);
  }

  function display(id, value) {
    const el = $(id);
    if (!el) return;
    clearChildren(el);
    if (typeof value === 'string') {
      el.textContent = redact('', value);
    } else if (value && typeof value === 'object') {
      el.textContent = JSON.stringify(clean(value), null, 2);
    } else {
      el.textContent = redact('', String(value));
    }
  }

  function instrument() {
    const value = $('v2Instrument').value;
    if (!/^[A-Za-z0-9_.:-]{1,80}$/.test(value)) throw new Error('Invalid instrument.');
    return value;
  }

  function clearChildren(el) {
    while (el.firstChild) el.removeChild(el.firstChild);
  }

  function appendText(el, text) {
    el.appendChild(document.createTextNode(redact('', String(text))));
  }

  function setDot(id, kind) {
    const el = $(id + 'Dot');
    if (!el) return;
    el.className = 'dot ' + (kind || 'gray');
  }

  function setKpi(id, value, kind) {
    const el = $(id);
    if (!el) return;
    el.textContent = redact('', value);
    el.className = 'kpi ' + (kind || '');
  }

  function td(text) {
    const cell = document.createElement('td');
    appendText(cell, text);
    return cell;
  }

  function renderList(id, items, emptyMsg, rowFn) {
    const el = $(id);
    if (!el) return;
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

  function fmtMoneyStatic(v) {
    if (v === null || v === undefined || typeof v !== 'number') return '—';
    return (v < 0 ? '–' : '') + '$' + Math.abs(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function ageLabel(ts) {
    if (!ts || typeof ts !== 'string') return null;
    const d = new Date(ts);
    if (isNaN(d.getTime())) return null;
    const sec = Math.max(0, Math.round((Date.now() - d.getTime()) / 1000));
    if (sec < 60) return sec + 's';
    const min = Math.round(sec / 60);
    if (min < 60) return min + 'm';
    const hr = Math.round(min / 60);
    if (hr < 24) return hr + 'h';
    return Math.round(hr / 24) + 'd';
  }

  // --- login flow (production owner login) ----------------------------------------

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

  let totpRequired = false;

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

  // -- feed probe (only after authentication; never before unlock) ------------------

  function probeBackend() {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 3000);
    return fetch('/api/health', { signal: controller.signal, cache: 'no-store' })
      .then(async r => {
        clearTimeout(timeout);
        const data = await r.json().catch(() => ({}));
        updateFeedUI(data);
        return data;
      })
      .catch(() => {
        clearTimeout(timeout);
        updateFeedUI({ feed: 'UNKNOWN', ok: false });
      });
  }

  function updateFeedUI(data) {
    const tag = $('feedTag');
    const dot = $('sysDot');
    const heroDot = $('heroDot');
    const heroFeed = $('heroFeed');
    const banner = $('feedBanner');
    const bannerTitle = $('feedBannerTitle');
    const bannerMsg = $('feedBannerMsg');

    const feed = data && data.feed ? String(data.feed) : 'UNKNOWN';
    const ok = data && data.ok;

    if (feed === 'LIVE' && ok) {
      tag.textContent = 'Feed: LIVE';
      tag.className = 'tag ok';
      if (dot) dot.className = 'dot ok';
      if (heroDot) heroDot.className = 'dot ok';
      if (heroFeed) heroFeed.textContent = 'Feed: LIVE';
      if (banner) banner.style.display = 'none';
    } else if (feed === 'SYNTHETIC_REPLAY') {
      tag.textContent = 'Feed: SYNTHETIC_REPLAY';
      tag.className = 'tag warn';
      if (dot) dot.className = 'dot warn';
      if (heroDot) heroDot.className = 'dot warn';
      if (heroFeed) heroFeed.textContent = 'Feed: SYNTHETIC_REPLAY';
      if (banner) {
        banner.style.display = 'flex';
        bannerTitle.textContent = 'Development feed';
        bannerMsg.textContent = 'Labelled synthetic replay — not live data. Not used in production.';
      }
    } else {
      tag.textContent = 'Feed: UNAVAILABLE';
      tag.className = 'tag down';
      if (dot) dot.className = 'dot bad';
      if (heroDot) heroDot.className = 'dot bad';
      if (heroFeed) heroFeed.textContent = 'Feed: UNAVAILABLE';
      if (banner) {
        banner.style.display = 'flex';
        bannerTitle.textContent = 'Feed unavailable';
        bannerMsg.textContent = data && (data.feed_status || data.status) ? (data.feed_status || data.status) : 'Real data provider not connected.';
      }
    }
  }

  // -- backend requests --------------------------------------------------------------

  function request(path, method = 'GET', body) {
    if (!sessionToken && !token) {
      return Promise.reject(new Error('Dashboard locked.'));
    }
    const requestSession = session;
    const url = new URL(path, window.location.origin);
    if (url.origin !== window.location.origin || !allowedPaths.has(url.pathname) || url.hash || url.username || url.password) {
      throw new Error('Unsupported endpoint.');
    }
    const legacy = !sessionToken;
    if (method !== 'GET' && authorityRole() !== 'operator') throw new Error('Operator interface required.');
    const headers = {};
    if (legacy) headers['X-Api-Token'] = token;
    else headers['X-Session-Token'] = sessionToken;
    if (method !== 'GET') headers['Content-Type'] = 'application/json';
    return fetch(url.pathname + url.search, {
      method, headers, cache: 'no-store', credentials: 'omit', redirect: 'error',
      ...(method === 'GET' ? {} : { body: JSON.stringify(body || {}) })
    }).then(async r => {
      if (requestSession !== session) throw new Error('Session changed.');
      if (r.status === 401) throw new Error('Session expired. Sign in again.');
      if (!r.ok) throw new Error('Request rejected (HTTP ' + r.status + ').');
      const data = await r.json();
      if (requestSession !== session) throw new Error('Session changed.');
      return data;
    });
  }

  function act(id, fn) {
    $(id).onclick = async () => {
      const actionSession = session;
      try {
        await fn();
      } catch (_) {
        if (actionSession === session && (sessionToken || token)) {
          display('output', 'Request failed or was rejected. Check your session and local configuration.');
        }
      }
    };
  }

  function show(targetId, path) {
    request(path).then(data => display(targetId, data)).catch(() => {});
  }

  function post(path, body) {
    request(path, 'POST', body).then(data => {
      display('output', data);
    }).catch(error => {
      display('output', 'Request failed: ' + error.message);
    });
  }

  function clearViews() {
    $('v2Instrument').replaceChildren();
    for (const id of protectedOutputs) {
      const el = $(id);
      if (el) el.textContent = '';
    }
    // New B4 surfaces.
    for (const id of ['heroEquity', 'heroSub', 'heroUnrealised', 'heroCash', 'heroPositions', 'heroStamp', 'heroFeed', 'heroLineNote', 'equityLineEmpty']) {
      const el = $(id);
      if (el) el.textContent = '';
    }
    const heroDot = $('heroDot'); if (heroDot) heroDot.className = 'dot gray';
    const heroStamp = $('heroStamp'); if (heroStamp) heroStamp.textContent = '—';
    const heroSub = $('heroSub'); if (heroSub) heroSub.textContent = 'Equity (marked) — unavailable';
    const heroLineNote = $('heroLineNote'); if (heroLineNote) heroLineNote.textContent = 'Equity line';
    const equityLineEmpty = $('equityLineEmpty'); if (equityLineEmpty) equityLineEmpty.textContent = 'Equity time series not available yet — no snapshot history recorded.';
    for (const id of ['tapeRow', 'caseFiles', 'markets']) {
      const el = $(id); if (el) clearChildren(el);
    }
    const tapeLabel = $('tapeSection');
    if (tapeLabel) tapeLabel.querySelector('.tape-label').textContent = 'Win / loss tape — recent predictions';
    setDot('cases', 'gray');
    const strip = $('stripKillStatus');
    if (strip) {
      strip.textContent = '—';
      strip.className = 'kill-status gray';
    }
    for (const d of ['sys', 'ks', 'md', 'pos', 'ord', 'err']) setDot(d, 'gray');
    const sysStatus = $('sysStatus');
    if (sysStatus) sysStatus.textContent = '—';
    const sysSub = $('sysSub');
    if (sysSub) sysSub.textContent = 'Locked';
    const sysline = $('sysline');
    if (sysline) sysline.textContent = 'Locked';
    const feedTag = $('feedTag');
    if (feedTag) { feedTag.textContent = 'Feed: —'; feedTag.className = 'tag'; }
    const banner = $('feedBanner');
    if (banner) banner.style.display = 'none';
  }

  // -- honest archive verdict (fixture counts are never promoted to verified) --

  function acquisitionStatus(data) {
    const s = data && data.acceptance_stages || {};
    const number = value => Number.isSafeInteger(value) && value >= 0 ? value : 0;
    return {
      archive_status: data && data.status || 'NOT_CONFIGURED',
      'request attempted': 'Recorded attempts: ' + number(s.recorded_attempts) + ' (unverified; fixtures may be included)',
      'provider connectivity verified': 'UNVERIFIED',
      'genuine market response received': 'UNVERIFIED',
      'raw response archived': 'Unverified receipt count: ' + number(s.raw_responses_archived),
      'observations accepted': 'Unverified accepted receipt count: ' + number(s.accepted_receipts_unverified),
      'observations persisted': 'Unverified observation-link count: ' + number(s.observation_links_unverified),
      'database reopened successfully': 'NOT ESTABLISHED BY DASHBOARD',
      'historical coverage verified': 'UNVERIFIED',
      'archive resolver consumed verified observations': 'NOT ENABLED',
      note: 'Counts may contain fixtures, rejected data or duplicate links. No counts prove genuine provider origin.'
    };
  }

  // -- hero: live equity -------------------------------------------------------------

  function setHero(state) {
    const accts = (state && state.paper_accounts) || [];
    const acct = accts[0] || null;
    const cash = acct && typeof acct.cash === 'number' ? acct.cash : null;
    const equity = acct && typeof acct.equity_marked === 'number' ? acct.equity_marked : null;
    const unrealised = acct && typeof acct.unrealised_pnl === 'number' ? acct.unrealised_pnl : null;
    const nPositions = acct && Array.isArray(acct.positions) ? acct.positions.length : null;

    const heroEquity = $('heroEquity');
    if (heroEquity) {
      heroEquity.textContent = equity === null ? '—' : (equity < 0 ? '–' : '') + '$' + Math.abs(equity).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      heroEquity.className = 'hero-equity';
    }
    const heroUnrealised = $('heroUnrealised');
    if (heroUnrealised) {
      heroUnrealised.textContent = unrealised === null ? '—' : fmtMoney(unrealised);
      heroUnrealised.style.color = unrealised === null ? '' : (unrealised >= 0 ? 'var(--up)' : 'var(--down-text)');
    }
    const heroCash = $('heroCash');
    if (heroCash) heroCash.textContent = cash === null ? '—' : fmtMoneyStatic(cash);
    const heroPositions = $('heroPositions');
    if (heroPositions) heroPositions.textContent = nPositions === null ? '—' : String(nPositions);
    const heroStamp = $('heroStamp');
    if (heroStamp) heroStamp.textContent = state && state.generated_at_utc ? 'Updated ' + state.generated_at_utc + ' UTC' : '—';
    const heroSub = $('heroSub');
    if (heroSub) {
      const feedLabel = state && state.feed_label ? state.feed_label : 'Feed unavailable';
      heroSub.textContent = 'Equity (marked) · ' + feedLabel;
    }
  }

  // -- win/loss tape ----------------------------------------------------------------

  function renderTape(payloads) {
    const el = $('tapeRow');
    if (!el) return;
    clearChildren(el);
    const items = Array.isArray(payloads) ? payloads.filter(p => p && typeof p === 'object') : [];
    if (items.length === 0) {
      const div = document.createElement('div');
      div.className = 'empty';
      appendText(div, 'No predictions yet.');
      el.appendChild(div);
      return;
    }
    items.slice(0, 14).forEach(p => {
      const res = p.resolution || null;
      const side = p.side || p.outcome_side || '—';
      const isResolved = res && typeof res.correct === 'boolean';
      const chip = document.createElement('div');
      chip.className = 'tape-chip ' + (isResolved ? (res.correct ? 'win' : 'loss') : 'pending');
      const t = document.createElement('span');
      t.className = 't';
      appendText(t, String(side) + (isResolved ? (res.correct ? ' ✓' : ' ✗') : ''));
      const s = document.createElement('span');
      s.className = 's';
      const age = ageLabel((p.prediction_ts_utc || (res && res.resolved_at_utc) || null));
      appendText(s, String(isResolved ? (res.correct ? 'WIN' : 'LOSS') : 'PENDING') + (age ? ' · ' + age : ''));
      chip.appendChild(t);
      chip.appendChild(s);
      el.appendChild(chip);
    });
  }

  // -- case files: gate lights ------------------------------------------------------

  const CASE_GATES = [
    ['statistical_sufficiency', 'n'],
    ['data_integrity', 'data'],
    ['testable_thesis', 'thesis'],
    ['independent_challenge', 'challenge'],
    ['net_economics', 'economics']
  ];

  function caseStateKind(state) {
    if (state === 'QUALIFIED_FOR_PAPER' || state === 'PAPER_VALIDATED' || state === 'LIVE_ELIGIBLE' || state === 'LIVE_ACTIVE') return 'pass';
    if (state === 'REJECTED' || state === 'SUSPENDED' || state === 'EXPIRED') return 'fail';
    return 'warn';
  }

  function renderCaseFiles(decisions) {
    const el = $('caseFiles');
    if (!el) return;
    clearChildren(el);
    const rows = Array.isArray(decisions) ? decisions.slice(0, 12) : [];
    if (!rows.length) {
      const div = document.createElement('div');
      div.className = 'empty';
      appendText(div, 'No decisions yet — no candidates have reached the gates.');
      el.appendChild(div);
      setDot('cases', 'gray');
      return;
    }
    let anyOk = false;
    let anyBad = false;
    rows.forEach(d => {
      let p = d && typeof d === 'object' ? d.payload : null;
      if (typeof p === 'string') { try { p = JSON.parse(p); } catch (_) { p = null; } }
      if (!p || typeof p !== 'object') { p = d && typeof d === 'object' ? d : {}; }
      const gates = (p && typeof p.gates === 'object' && p.gates) || {};
      const row = document.createElement('div');
      row.className = 'case-file';
      const idWrap = document.createElement('div');
      const idEl = document.createElement('div');
      idEl.className = 'case-id';
      appendText(idEl, typeof p.candidate_id === 'string' ? p.candidate_id : '—');
      const sideEl = document.createElement('div');
      sideEl.className = 'case-side';
      appendText(sideEl, p.instrument_id || p.state || '—');
      idWrap.appendChild(idEl);
      idWrap.appendChild(sideEl);
      const lights = document.createElement('div');
      lights.className = 'case-lights';
      CASE_GATES.forEach(([key, label]) => {
        const v = gates[key];
        const light = document.createElement('span');
        light.className = 'light ' + (v === true ? 'pass' : v === false ? 'fail' : 'unknown');
        light.setAttribute('title', label + (v === undefined ? ' (not reached)' : (v ? ' (pass)' : ' (fail)')));
        lights.appendChild(light);
        if (v === true) anyOk = true;
        if (v === false) anyBad = true;
      });
      const badge = document.createElement('span');
      badge.className = 'case-badge ' + caseStateKind(p.state);
      appendText(badge, p.state || '—');
      row.appendChild(idWrap);
      row.appendChild(lights);
      row.appendChild(badge);
      el.appendChild(row);
    });
    if (anyBad && !anyOk) setDot('cases', 'bad');
    else if (anyOk) setDot('cases', 'ok');
    else setDot('cases', 'gray');
  }

  // -- markets: state tags + freshness dots ----------------------------------------

  function stateTag(label) {
    if (label === 'REAL_SOURCE_AVAILABLE') return { kind: 'eligible', text: 'REAL' };
    if (label === 'SYNTHETIC_ONLY') return { kind: 'synthetic', text: 'SYNTHETIC' };
    return { kind: 'not-eligible', text: 'NOT ELIGIBLE' };
  }

  function freshnessDot(fresh) {
    const wrap = document.createElement('span');
    wrap.className = 'fresh';
    const dot = document.createElement('span');
    dot.className = 'dot none';
    if (fresh && fresh.ts && typeof fresh.ts === 'string') {
      const age = ageLabel(fresh.ts);
      if (age) {
        const sec = Math.max(0, Math.round((Date.now() - new Date(fresh.ts).getTime()) / 1000));
        dot.className = 'dot ' + (sec < 120 ? 'fresh' : 'stale');
        const txt = document.createElement('span');
        appendText(txt, sec < 120 ? 'fresh · ' + age : 'stale · ' + age);
        wrap.appendChild(dot);
        wrap.appendChild(txt);
        return wrap;
      }
    }
    const txt = document.createElement('span');
    appendText(txt, 'no observations');
    wrap.appendChild(dot);
    wrap.appendChild(txt);
    return wrap;
  }

  function renderMarketRows(eligibility, freshMap) {
    const el = $('markets');
    if (!el) return;
    clearChildren(el);
    const items = Array.isArray(eligibility) ? eligibility.filter(e => e && typeof e === 'object' && typeof e.instrument_id === 'string') : [];
    if (!items.length) {
      const div = document.createElement('div');
      div.className = 'empty';
      appendText(div, 'No markets — eligibility not loaded.');
      el.appendChild(div);
      setDot('me', 'gray');
      return;
    }
    items.forEach(e => {
      const row = document.createElement('div');
      row.className = 'market-row';
      const name = document.createElement('div');
      name.className = 'market-name';
      appendText(name, e.instrument_id);
      const meta = document.createElement('div');
      meta.className = 'market-class';
      appendText(meta, String(e.asset_class || '—'));
      const left = document.createElement('div');
      left.appendChild(name);
      left.appendChild(meta);
      const tag = stateTag(e.data_quality_label);
      const state = document.createElement('span');
      state.className = 'market-state ' + tag.kind;
      appendText(state, tag.text);
      const right = document.createElement('div');
      right.className = 'fresh';
      right.style.marginLeft = 'auto';
      right.appendChild(freshnessDot(freshMap && freshMap[e.instrument_id] ? freshMap[e.instrument_id] : null));
      row.appendChild(left);
      row.appendChild(state);
      row.appendChild(right);
      el.appendChild(row);
    });
    setDot('me', items.some(e => e.data_quality_label === 'REAL_SOURCE_AVAILABLE') ? 'ok' : 'warn');
  }

  // -- markets/select population ------------------------------------------------

  async function markets() {
    const data = await request('/api/markets');
    const select = $('v2Instrument');
    if (!select.options.length && Array.isArray(data.instruments)) {
      for (const item of data.instruments) {
        if (typeof item.instrument_id !== 'string' || item.instrument_id.includes(token) || !/^[A-Za-z0-9_.:-]{1,80}$/.test(item.instrument_id)) continue;
        const o = document.createElement('option');
        o.value = item.instrument_id;
        o.textContent = redact('', item.instrument_id + ' (' + String(item.asset_class) + ')');
        select.appendChild(o);
      }
    }
    const freshMap = (data && data.freshness && typeof data.freshness === 'object') ? data.freshness : {};
    renderMarketRows(data.eligibility, freshMap);
  }

  // -- state refresh (hero + KPI cards + sysline + accounts) ------------------------

  async function refresh() {
    if (!sessionToken && !token) {
      showLogin();
      return;
    }
    const refreshSession = session;
    try {
      const s = await request('/api/state');
      if (refreshSession !== session) return;
      $('sysStatus').textContent = redact('', s.system + ' · ' + s.version);
      $('sysSub').textContent = redact('', 'Feed: ' + s.feed_label + ' · Source: ' + s.feed_source);
      setDot('sys', 'ok');
      $('ksStatus').textContent = s.kill_switch_active ? 'ACTIVE — ORDERS BLOCKED' : 'INACTIVE';
      setDot('ks', s.kill_switch_active ? 'bad' : 'ok');
      syncStripKill();
      $('mdSource').textContent = redact('', s.feed_label || 'SYNTHETIC_REPLAY (not live)');
      $('mdLabel').textContent = redact('', s.feed_source || 'Deterministic test feed — prices are synthetic');
      setDot('md', 'gray');
      $('sysline').textContent = redact('', [s.system, s.version].join(' · '));

      setHero(s);
      renderCaseFiles(s.recent_decisions);

      const accts = s.paper_accounts || [];
      display('accounts', accts);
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
        let payload = o.payload;
        if (typeof payload === 'string') { try { payload = JSON.parse(payload); } catch (_) { payload = {}; } }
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
        let p = i.payload;
        if (typeof p === 'string') { try { p = JSON.parse(p); } catch (_) { p = null; } }
        return p && (p.state === 'REJECTED' || p.kind === 'incident');
      });
      renderList('errorsList', errorItems, 'No errors or incidents', (tr, i) => {
        let p = i.payload;
        if (typeof p === 'string') { try { p = JSON.parse(p); } catch (_) { p = null; } }
        tr.appendChild(td(i.ts));
        tr.appendChild(td(i.kind || ''));
        tr.appendChild(td(String(p && (p.reason || p.kind) || '')));
      });

      if (refreshSession === session) display('output', 'Refreshed at ' + new Date().toLocaleTimeString());
    } catch (e) {
      if (refreshSession === session) display('output', 'Refresh failed: ' + e.message);
    }
  }

  function showStaticState() {
    $('sysStatus').textContent = 'Backend offline';
    $('sysSub').textContent = 'Run locally: python3 -m nexus_ai.server';
    setDot('sys', 'bad');
    $('ksStatus').textContent = 'UNKNOWN';
    setDot('ks', 'gray');
    syncStripKill();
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
    display('output', 'Backend not available.');
  }

  // -- phone navigation (bottom bar + order ticket) ---------------------------------

  function syncStripKill() {
    const statusEl = $('ksStatus');
    const strip = $('stripKillStatus');
    if (!strip) return;
    const text = statusEl ? statusEl.textContent : '—';
    strip.textContent = text;
    strip.className = 'kill-status ' + (text.includes('ACTIVE') ? 'bad' : (text.includes('UNKNOWN') ? 'gray' : 'ok'));
  }

  function openTicket() {
    const ticket = $('orderTicket'), backdrop = $('sheetBackdrop');
    if (!ticket) return;
    ticket.hidden = false;
    backdrop.hidden = false;
    requestAnimationFrame(() => {
      ticket.classList.add('open');
      backdrop.classList.add('open');
    });
  }

  function closeTicket() {
    const ticket = $('orderTicket'), backdrop = $('sheetBackdrop');
    if (!ticket) return;
    ticket.classList.remove('open');
    backdrop.classList.remove('open');
    setTimeout(() => {
      ticket.hidden = true;
      backdrop.hidden = true;
    }, 200);
  }

  let navInitialized = false;

  function initNavigation() {
    if (navInitialized) return;
    navInitialized = true;
    const navItems = Array.from(document.querySelectorAll('.bottom-nav-item'));
    navItems.forEach(btn => {
      btn.addEventListener('click', () => {
        navItems.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (btn.id === 'navTrade') { openTicket(); return; }
        const target = document.querySelector(btn.dataset.target || '');
        if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });
    const ticket = $('orderTicket');
    const backdrop = $('sheetBackdrop');
    const close = $('orderTicketClose');
    if (close) close.addEventListener('click', closeTicket);
    if (backdrop) backdrop.addEventListener('click', closeTicket);
    window.addEventListener('keydown', ev => {
      if (ev.key === 'Escape' && ticket && !ticket.hidden) closeTicket();
    });
  }

  function navReset() {
    const navItems = Array.from(document.querySelectorAll('.bottom-nav-item'));
    if (navItems.length) {
      navItems.forEach(b => b.classList.remove('active'));
      navItems[0].classList.add('active');
    }
    closeTicket();
  }

  // -- logout --------------------------------------------------------------------------

  window.logout = () => {
    if (sessionToken) {
      fetch('/api/logout', { method: 'POST', cache: 'no-store', credentials: 'omit',
        headers: { 'X-Session-Token': sessionToken } }).catch(() => {});
    }
    sessionToken = '';
    token = '';
    legacyRole = '';
    uiRole = '';
    session++;
    showLogin();
    setAuthUI(false, false);
    controls();
  };

  // -- init ------------------------------------------------------------------------

  function initApp() {
    initNavigation();
    controls();
    probeBackend();
    refresh();
  }

  // Wire up every action button (POST routes also require the operator role).
  act('btnRefresh', () => refresh());
  act('btnMarkets', () => markets());
  act('btnPredictions', async () => {
    const handlerSession = session;
    display('predictions', 'Loading…');
    try {
      const data = await request('/api/predictions');
      display('predictions', data);
      const payloads = ((data && data.predictions) || []).map(row => {
        if (!row || typeof row !== 'object') return {};
        let p = row.payload;
        if (typeof p === 'string') { try { p = JSON.parse(p); } catch (_) { p = {}; } }
        return (p && typeof p === 'object') ? p : {};
      });
      renderTape(payloads);
    } catch (e) {
      // A stale/discarded response (session changed) must never populate the
      // section — only render the failure state while THIS request is still
      // the live session (genuine server error, not a stale/discarded response).
      if (handlerSession === session && (token || sessionToken)) display('predictions', 'Unable to load.');
      throw e;
    }
  });
  act('archiveReport', () => show('archivePredictionResult', '/api/predictions/archive/performance'));
  act('p4bArchive', async () => display('p4bArchiveResult', acquisitionStatus(await request('/api/data/archive-status'))));
  act('btnDataHealth', () => show('output', '/api/data/health'));
  act('btnObs', () => show('observations', '/api/data/observations?limit=15'));
  act('btnModelPerf', () => show('modelPerformance', '/api/models/performance'));
  act('btnResearch3', () => show('research3', '/api/research?instrument_id=' + encodeURIComponent(instrument())));
  act('btnLab', async () => display('lab', await request('/api/lab', 'POST', { instrument_id: instrument() })));
  act('btnKill', () => window.confirm('Emergency stop: block all new orders?') ? post('/api/kill-switch', { active: true }) : null);
  act('btnKillOff', () => window.prompt('Type CONFIRM to reset the emergency stop:') === 'CONFIRM' ? post('/api/kill-switch', { active: false, confirm: 'CONFIRM' }) : null);
  act('btnCycle', async () => display('cycleOutput', await request('/api/cycle', 'POST', {})));
  act('btnBacktest', async () => display('cycleOutput', await request('/api/backtest', 'POST', { instrument_id: 'EURUSD.SPOT' })));

  // Token-based legacy access (staging) — kept for backwards compat. Server re-checks role.
  $('unlock').onclick = async () => {
    const unlockSession = ++session;
    clearViews();
    hideLogin();
    initNavigation();
    const t = $('accessToken').value.trim();
    $('accessToken').value = '';
    legacyRole = $('accessRole').value === 'operator' ? 'operator' : 'reader';
    uiRole = legacyRole;
    token = t;
    controls();
    $('accessState').textContent = token ? 'Token in memory; server verifies role on every request.' : 'Locked. No protected requests are sent.';
    if (token) {
      try {
        // Feed probe after authentication — same contract as the production
        // owner-login init (initApp runs probeBackend); never before unlock.
        probeBackend();
        await markets();
        await refresh();
      } catch (_) {
        if (unlockSession === session && token) display('output', 'Access denied or service unavailable.');
      }
    }
  };

  $('lock').onclick = () => {
    ++session;
    token = '';
    legacyRole = '';
    uiRole = '';
    sessionToken = '';
    $('accessToken').value = '';
    $('accessRole').value = 'reader';
    clearViews();
    $('accessState').textContent = 'Locked. No protected requests are sent.';
    controls();
    navReset();
    setAuthUI(false, false);
  };

  // Local staging/dev path: reveal the app behind the overlay.
  const localTokenLink = $('localTokenLink');
  if (localTokenLink) {
    localTokenLink.addEventListener('click', () => {
      hideLogin();
      const target = $('moreSection');
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  }

  // Locked state before anything else runs. No requests are made before the
  // user unlocks — the server re-checks the role on every request.
  controls();
})();
