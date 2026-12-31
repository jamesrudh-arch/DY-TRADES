'use strict';
// Run with NODE_PATH pointing to jsdom: exercises actual dashboard DOM code.
const fs = require('fs');
const assert = require('assert');
const {JSDOM} = require('jsdom');
const html=fs.readFileSync('static/index.html','utf8');
const script=fs.readFileSync('static/dashboard.js','utf8');
const dom=new JSDOM(html,{url:'http://127.0.0.1:8000/',runScripts:'dangerously'});
const w=dom.window; const doc=w.document;
const payload='<img src=x onerror="window.pwned=1"><script>window.pwned=2</script><a href="javascript:window.pwned=3">x</a>';
const token='reader-token-value-which-is-long-enough-for-a-test-123';
const calls=[];
const state={system:payload,version:'v1',feed_label:'SYNTHETIC_REPLAY',feed_source:payload,
 risk_policy:{version:'legitimate',password:'supersecret'},paper_accounts:[{account_id:payload}],
 instruments:[{instrument_id:'BTCUSDT.SPOT',asset_class:payload}],marks_synthetic_replay:{},
 recent_decisions:[{payload:{state:payload,reasons:[payload]}}],kill_switch_active:false};
w.fetch=async (url, options) => {
  calls.push({url,options});
  assert.ok(url.startsWith('/api/')); assert.strictEqual(options.headers['X-Api-Token'],token);
  if (options.method==='POST') return {ok:false,status:403,json:async()=>({error:'secret error'})};
  let value;
  if (url==='/api/markets') value={instruments:[{instrument_id:'BTCUSDT.SPOT',asset_class:payload},
      {instrument_id:'javascript:alert(1)<img>',asset_class:payload}],eligibility:[{instrument_id:payload}]};
  else if(url==='/api/state') value=state;
  else if(url==='/api/data/archive-status') value={status:payload,acceptance_stages:{recorded_attempts:3,raw_responses_archived:1,accepted_receipts_unverified:1,observation_links_unverified:1,connection:'VERIFIED',genuine_response:'VERIFIED',verified_coverage:'VERIFIED'}};
  else value={items:[payload],note:'token='+token,password:'supersecret',message:payload,[token]:'should not expose key',last_error:'hidden-sensitive-detail'};
  return {ok:true,status:200,json:async()=>value};
};
w.eval(script);
const tick=()=>new Promise(resolve=>setTimeout(resolve,20));
async function click(id){ doc.getElementById(id).click(); await tick(); }
(async()=>{
  assert(doc.getElementById('btnCycle').disabled);
  assert(doc.getElementById('btnMarkets').disabled);
  await click('btnCycle'); assert.strictEqual(calls.length,0);
  doc.getElementById('accessToken').value=token;
  await click('unlock');
  assert.strictEqual(doc.getElementById('accessToken').value,'');
  assert(doc.getElementById('btnCycle').disabled);
  assert(doc.getElementById('btnLab').disabled);
  assert(!doc.getElementById('btnMarkets').disabled);
  assert(doc.getElementById('sysline').textContent.includes(payload));
  assert(doc.getElementById('accounts').textContent.includes('<img src=x'));
  assert.strictEqual(doc.querySelectorAll('img,script:not([src]),a[href^="javascript:"]').length,0);
  assert.strictEqual(w.pwned,undefined);
  assert(!doc.body.textContent.includes('supersecret'));
  assert.strictEqual(doc.getElementById('v2Instrument').options.length,1);
  await click('btnPredictions');
  assert(doc.getElementById('predictions').textContent.includes('<img src=x'));
  assert(!doc.getElementById('predictions').textContent.includes(token));
  assert(!doc.getElementById('predictions').textContent.includes('supersecret'));
  assert(!doc.getElementById('predictions').textContent.includes('hidden-sensitive-detail'));
  for (const id of ['btnDataHealth','btnObs','archiveReport']) {
    await click(id);
    assert.strictEqual(doc.querySelectorAll('img, a[href^="javascript:"]').length,0);
    assert.strictEqual(w.pwned,undefined);
  }
  await click('p4bArchive');
  const status=doc.getElementById('p4bArchiveResult').textContent;
  assert(status.includes('UNVERIFIED')); assert(!status.includes('"provider connectivity verified": "VERIFIED"'));
  // A manipulated select value cannot become a URL, query, or HTML attribute.
  const bad=doc.createElement('option'); bad.value='javascript:alert(1)<img>'; bad.textContent='evil';
  doc.getElementById('v2Instrument').appendChild(bad); doc.getElementById('v2Instrument').value=bad.value;
  const before=calls.length; await click('btnResearch3'); assert.strictEqual(calls.length,before);
  assert.strictEqual(doc.querySelectorAll('img').length,0); assert.strictEqual(w.pwned,undefined);
  assert.strictEqual(w.localStorage.length,0); assert.strictEqual(w.sessionStorage.length,0);
  await click('lock'); assert(doc.getElementById('btnMarkets').disabled);
  assert.strictEqual(doc.getElementById('predictions').textContent,'');
  // UI role selector cannot confer server role; simulate server's 403 for a reader token.
  doc.getElementById('accessRole').value='operator'; doc.getElementById('accessToken').value=token;
  await click('unlock'); await click('btnCycle');
  assert(calls.some(c=>c.options.method==='POST'));
  assert(!doc.getElementById('output').textContent.includes('secret error'));
  assert.strictEqual(w.pwned,undefined);
  // A response whose JSON finishes after lock must not redisplay data or tokens.
  let release;
  w.fetch=async () => ({ok:true,status:200,json:()=>new Promise(resolve=>{release=resolve;})});
  doc.getElementById('btnPredictions').click(); await tick();
  assert(release); await click('lock');
  release({items:['late '+token]}); await tick();
  assert.strictEqual(doc.getElementById('predictions').textContent,'');
  assert.strictEqual(doc.getElementById('output').textContent,'');
  assert(!doc.body.textContent.includes(token));
  // An unlock interrupted while markets is pending must not request state or repopulate controls.
  let releaseMarket; let lateCalls=0; let seenUrls=[];
  w.fetch=async (url) => { lateCalls++; seenUrls.push(url); return {ok:true,json:()=>new Promise(resolve=>{releaseMarket=resolve;})}; };
  doc.getElementById('accessToken').value=token;
  doc.getElementById('unlock').click(); await tick(); await click('lock');
  releaseMarket({instruments:[{instrument_id:'BTCUSDT.SPOT',asset_class:'SPOT'}],eligibility:[]}); await tick();
  // The unlock path opens the feed probe (/api/health) plus markets; an
  // interrupted unlock must never request /api/state.
  assert.strictEqual(lateCalls,2);
  assert(!seenUrls.includes('/api/state'));
  assert.strictEqual(doc.getElementById('v2Instrument').options.length,0);
  assert.strictEqual(doc.getElementById('markets').textContent,'');
  assert.strictEqual(doc.getElementById('output').textContent,'');
  console.log('dashboard DOM security checks passed'); dom.window.close();
})().catch(e=>{console.error(e); dom.window.close(); process.exitCode=1;});
