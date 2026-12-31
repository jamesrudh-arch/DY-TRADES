'use strict';
// Render a non-sensitive dashboard screenshot in the pinned real Chromium.
//
// Used by the GitHub-hosted acceptance workflow to attach a rendered dashboard
// screenshot to the evidence artifact. The real application is launched on a
// loopback port with a temporary SQLite ledger and temporary development-mode
// staging token files (identical shape to tests/dashboard_browser.js — no
// production credentials, no tokens written to stdout or to the repository).
//
// Exits non-zero on any failure: missing Chromium, failed server start, page
// load failure, CSP violation, an external font request, or unsafe Chromium
// flags. Prints a compact JSON record to stdout — never any credential.
//
// Env:
//   DY_TEST_CHROMIUM  — path to the pinned Chromium executable (required)
//   DY_SCREENSHOT     — output path for the PNG (default: verification-runs/ci/dashboard.png)
//   DY_SERVER_PYTHON  — python interpreter for the app (default: python3)
const fs = require('fs');
const net = require('net');
const os = require('os');
const path = require('path');
const crypto = require('crypto');
const { spawn } = require('child_process');
const assert = require('assert');

const ROOT = path.resolve(__dirname, '..');
const CHROMIUM = process.env.DY_TEST_CHROMIUM;
const OUT = path.resolve(process.env.DY_SCREENSHOT || path.join(ROOT, 'verification-runs', 'ci', 'dashboard.png'));
const SERVER_PYTHON = process.env.DY_SERVER_PYTHON || 'python3';

function fail(message) {
  console.error('[dashboard_screenshot] FATAL: ' + message);
  process.exit(1);
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

function waitForBind(port, child, timeoutMs) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const attempt = () => {
      if (child.exitCode !== null) return reject(new Error('server exited before binding (code ' + child.exitCode + ')'));
      const sock = net.connect(port, '127.0.0.1');
      sock.once('connect', () => { sock.destroy(); resolve(); });
      sock.once('error', () => {
        if (Date.now() - start > timeoutMs) return reject(new Error('server did not bind within ' + timeoutMs + 'ms'));
        setTimeout(attempt, 150);
      });
    };
    attempt();
  });
}

async function main() {
  if (!CHROMIUM || !fs.existsSync(CHROMIUM)) fail('DY_TEST_CHROMIUM missing or not a file');
  if (!fs.existsSync(path.join(ROOT, 'static', 'index.html'))) fail('static/index.html missing');
  fs.mkdirSync(path.dirname(OUT), { recursive: true });

  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'dy-dashboard-shot-'));
  const reader = crypto.randomBytes(32).toString('hex');
  const operator = crypto.randomBytes(32).toString('hex');
  const readerFile = path.join(tmp, 'reader');
  const operatorFile = path.join(tmp, 'operator');
  fs.writeFileSync(readerFile, reader, { mode: 0o600 });
  fs.writeFileSync(operatorFile, operator, { mode: 0o600 });
  const ledger = path.join(tmp, 'ledger.db');
  const port = await getFreePort();

  const server = spawn(SERVER_PYTHON, ['-u', '-m', 'nexus_ai.server'], {
    cwd: ROOT,
    env: {
      ...process.env,
      NEXUS_ENV: 'development',
      PORT: String(port),
      NEXUS_DB: ledger,
      NEXUS_STAGING_READER_TOKEN_FILE: readerFile,
      NEXUS_STAGING_OPERATOR_TOKEN_FILE: operatorFile,
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  // server output is deliberately not surfaced: it must never carry tokens.
  server.stdout.resume();
  server.stderr.resume();
  const origin = 'http://127.0.0.1:' + port;

  try {
    await waitForBind(port, server, 30000);

    const { chromium } = require('playwright-core');
    const browser = await chromium.launch({ executablePath: CHROMIUM, headless: true, chromiumSandbox: true });
    try {
      const context = await browser.newContext();
      const page = await context.newPage();
      const pageErrors = [];
      const consoleErrors = [];
      const externalFontRequests = [];
      const requestUrls = [];
      page.on('pageerror', e => pageErrors.push(String(e)));
      page.on('console', msg => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
      page.on('request', req => {
        requestUrls.push(req.url());
        const url = req.url();
        if (/\.(woff2|woff|ttf|otf)(\?|$)/i.test(url) && !url.startsWith(origin)) externalFontRequests.push(url);
      });
      const cdp = await context.newCDPSession(page);
      const command = await cdp.send('Browser.getBrowserCommandLine');
      for (const flag of ['--no-sandbox', '--disable-web-security', '--ignore-certificate-errors']) {
        assert(
          !command.arguments.some(v => v === flag || v.startsWith(flag + '=')),
          'unsafe browser flag ' + flag
        );
      }

      await page.setViewportSize({ width: 390, height: 844 });
      const response = await page.goto(origin + '/', { waitUntil: 'load', timeout: 30000 });
      assert(response, 'no response for dashboard page');
      const csp = response.headers()['content-security-policy'] || '';
      assert(/font-src\s+'self'/.test(csp), 'CSP does not restrict font-src to self');

      await page.waitForFunction(
        () => document.fonts.ready.then(() => document.fonts.check('16px Geist') && document.fonts.check('16px "Geist Mono"')),
        { timeout: 15000 }
      );
      assert(!externalFontRequests.length, 'external font request: ' + externalFontRequests.join(','));

      const bodyFontFamily = await page.evaluate(() => getComputedStyle(document.body).fontFamily);
      const monoFontFamily = await page.evaluate(() => {
        const el = document.querySelector('code, pre, [class*="mono"]');
        return el ? getComputedStyle(el).fontFamily : '';
      });
      const localRequestCount = requestUrls.filter(u => u.startsWith(origin)).length;
      const forbiddenRequestCount = requestUrls.filter(u => u.includes(reader) || u.includes(operator)).length;
      assert.strictEqual(forbiddenRequestCount, 0, 'request URL exposed a test credential');

      await page.screenshot({ path: OUT, fullPage: false });

      if (pageErrors.length) throw new Error('page errors: ' + pageErrors.join('; '));
      if (consoleErrors.length) throw new Error('unexpected console errors: ' + consoleErrors.join('; '));

      console.log(JSON.stringify({
        screenshot: OUT,
        origin,
        csp,
        external_font_requests: externalFontRequests.length,
        local_request_count: localRequestCount,
        geist_faces_loaded: await page.evaluate(() => Array.from(document.fonts).filter(f => f.family === 'Geist' && f.status === 'loaded').length),
        geist_mono_faces_loaded: await page.evaluate(() => Array.from(document.fonts).filter(f => f.family === 'Geist Mono' && f.status === 'loaded').length),
        body_font_family: bodyFontFamily,
        mono_font_family: monoFontFamily,
        sandbox_enabled: true,
        web_security_disabled: false,
        console_errors: 0,
        page_errors: 0,
        browser: 'chromium-pinned',
      }, null, 2));
    } finally {
      await browser.close();
    }
  } finally {
    server.kill('SIGTERM');
    await new Promise(r => setTimeout(r, 750));
    try { fs.rmSync(tmp, { recursive: true, force: true }); } catch (_) {}
  }
}

main().catch(err => fail(err.message || String(err)));
