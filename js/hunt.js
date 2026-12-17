(function () {
  var root = document.querySelector('.hunt');
  if (!root || !window.crypto || !crypto.subtle) return;
  var STOP = { a: 1, an: 1, the: 1, and: 1, of: 1, 'in': 1, at: 1, from: 1, to: 1 };
  var norm = function (s, ordered) {
    var w = String(s || '').toLowerCase().replace(/[^a-z]+/g, ' ').trim().split(' ').filter(Boolean);
    return ordered ? w.join(' ') : w.filter(function (x) { return !STOP[x]; }).sort().join(' ');
  };
  var ordered = function (n) { var f = root.querySelector('[data-seal="' + n + '"]'); return !!(f && f.hasAttribute('data-order')); };
  var bytes = function (b64) { var s = atob(b64), a = new Uint8Array(s.length); for (var i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); return a; };
  var open = function (blob, key) {
    var b = JSON.parse(blob);
    return crypto.subtle.importKey('raw', new TextEncoder().encode(key), 'PBKDF2', false, ['deriveKey'])
      .then(function (base) {
        return crypto.subtle.deriveKey({ name: 'PBKDF2', salt: bytes(b.s), iterations: b.i, hash: 'SHA-256' }, base,
          { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
      })
      .then(function (k) { return crypto.subtle.decrypt({ name: 'AES-GCM', iv: bytes(b.n) }, k, bytes(b.c)); })
      .then(function (buf) { return new TextDecoder().decode(buf); });
  };
  var store = function (name, v) {
    try {
      if (v === undefined) return localStorage.getItem(name);
      if (v === null) localStorage.removeItem(name); else localStorage.setItem(name, v);
    } catch (e) { return null; }
  };
  var unseal = function (n, answer, quiet) {
    var box = root.querySelector('[data-sealed="' + n + '"]');
    if (!box) return Promise.resolve(false);
    if (box.getAttribute('data-open')) return Promise.resolve(true);
    return open(box.getAttribute('data-blob'), norm(answer, ordered(n))).then(function (text) {
      box.innerHTML = text;
      box.setAttribute('data-open', '1');
      box.removeAttribute('data-blob');
      var form = root.querySelector('[data-seal="' + n + '"]');
      if (form) {
        var input = form.querySelector('input');
        input.value = answer; input.readOnly = true;
        form.querySelector('button').hidden = true;
        form.classList.add('is-open');
      }
      store('revere-letter-' + n, answer);
      if (!quiet) { var h = box.querySelector('h2'); if (h) h.focus({ preventScroll: true }); }
      if (n === '2' || n === 2) claim();
      return true;
    }, function () { return false; });
  };
  root.addEventListener('submit', function (e) {
    var f = e.target.closest('form[data-seal]');
    if (!f) return;
    e.preventDefault();
    var n = f.getAttribute('data-seal'), a = f.querySelector('input').value, msg = f.querySelector('[data-seal-msg]');
    if (!norm(a, true)) { msg.textContent = 'The letter stays sealed.'; return; }
    var b = f.querySelector('button');
    b.disabled = true; msg.textContent = '';
    unseal(n, a).then(function (ok) {
      b.disabled = false;
      msg.textContent = ok ? '' : 'The letter stays sealed.';
    });
  });
  var say = function (box, first, n, k) {
    var nth = n < 1000 ? 'the ' + indepWords(n, false) : 'number ' + n;
    box.innerHTML = '';
    var p1 = document.createElement('p'), p2 = document.createElement('p'), p3 = document.createElement('p'), a = document.createElement('a');
    p1.textContent = first + ', you are ' + nth + ' member of The Revere Society to read both letters.';
    p2.textContent = 'The lanterns on your card are lit.';
    a.href = '/card#' + k.replace('-', ''); a.textContent = 'See your card';
    p3.appendChild(a);
    box.appendChild(p1); box.appendChild(p2); box.appendChild(p3);
  };
  var claim = function () {
    var f = root.querySelector('form[data-found]');
    if (!f || f.getAttribute('data-ready')) return;
    f.setAttribute('data-ready', '1');
    var msg = f.querySelector('[data-found-msg]');
    var done = function (r) {
      var box = document.createElement('div');
      box.className = 'found-done';
      box.setAttribute('role', 'status');
      say(box, r.first, r.n, r.k);
      f.hidden = true;
      f.parentNode.insertBefore(box, f.nextSibling);
    };
    var kept = null;
    try { kept = JSON.parse(store('revere-letters-card') || 'null'); } catch (e) {}
    if (kept && kept.first && kept.n && kept.k) { done(kept); return; }
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var k = (f.querySelector('input[name="k"]').value || '').toUpperCase().replace(/[^0-9A-Z]/g, '');
      if (k.length !== 8) { msg.textContent = 'A member key has eight letters and numbers, like ABCD-2345.'; return; }
      if (!window.REVERE_ROLL_URL || !window.revereRoll) { msg.textContent = 'The roll cannot be reached from here. Try again from reveresociety.org.'; return; }
      var b = f.querySelector('button[type="submit"]');
      b.disabled = true; b.textContent = 'Checking the roll'; msg.textContent = '';
      window.revereRoll({ type: 'found', k: k, words: norm(store('revere-letter-2') || '', true) }).then(function (res) {
        b.disabled = false; b.textContent = 'Mark my card';
        if (!res.member) {
          msg.innerHTML = 'That key is not on the roll. Check the link in your welcome email, or <a href="/join">join The Revere Society</a>.';
          return;
        }
        var r = { first: String(res.first || ''), n: +res.n, k: String(res.k || '') };
        if (!r.n || !r.k) { msg.textContent = 'The roll did not answer. Try again in a minute.'; return; }
        store('revere-letters-card', JSON.stringify(r));
        done(r);
      }).catch(function () {
        b.disabled = false; b.textContent = 'Mark my card';
        msg.textContent = 'The roll did not answer. Try again in a minute.';
      });
    });
  };
  var reopen = function (n) {
    var a = store('revere-letter-' + n);
    if (!a) return Promise.resolve(false);
    return unseal(String(n), a, true).then(function (ok) { if (!ok) store('revere-letter-' + n, null); return ok; });
  };
  reopen(1).then(function (ok) { if (ok) reopen(2); });
})();
