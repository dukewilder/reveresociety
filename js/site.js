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
    if (k) { k.value = key; }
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

  // An email typed on the home page carries into the Add Your Name form.
  var params = new URLSearchParams(location.search);
  var email = params.get('email');
  var field = document.querySelector('#join-email');
  if (email && field) {
    field.value = email;
    var first = document.querySelector('#join-first');
    if (first) { first.focus(); }
  }

  var y = document.querySelector('[data-year]');
  if (y) { y.textContent = new Date().getFullYear(); }
})();
