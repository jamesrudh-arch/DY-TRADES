'use strict';
// Genuine Chromium against an isolated local server. Test-only credentials are
// passed by the parent process; never emit them to console or files.
const assert = require('assert');
const {chromium} = require('playwright-core');
const origin = process.env.DY_TEST_ORIGIN;
const reader = process.env.DY_TEST_READER;
const operator = process.env.DY_TEST_OPERATOR;
const browserPath = process.env.DY_TEST_CHROMIUM;
const payload = '<img src=x onerror="window.__attack=1"><svg onload="window.__attack=2"></svg><script>window.__attack=3</script><a href="javascript:window.__attack=4">click</a>';
(async () => {
  const browser = await chromium.launch({executablePath:browserPath, headless:true, chromiumSandbox:true});
  try {
    const context = await browser.newContext();
    const page = await context.newPage();
    const pageErrors = []; const consoleErrors = []; const requestUrls = [];
    page.on('pageerror', e => pageErrors.push(e.message));
    page.on('console', msg => { if (msg.type()==='error') consoleErrors.push(msg.text()); });
    page.on('request', req => requestUrls.push(req.url()));
    const cdp=await context.newCDPSession(page);
    const command=await cdp.send('Browser.getBrowserCommandLine');
    for (const flag of ['--no-sandbox','--disable-web-security','--ignore-certificate-errors'])
      assert(!command.arguments.some(v => v===flag || v.startsWith(flag+'=')), 'unsafe browser flag '+flag);
    await page.setViewportSize({width:390,height:844});
    await page.goto(origin+'/',{waitUntil:'load'});
    assert(await page.locator('h1').isVisible());
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    assert(await page.locator('#btnCycle').isDisabled());
    assert(await page.locator('#btnPredictions').isDisabled());
    const unauth = await page.evaluate(async () => (await fetch('/api/state')).status);
    assert.strictEqual(unauth,401);
    // Production login overlay fails closed by default; reveal the legacy
    // staging/dev local-token flow (as designed in the dashboard), then unlock.
    await page.locator('#localTokenLink').click();
    await page.locator('#accessToken').fill(reader);
    await page.locator('#unlock').click();
    await page.waitForFunction(() => { const t = document.getElementById('heroFeed'); return t && t.textContent.trim() !== '' && t.textContent.trim() !== 'Feed: —'; });
    assert.strictEqual(await page.locator('#accessToken').inputValue(),'');
    assert(await page.locator('#btnCycle').isDisabled());
    await page.locator('#btnPredictions').click();
    await page.waitForFunction(() => document.getElementById('predictions').textContent.includes('<img src=x'));
    const rendered=await page.locator('#predictions').textContent();
    assert(rendered.includes('<svg onload')); assert(rendered.includes('javascript:'));
    assert.strictEqual(await page.locator('#predictions img,#predictions svg,#predictions a,#predictions script').count(),0);
    assert.strictEqual(await page.evaluate(() => window.__attack),undefined);
    assert(!rendered.includes(reader));
    assert.deepStrictEqual(await page.evaluate(() => [localStorage.length,sessionStorage.length]),[0,0]);
    assert.deepStrictEqual(await context.cookies(),[]);
    assert(requestUrls.every(url=>!url.includes(reader) && !url.includes(operator)));

    // Exercise empty and server-error UI states using explicitly mocked responses.
    await page.route('**/api/predictions',route=>route.fulfill({status:200,contentType:'application/json',body:'{"predictions":[]}'}));
    await page.locator('#btnPredictions').click();
    await page.waitForFunction(() => document.getElementById('predictions').textContent.includes('"predictions": []'));
    await page.unroute('**/api/predictions');
    await page.route('**/api/predictions',route=>route.fulfill({status:503,contentType:'application/json',body:'{}'}));
    await page.locator('#btnPredictions').click();
    await page.waitForFunction(() => document.getElementById('predictions').textContent==='Unable to load.');
    assert((await page.locator('#output').textContent()).includes('Request failed'));
    await page.unroute('**/api/predictions');

    // The selector is client-side only. A reader token remains unable to POST.
    await page.locator('#accessRole').selectOption('operator');
    await page.locator('#accessToken').fill(reader);
    await page.locator('#unlock').click();
    await page.waitForFunction(() => { const t = document.getElementById('heroFeed'); return t && t.textContent.trim() !== '' && t.textContent.trim() !== 'Feed: —'; });
    assert(!(await page.locator('#btnCycle').isDisabled()));
    // The cycle button lives in the hidden order-ticket sheet; open it first.
    await page.locator('#navTrade').click();
    const denied=page.waitForResponse(r => r.url().endsWith('/api/cycle') && r.request().method()==='POST');
    await page.locator('#btnCycle').click();
    assert.strictEqual((await denied).status(),403);
    await page.waitForFunction(() => document.getElementById('output').textContent.includes('Request failed'));
    assert(!(await page.locator('#output').textContent()).includes(reader));
    await page.keyboard.press('Escape');

    // The independently configured operator can perform a paper safety action.
    await page.locator('#accessToken').fill(operator);
    await page.locator('#unlock').click();
    await page.waitForFunction(() => { const t = document.getElementById('heroFeed'); return t && t.textContent.trim() !== '' && t.textContent.trim() !== 'Feed: —'; });
    page.once('dialog', dialog => dialog.accept());
    const allowed=page.waitForResponse(r => r.url().endsWith('/api/kill-switch') && r.request().method()==='POST');
    await page.locator('#btnKill').click();
    assert.strictEqual((await allowed).status(),200);
    await page.waitForFunction(() => document.getElementById('output').textContent.includes('kill_switch_active'));
    assert(!(await page.locator('#output').textContent()).includes(operator));

    // Delay a real server request, lock first, then allow it to complete.
    let release; let arrived;
    const seen = new Promise(resolve=>{arrived=resolve;});
    const gate = new Promise(resolve=>{release=resolve;});
    await page.route('**/api/predictions',async route=>{arrived(); await gate; await route.continue();});
    await page.locator('#btnPredictions').click();
    await seen;
    assert.strictEqual(await page.locator('#predictions').textContent(),'Loading…');
    await page.locator('#lock').click();
    assert(await page.locator('#btnPredictions').isDisabled());
    const complete=page.waitForResponse(r => r.url().endsWith('/api/predictions'));
    release(); await complete;
    // A browser task and a short bounded delay let the async handler settle.
    await page.waitForTimeout(250);
    assert.strictEqual(await page.locator('#predictions').textContent(),'');
    assert.strictEqual(await page.locator('#sysline').textContent(),'Locked');
    assert(!(await page.locator('body').textContent()).includes(reader));
    assert(!(await page.locator('body').textContent()).includes(operator));
    await page.unroute('**/api/predictions');

    // A delayed reader response is also discarded when credentials change.
    await page.locator('#accessRole').selectOption('reader');
    await page.locator('#accessToken').fill(reader);
    await page.locator('#unlock').click();
    await page.waitForFunction(() => { const t = document.getElementById('heroFeed'); return t && t.textContent.trim() !== '' && t.textContent.trim() !== 'Feed: —'; });
    let releaseChange, arrivedChange;
    const seenChange = new Promise(resolve=>{arrivedChange=resolve;});
    const gateChange = new Promise(resolve=>{releaseChange=resolve;});
    await page.route('**/api/predictions',async route=>{arrivedChange(); await gateChange; await route.continue();});
    await page.locator('#btnPredictions').click();
    await seenChange;
    await page.locator('#accessRole').selectOption('operator');
    await page.locator('#accessToken').fill(operator);
    await page.locator('#unlock').click();
    const changeComplete=page.waitForResponse(r => r.url().endsWith('/api/predictions'));
    releaseChange(); await changeComplete;
    await page.waitForTimeout(250);
    assert.strictEqual(await page.locator('#predictions').textContent(),'');
    await page.unroute('**/api/predictions');
    await page.reload({waitUntil:'load'});
    assert(await page.locator('#btnPredictions').isDisabled());
    assert.strictEqual(await page.locator('#accessToken').inputValue(),'');
    assert.deepStrictEqual(await page.evaluate(() => [localStorage.length,sessionStorage.length]),[0,0]);
    assert.deepStrictEqual(pageErrors,[]);
    const unexpected=consoleErrors.filter(text=>!(/Failed to load resource:.*(401|403|503)/.test(text)));
    assert.deepStrictEqual(unexpected,[]);
    console.log(JSON.stringify({browser:browser.version(),sandbox_enabled:true,web_security_disabled:false,
      tests:'PASS',expected_console_denials:consoleErrors.length,unexpected_console_errors:unexpected.length,
      page_errors:pageErrors.length,scope:'local runtime; not penetration testing'}));
    await context.close();
  } finally { await browser.close(); }
})().catch(e=>{console.error(e.stack);process.exitCode=1;});
