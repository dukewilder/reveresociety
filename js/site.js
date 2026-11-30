// The Revere Society. Small behaviors only: the phone menu, copy-link buttons and local previews of forms.
(function () {
  var nav = document.querySelector('.nav');
  var btn = document.querySelector('.menu-btn');
  if (nav && btn) {
    btn.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.textContent = open ? 'Close' : 'Menu';
    });
  }

  document.querySelectorAll('[data-copy]').forEach(function (el) {
    el.addEventListener('click', function () {
      var url = el.getAttribute('data-copy');
      var done = function () {
        var old = el.textContent;
        el.textContent = 'Link copied';
        setTimeout(function () { el.textContent = old; }, 2000);
      };
      if (navigator.clipboard) { navigator.clipboard.writeText(url).then(done, done); } else { done(); }
    });
  });

  // Forms. On reveresociety.org (or its github.io address) they post to Web3Forms, which emails each
  // submission and sends the visitor to the thank-you page. Anywhere else (a preview, a file on a computer)
  // they go straight to the thank-you page so every page can be tried without sending anything.
  var key = window.REVERE_FORMS_KEY || '';
  var live = /(^|\.)(reveresociety\.org|github\.io)$/.test(location.hostname);
  document.querySelectorAll('form[data-thanks]').forEach(function (f) {
    var k = f.querySelector('input[name="access_key"]');
    if (k) { k.value = key; }
    if (!live) {
      f.addEventListener('submit', function (e) {
        e.preventDefault();
        location.href = f.getAttribute('data-thanks');
      });
    }
  });

  // Carry an email typed on one page into the Add Your Name form.
  var params = new URLSearchParams(location.search);
  var email = params.get('email');
  var field = document.querySelector('#join-email');
  if (email && field) { field.value = email; }

  var y = document.querySelector('[data-year]');
  if (y) { y.textContent = new Date().getFullYear(); }
})();
