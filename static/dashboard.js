/* Local-only dashboard. All API/imported/provider content is untrusted text. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  let token = '';
  let uiRole = '';
  let session = 0; // invalidate in-flight responses when locking or changing token
  const operatorButtons = ['btnCycle','btnBacktest','btnKill','btnKillOff','btnCycleV2',
    'btnResolve','btnDataReset','btnDiscovery','btnLab','archiveCycle','archiveResolve'];
  const readerButtons = ['btnRefresh','btnMarkets','btnPredictions','btnPortfolio','btnDataHealth',
    'btnObs','btnResearch3','btnModelPerf','btnAdvPort','p4Inventory','p4Reliability',
    'p4Research','p4Stress','archiveReport','p4bArchive'];
  const protectedOutputs = ['badges','feednote','riskBadges','accounts','instruments','decisions',
    'markets','portfolio','predictions','datahealth','lab','observations','research3','modelperf',
    'advport','discovery','archivePredictionResult','p4bArchiveResult','output'];
  const allowedPaths = new Set(['/api/state','/api/markets','/api/predictions','/api/portfolio',
    '/api/data/health','/api/lab','/api/data/observations','/api/research',
    '/api/models/performance','/api/portfolio/advanced','/api/discovery','/api/data/inventory',
    '/api/data/reliability','/api/phase4/research','/api/phase4/portfolio-stress',
    '/api/predictions/archive/performance','/api/data/archive-status','/api/cycle','/api/backtest',
    '/api/kill-switch','/api/cycle-v2','/api/predictions/resolve','/api/data/reset-health',
    '/api/discovery/run','/api/predictions/archive/cycle','/api/predictions/archive/resolve']);

  function controls() {
    for (const id of readerButtons) $(id).disabled = !token;
    for (const id of operatorButtons) $(id).disabled = !token || uiRole !== 'operator';
  }
  function redact(key, value) {
    if (/password|secret|token|api.?key|authorization|credential|private.?key|raw.?body|request_description|error|exception|traceback/i.test(key)) return '[redacted]';
    if (typeof value !== 'string') return value;
    let text = token ? value.split(token).join('[redacted]') : value;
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
    // Never parse HTML, set attributes from data, or navigate to data-provided URLs.
    $(id).textContent = typeof value === 'string' ? redact('', value) : JSON.stringify(clean(value), null, 2);
  }
  function instrument() {
    const value = $('v2Instrument').value;
    if (!/^[A-Za-z0-9_.:-]{1,80}$/.test(value)) throw new Error('Invalid instrument.');
    return value;
  }
  async function request(path, method = 'GET', body) {
    if (!token) throw new Error('Dashboard locked.');
    const requestSession = session;
    const requestToken = token;
    const url = new URL(path, window.location.origin);
    if (url.origin !== window.location.origin || !allowedPaths.has(url.pathname) || url.hash || url.username || url.password)
      throw new Error('Unsupported endpoint.');
    if (method !== 'GET' && uiRole !== 'operator') throw new Error('Operator interface required.');
    const headers = {'X-Api-Token': requestToken};
    if (method !== 'GET') headers['Content-Type'] = 'application/json';
    const r = await fetch(url.pathname + url.search, {method, headers, cache:'no-store',
      credentials:'omit', redirect:'error', ...(method === 'GET' ? {} : {body: JSON.stringify(body || {})})});
    if (requestSession !== session) throw new Error('Session changed.');
    if (!r.ok) throw new Error('Request rejected (HTTP ' + r.status + ').');
    const data = await r.json();
    if (requestSession !== session) throw new Error('Session changed.');
    return data;
  }
  function act(id, fn) {
    $(id).onclick = async () => {
      const actionSession = session;
      try { await fn(); }
      catch (_) {
        if (actionSession === session && token) display('output', 'Request failed or was rejected. Check your role and local configuration.');
      }
    };
  }
  async function show(id, path) {
    const actionSession = session;
    display(id, 'Loading…');
    try {
      display(id, await request(path));
    } catch (error) {
      if (actionSession === session && token) display(id, 'Unable to load.');
      throw error;
    }
  }
  async function post(path, body) { display('output', await request(path, 'POST', body)); }
  async function refresh() {
    const s = await request('/api/state');
    display('sysline', [s.system, s.version].join(' · '));
    display('feednote', [s.feed_label, s.feed_source].join(' · '));
    display('badges', {paper:'INTERNAL ENGINE', live:'DISABLED — PAPER ONLY', kill_switch_active:s.kill_switch_active});
    display('riskBadges', s.risk_policy);
    display('accounts', s.paper_accounts);
    display('instruments', {instruments:s.instruments, marks_synthetic_replay:s.marks_synthetic_replay});
    display('decisions', s.recent_decisions);
  }
  async function markets() {
    const data = await request('/api/markets');
    const select = $('v2Instrument');
    if (!select.options.length && Array.isArray(data.instruments)) {
      for (const item of data.instruments) {
        if (typeof item.instrument_id !== 'string' || item.instrument_id.includes(token) || !/^[A-Za-z0-9_.:-]{1,80}$/.test(item.instrument_id)) continue;
        const option = document.createElement('option');
        option.value = item.instrument_id;
        option.textContent = redact('', item.instrument_id + ' (' + String(item.asset_class) + ')');
        select.appendChild(option);
      }
    }
    display('markets', data.eligibility);
  }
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
  function clearViews() {
    $('v2Instrument').replaceChildren();
    for (const id of protectedOutputs) $(id).textContent = '';
    $('sysline').textContent = 'Locked';
  }
  $('unlock').onclick = async () => {
    const unlockSession = ++session;
    clearViews();
    token = $('accessToken').value.trim();
    $('accessToken').value = '';
    uiRole = $('accessRole').value === 'operator' ? 'operator' : 'reader';
    controls();
    $('accessState').textContent = token ? 'Token in memory; server verifies role on every request.' : 'Locked. No protected requests are sent.';
    if (token) { try { await markets(); await refresh(); } catch (_) {
      if (unlockSession === session && token) display('output','Access denied or service unavailable.');
    } }
  };
  $('lock').onclick = () => {
    ++session; token = ''; uiRole = ''; $('accessToken').value = '';
    clearViews();
    $('accessState').textContent = 'Locked. No protected requests are sent.';
    controls();
  };
  act('btnRefresh', refresh); act('btnMarkets', markets);
  act('btnCycle', () => post('/api/cycle', {}));
  act('btnBacktest', () => post('/api/backtest', {instrument_id:'EURUSD.SPOT'}));
  act('btnKill', () => window.confirm('Emergency stop: block all new orders?') ? post('/api/kill-switch',{active:true}) : null);
  act('btnKillOff', () => window.prompt('Type CONFIRM to reset the emergency stop:') === 'CONFIRM' ? post('/api/kill-switch',{active:false,confirm:'CONFIRM'}) : null);
  act('btnCycleV2', () => post('/api/cycle-v2',{instrument_id:instrument()}));
  act('btnResolve', () => post('/api/predictions/resolve',{}));
  act('btnDataReset', () => post('/api/data/reset-health',{}));
  act('btnDiscovery', async () => display('discovery',await request('/api/discovery/run','POST',{})));
  for (const [id,target,path] of [
    ['btnPredictions','predictions','/api/predictions'],['btnPortfolio','portfolio','/api/portfolio'],
    ['btnDataHealth','datahealth','/api/data/health'],['btnObs','observations','/api/data/observations?limit=15'],
    ['btnModelPerf','modelperf','/api/models/performance'],['btnAdvPort','advport','/api/portfolio/advanced'],
    ['p4Inventory','output','/api/data/inventory'],['p4Reliability','output','/api/data/reliability'],
    ['p4Research','output','/api/phase4/research'],['p4Stress','output','/api/phase4/portfolio-stress'],
    ['archiveReport','archivePredictionResult','/api/predictions/archive/performance']]) {
    act(id, () => show(target,path));
  }
  act('btnLab', async () => display('lab',await request('/api/lab','POST',{instrument_id:instrument()})));
  act('btnResearch3', () => show('research3','/api/research?instrument_id='+encodeURIComponent(instrument())));
  act('archiveCycle', async () => {
    const source = $('archiveSource').value.trim();
    if (!/^[A-Za-z0-9_.:-]{1,80}$/.test(source)) throw new Error('Invalid source.');
    display('archivePredictionResult', await request('/api/predictions/archive/cycle','POST',{instrument_id:instrument(),source}));
  });
  act('archiveResolve', async () => display('archivePredictionResult',await request('/api/predictions/archive/resolve','POST',{})));
  act('p4bArchive', async () => display('p4bArchiveResult',acquisitionStatus(await request('/api/data/archive-status'))));
  controls();
})();
