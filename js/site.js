// The Revere Society. Small behaviors only: the phone menu, the forms and the year in the footer.
(function () {
  var nav = document.querySelector('.nav');
  var btn = document.querySelector('.menu-btn');
  if (nav && btn) {
    var setOpen = function (open) {
      nav.classList.toggle('open', open);
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.textContent = open ? 'Close' : 'Menu';
    };
    btn.addEventListener('click', function () { setOpen(!nav.classList.contains('open')); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && nav.classList.contains('open')) { setOpen(false); btn.focus(); }
    });
  }

  // Forms. On reveresociety.org (or its github.io address) they post to Web3Forms, which emails each
  // submission and sends the visitor to the thank-you page. Anywhere else (a preview, a file on a computer)
  // they go straight to the thank-you page so every page can be tried without sending anything.
  var key = window.REVERE_FORMS_KEY || '';
  var live = /(^|\.)(reveresociety\.org|github\.io)$/.test(location.hostname);
  document.querySelectorAll('form[data-thanks]').forEach(function (f) {
    var k = f.querySelector('input[name="access_key"]');
    if (k && key) { k.value = key; }
    f.addEventListener('submit', function (e) {
      if (!live) { e.preventDefault(); location.href = f.getAttribute('data-thanks'); return; }
      var b = f.querySelector('button[type="submit"]');
      if (b) { b.disabled = true; b.textContent = 'Sending'; }
    });
  });
  // A page restored from the back button gets its buttons back.
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('form[data-thanks] button[type="submit"][disabled]').forEach(function (b) {
      b.disabled = false; b.textContent = b.getAttribute('data-label') || b.textContent;
    });
  });
  document.querySelectorAll('form[data-thanks] button[type="submit"]').forEach(function (b) {
    b.setAttribute('data-label', b.textContent);
  });

  // An email typed on the home page carries into the Add Your Name form. With scripts on it travels in
  // sessionStorage, so the address never appears in a web address; without them the form falls back to ?email=.
  var hero = document.querySelector('.hero-form');
  if (hero) {
    hero.addEventListener('submit', function (e) {
      var v = hero.querySelector('input[type="email"]').value;
      try { sessionStorage.setItem('revere-email', v); e.preventDefault(); location.href = hero.getAttribute('action'); } catch (err) {}
    });
  }
  var email = new URLSearchParams(location.search).get('email');
  try { email = email || sessionStorage.getItem('revere-email'); sessionStorage.removeItem('revere-email'); } catch (err) {}
  var field = document.querySelector('#join-email');
  if (email && field) {
    field.value = email;
    var first = document.querySelector('#join-first');
    if (first) { first.focus(); }
  }

  // Ages on the emergencies page stay current between rebuilds of the site.
  document.querySelectorAll('[data-since]').forEach(function (el) {
    var p = el.getAttribute('data-since').split('-');
    var d = new Date(+p[0], +p[1] - 1, +p[2]), now = new Date();
    var m = (now.getFullYear() - d.getFullYear()) * 12 + now.getMonth() - d.getMonth() - (now.getDate() < d.getDate() ? 1 : 0);
    if (m < 0) { return; }
    var yrs = Math.floor(m / 12);
    if (el.hasAttribute('data-bare')) { el.textContent = String(yrs); return; }
    el.textContent = yrs >= 1 ? yrs + (yrs === 1 ? ' year' : ' years') : m + (m === 1 ? ' month' : ' months');
  });

  var y = document.querySelector('[data-year]');
  if (y) { y.textContent = new Date().getFullYear(); }
})();
