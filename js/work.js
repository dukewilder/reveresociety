// The Revere Society. The reading guide on a work in the Library: it marks where the reader is in the margin
// contents on a wide screen, and on narrower screens shows a bar under the menu that names the part being read
// and opens the contents.
(function () {
  var text = document.querySelector('.work-text');
  var bar = document.querySelector('.work-bar');
  if (!text || !bar) return;
  var where = bar.querySelector('.wb-where');
  var sheet = document.querySelector('.work-sheet');
  var box = document.querySelector('.work-toc');
  var about = document.getElementById('about');
  var word = bar.getAttribute('data-word') || '';
  var total = bar.getAttribute('data-total') || '';
  var marks = [].slice.call(text.querySelectorAll('.w-part, .w-num'));
  if (about) marks.push(about);
  var side = [].slice.call(document.querySelectorAll('.work-side a, .work-sheet a'));
  var nav = document.querySelector('.nav');
  var progress = bar.querySelector('.wb-progress');
  var ticking = false;
  var sideBox = document.querySelector('.work-side'), lastCur = null;

  function navHeight() { return nav ? nav.getBoundingClientRect().height : 0; }

  function update() {
    ticking = false;
    var line = navHeight() + (bar.hidden ? 0 : bar.offsetHeight) + 48;   // a part counts once it reaches the reading line
    var part = null, num = null;
    for (var i = 0; i < marks.length; i++) {
      var m = marks[i];
      if (m.getBoundingClientRect().top > line) break;
      if (m.classList.contains('w-num')) { num = m; } else { part = m; num = null; }
    }
    var label = num ? word + ' ' + num.id.split('-').pop() + (total ? ' of ' + total : '')
                    : part ? (part.getAttribute('data-label') || 'About this text') : 'Contents';
    if (where.textContent !== label) where.textContent = label;
    var partId = part ? part.id : '', numId = num ? num.id : '';
    side.forEach(function (a) {
      var id = a.getAttribute('href').slice(1);
      if (id === partId || id === numId) a.setAttribute('aria-current', 'location');
      else a.removeAttribute('aria-current');
    });
    if (sideBox && sideBox.offsetParent) {   // a long contents in the margin keeps the part being read in view
      var cur = sideBox.querySelector('a[aria-current]');
      if (cur && cur !== lastCur) {
        lastCur = cur;
        var r = cur.getBoundingClientRect(), b = sideBox.getBoundingClientRect();
        if (r.top < b.top + 24 || r.bottom > b.bottom - 24) sideBox.scrollTop += (r.top - b.top) - b.height / 3;
      }
    }
    var start = box ? box.getBoundingClientRect().bottom : text.getBoundingClientRect().top;
    var show = start < navHeight();
    if (bar.hidden === show) bar.hidden = !show;
    bar.style.top = navHeight() + 'px';
    if (progress) {   // how far through the text the reader has come
      var r = text.getBoundingClientRect(), span = r.height - window.innerHeight + line;
      var f = span > 0 ? Math.min(1, Math.max(0, (line - r.top) / span)) : 1;
      progress.style.transform = 'scaleX(' + f.toFixed(3) + ')';
    }
  }

  function onScroll() {
    if (!ticking) { ticking = true; window.requestAnimationFrame(update); }
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll);
  update();

  if (!sheet || typeof sheet.showModal !== 'function') {
    bar.querySelector('.wb-open').addEventListener('click', function () {
      if (box) box.scrollIntoView();
    });
    return;
  }
  var open = bar.querySelector('.wb-open');
  open.addEventListener('click', function () {
    sheet.showModal();
    document.documentElement.classList.add('menu-open');
    open.setAttribute('aria-expanded', 'true');
  });
  sheet.addEventListener('close', function () {
    document.documentElement.classList.remove('menu-open');
    open.setAttribute('aria-expanded', 'false');
  });
  sheet.querySelector('.sheet-close').addEventListener('click', function () { sheet.close(); });
  sheet.addEventListener('click', function (e) {
    var a = e.target.closest('a');
    if (a) sheet.close();   // the link then takes the reader to the part
  });
})();

// Side notes stand in the right margin on a wide screen; where one would run into the one before it, it moves down.
(function () {
  var notes = [].slice.call(document.querySelectorAll('.work-text .w-mn'));
  if (!notes.length) return;
  function stack() {
    var last = -Infinity;
    notes.forEach(function (n) {
      n.style.marginTop = '';
      if (window.getComputedStyle(n).position !== 'absolute') return;
      var r = n.getBoundingClientRect(), top = r.top + window.scrollY;
      var shift = Math.max(0, last + 16 - top);
      if (shift) n.style.marginTop = shift + 'px';
      last = top + shift + r.height;
    });
  }
  var t = null;
  window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(stack, 120); });
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(stack);
  window.addEventListener('load', stack);
  stack();
})();
