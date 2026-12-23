/* DY-TRADES one-time owner setup page.
 *
 * CSP-safe (script-src 'self'): no inline scripts, textContent only,
 * no innerHTML, no localStorage/sessionStorage. The password is never
 * written to the DOM, logged, or stored by this page — it is sent once
 * in the POST body and never echoed back.
 */
(function () {
  'use strict';

  const $ = id => document.getElementById(id);

  function showError(msg) {
    const el = $('error');
    el.textContent = msg;
    el.style.display = 'block';
  }

  function setComplete(state) {
    // state: 'complete' | 'setup'
    const complete = $('completeCard');
    const form = $('setupForm');
    const result = $('resultCard');
    if (state === 'complete') {
      complete.style.display = 'block';
      form.classList.add('hidden');
      result.classList.add('hidden');
    } else {
      complete.style.display = 'none';
      form.classList.remove('hidden');
    }
  }

  function isOwnerConfigured() {
    return fetch('/api/health', { cache: 'no-store' })
      .then(r => r.json())
      .then(d => d && d.owner_configured === true)
      .catch(() => false);
  }

  function copyText(text) {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      return navigator.clipboard.writeText(text);
    }
    // Fallback for non-secure contexts: select + copy via execCommand is
    // not used; instead show the values (the owner can copy manually).
    return Promise.reject(new Error('clipboard unavailable — copy from the box'));
  }

  function init() {
    isOwnerConfigured().then(configured => setComplete(configured ? 'complete' : 'setup'));

    $('setupForm').addEventListener('submit', event => {
      event.preventDefault();
      const token = $('token').value;
      const email = $('email').value.trim();
      const password = $('password').value;
      const totp = $('totp').checked;
      const btn = $('submitBtn');
      const err = $('error');
      err.style.display = 'none';

      if (!token || !email || password.length < 12) {
        showError('Token, email and a password of at least 12 characters are required.');
        return;
      }

      btn.disabled = true;
      btn.textContent = 'Creating…';
      fetch('/api/setup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, email, password, totp }),
      })
        .then(r => r.json().then(d => ({ status: r.status, data: d })))
        .then(({ status, data }) => {
          if (status === 410) {
            setComplete('complete');
            return;
          }
          if (status === 403) {
            showError('Token rejected. Check DY_SETUP_TOKEN in Railway variables.');
            return;
          }
          if (status === 400) {
            showError(data && data.error ? String(data.error) : 'Invalid request.');
            return;
          }
          if (status === 201 || status === 200) {
            $('outEmail').textContent = data.email;
            $('outHash').textContent = data.password_hash;
            if (data.totp_secret) {
              $('outTotp').textContent = data.totp_secret;
              $('totpSection').classList.remove('hidden');
            }
            $('setupForm').classList.add('hidden');
            $('resultCard').classList.remove('hidden');
            $('password').value = '';
            $('token').value = '';
            return;
          }
          showError('Setup failed (HTTP ' + status + ').');
        })
        .catch(() => showError('Network error. No data was changed.'))
        .finally(() => {
          btn.disabled = false;
          btn.textContent = 'Create owner credentials';
        });
    });

    $('copyBtn').addEventListener('click', () => {
      const text = [
        'DY_OWNER_EMAIL=' + $('outEmail').textContent,
        'DY_OWNER_PASSWORD_HASH=' + $('outHash').textContent,
      ].join('\n')
        + ($('totpSection').classList.contains('hidden') ? '' : '\nDY_OWNER_TOTP_SECRET=' + $('outTotp').textContent);
      copyText(text).then(
        () => { $('copiedMsg').textContent = 'Copied — paste into Railway variables.'; },
        () => { $('copiedMsg').textContent = 'Clipboard blocked — copy manually from the boxes above.'; }
      );
      setTimeout(() => { $('copiedMsg').textContent = ''; }, 8000);
    });
  }

  init();
})();
