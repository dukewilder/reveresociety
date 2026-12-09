// The Revere Society. Small behaviors only: the phone menu, the forms and the year in the footer.
(function () {
  // The home page's video. The play card links to YouTube; pressing it swaps in YouTube's player from the
  // nocookie address, so nothing loads from Google until someone chooses to watch.
  document.querySelectorAll('[data-yt]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return;
      e.preventDefault();
      var f = document.createElement('iframe');
      f.src = 'https://www.youtube-nocookie.com/embed/' + a.getAttribute('data-yt') + '?autoplay=1&rel=0&playsinline=1';
      f.title = a.getAttribute('data-title') || 'Video';
      f.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
      f.setAttribute('allowfullscreen', '');
      f.referrerPolicy = 'strict-origin-when-cross-origin';
      a.replaceWith(f);
      f.focus();
    });
  });

  var nav = document.querySelector('.nav');
  var btn = document.querySelector('.menu-btn');
  if (nav && btn) {
    var setOpen = function (open) {
      nav.classList.toggle('open', open);
      document.documentElement.classList.toggle('menu-open', open);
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
  var rollUrl = window.REVERE_ROLL_URL || '';
  var save = function (k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch (err) {} };
  var load = function (k, store) { try { return JSON.parse((store || sessionStorage).getItem(k) || 'null'); } catch (err) { return null; } };

  // The roll is a Google Sheet behind a small script. It numbers each new member and records each renewal.
  // One retry covers a slow first answer; after that the form falls back to Web3Forms so no name is lost.
  var toRoll = function (data) {
    var once = function () {
      var ctl = window.AbortController ? new AbortController() : null;
      var t = setTimeout(function () { if (ctl) { ctl.abort(); } }, 20000);
      return fetch(rollUrl, { method: 'POST', body: JSON.stringify(data), signal: ctl ? ctl.signal : undefined })
        .then(function (r) { clearTimeout(t); return r.json(); })
        .then(function (j) { if (!j || !j.ok) { throw new Error('roll'); } return j; });
    };
    return once().catch(function () { return new Promise(function (ok) { setTimeout(ok, 1500); }).then(once); });
  };
  // The Midnight Ride takes a free signup posted from the reader's own browser (Substack refuses the same
  // request from a server). No cookies go with it, so a reader signed in to Substack is never mixed up with
  // the address typed here. keepalive lets it finish while the page moves on.
  var RIDE = 'https://midnightride.reveresociety.org';
  var rideSignup = function (email) {
    var here = location.href, from = document.referrer || '';
    var body = new URLSearchParams({ email: email, source: 'embed', first_url: here, first_referrer: from,
                                     current_url: here, current_referrer: from, first_session_url: here, first_session_referrer: from });
    try {
      return fetch(RIDE + '/api/v1/free', { method: 'POST', mode: 'no-cors', credentials: 'omit', keepalive: true,
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: body.toString() });
    } catch (err) { return Promise.reject(err); }
  };
  var val = function (f, name) { var el = f.querySelector('[name="' + name + '"]'); return el ? el.value.trim() : ''; };
  var rollData = function (f, kind) {
    var d = { type: kind, first_name: val(f, 'first_name'), last_name: val(f, 'last_name'), email: val(f, 'email') };
    var bot = f.querySelector('input[name="botcheck"]');
    if (bot && bot.checked) { d.botcheck = 'on'; }
    if (kind === 'join') {
      var picked = function (g) {
        return [].map.call(f.querySelectorAll('input[data-group="' + g + '"]:checked'), function (c) { return c.value; });
      };
      d.zip = val(f, 'zip'); d.watch = picked('watch'); d.also = picked('do');
      var ride = f.querySelector('input[name="midnight_ride"]');
      d.midnight_ride = !!(ride && ride.checked);
      d.pledge = f.querySelector('input[name="pledge"]:checked') ? 'taken' : '';
    } else {
      d.this_year = val(f, 'this_year');
      d.pledge = f.querySelector('input[name="pledge"]:checked') ? 'renewed' : '';
    }
    return d;
  };
  // Joining and answering the roll wait on the pledge. The button stays greyed out until the box is ticked;
  // without the script the box is still required, so the form never goes through without it.
  document.querySelectorAll('form').forEach(function (f) {
    var pledge = f.querySelector('input[name="pledge"][required]');
    var b = f.querySelector('button[type="submit"]');
    if (!pledge || !b) { return; }
    var hint = document.createElement('span');
    hint.className = 'visually-hidden';
    hint.id = (pledge.id || 'pledge') + '-first';
    hint.textContent = 'Tick the pledge box first.';
    b.parentNode.insertBefore(hint, b.nextSibling);
    var sync = function () {
      var waiting = !pledge.checked;
      b.disabled = waiting;
      b.classList.toggle('needs-pledge', waiting);
      if (waiting) { b.setAttribute('aria-describedby', hint.id); } else { b.removeAttribute('aria-describedby'); }
    };
    pledge.addEventListener('change', sync);
    window.addEventListener('pageshow', sync);
    sync();
  });
  document.querySelectorAll('form[data-thanks]').forEach(function (f) {
    var k = f.querySelector('input[name="access_key"]');
    if (k && key) { k.value = key; }
    f.addEventListener('submit', function (e) {
      // The join form needs at least one thing the member will do.
      var group = f.querySelector('[data-need-one]');
      if (group) {
        var picked = [].map.call(group.querySelectorAll('input[data-choice]:checked'), function (c) { return c.getAttribute('data-choice'); });
        var msg = group.querySelector('[data-need-one-msg]');
        if (!picked.length) {
          e.preventDefault();
          if (msg) msg.hidden = false;
          group.querySelector('input').focus();
          return;
        }
        if (msg) msg.hidden = true;
        // The choices go to the welcome page in sessionStorage, never in the address.
        try { sessionStorage.setItem('revere-choices', JSON.stringify(picked)); } catch (err) {}
      }
      if (!live) { e.preventDefault(); location.href = f.getAttribute('data-thanks'); return; }
      // A member who ticks the newsletter box is signed up to The Midnight Ride in the same step.
      var ride = f.querySelector('input[name="midnight_ride"]');
      var bot = f.querySelector('input[name="botcheck"]');
      var rideOn = !!(ride && ride.checked && val(f, 'email')) && !(bot && bot.checked);
      if (rideOn) { rideSignup(val(f, 'email')).catch(function () {}); }
      if (ride) { try { sessionStorage.setItem('revere-ride', rideOn ? '1' : '0'); } catch (err) {} }
      var b = f.querySelector('button[type="submit"]');
      if (b) { b.disabled = true; b.textContent = 'Sending'; }
      var kind = f.getAttribute('data-roll');
      if (!kind || !rollUrl) { return; }
      e.preventDefault();
      var data = rollData(f, kind);
      var missing = f.querySelector('[data-roll-missing]');
      if (missing) { missing.hidden = true; }
      toRoll(data).then(function (res) {
        if (kind === 'roll' && res.found === false) {
          if (missing) { missing.hidden = false; }
          if (b) { b.disabled = false; b.textContent = b.getAttribute('data-label') || 'Answer the roll'; }
          return;
        }
        save('revere-member', res);
        location.href = f.getAttribute('data-thanks');
      }).catch(function () {
        // The roll could not be reached. Web3Forms emails the submission instead, and the welcome page tries the roll again.
        try { localStorage.setItem('revere-pending', JSON.stringify(data)); } catch (err) {}
        save('revere-member', { queued: true });
        HTMLFormElement.prototype.submit.call(f);
      });
    });
  });
  // The welcome page tells a member who ticked the newsletter box that The Midnight Ride is on its way.
  var rideYes = document.querySelector('[data-ride-yes]');
  if (rideYes) {
    var wantsRide = null;
    try { wantsRide = sessionStorage.getItem('revere-ride'); } catch (err) {}
    if (wantsRide === '1') rideYes.hidden = false;
  }
  // The newsletter boxes on the home page and the newsletter page sign up in the background and land on
  // /subscribed. Without the script, or if the request cannot be sent, the form posts to Substack itself.
  document.querySelectorAll('form[data-ride]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      var mail = f.querySelector('input[type="email"]');
      if (!mail || !mail.value.trim() || (f.checkValidity && !f.checkValidity())) return;
      e.preventDefault();
      var b = f.querySelector('button[type="submit"]');
      if (b) { b.disabled = true; b.textContent = 'Sending'; }
      rideSignup(mail.value.trim()).then(function () { location.href = '/subscribed'; }, function () { f.submit(); });
    });
  });
  // The welcome page lists where to start on each thing the new member chose.
  var starts = document.querySelector('[data-choices]');
  if (starts) {
    var chosen = [];
    try { chosen = JSON.parse(sessionStorage.getItem('revere-choices') || '[]'); } catch (err) {}
    var shown = 0;
    chosen.forEach(function (k) {
      var li = starts.querySelector('li[data-choice="' + k + '"]');
      if (li) { li.hidden = false; shown++; }
    });
    if (shown) {
      starts.hidden = false;
      var generic = document.querySelector('[data-no-choices]');
      if (generic) generic.hidden = true;
    }
  }
  // The welcome page shows the new member's number and card. A join that fell back to Web3Forms is sent to the roll again here.
  var note = document.querySelector('[data-member]');
  if (note) {
    var show = function (m) {
      if (m && m.k) {
        note.querySelector('[data-member-key]').textContent = m.k;
        note.querySelector('[data-member-card]').href = '/card#' + m.k;
        note.hidden = false;
        document.querySelector('[data-member-queued]').hidden = true;
      } else if (m && m.existing) {
        document.querySelector('[data-member-existing]').hidden = false;
      } else if (m && m.queued) {
        document.querySelector('[data-member-queued]').hidden = false;
      }
    };
    var member = load('revere-member');
    show(member);
    var pending = load('revere-pending', localStorage);
    if (pending && rollUrl) {
      toRoll(pending).then(function (res) {
        try { localStorage.removeItem('revere-pending'); } catch (err) {}
        save('revere-member', res);
        show(res);
      }).catch(function () {});
    }
  }
  var renewed = document.querySelector('[data-renewed]');
  if (renewed) { var rm = load('revere-member'); renewed.hidden = !(rm && rm.found); }
  // The member card. The address carries the member's key after the #, so it never reaches a server log.
  // The card asks the live roll for the name, so a card for someone no longer on the roll stops opening.
  var card = document.querySelector('[data-card]');
  if (card) {
    window.addEventListener('hashchange', function () { location.reload(); });
    document.addEventListener('DOMContentLoaded', function () {
      var q = function (sel) { return document.querySelector(sel); };
      var status = q('[data-card-status]');
      var key = decodeURIComponent(location.hash.replace(/^#/, '')).toUpperCase().replace(/[^0-9A-Z]/g, '');
      var missing = function () { status.hidden = true; q('[data-card-missing]').hidden = false; };
      if (key.length !== 8 || !rollUrl) { missing(); return; }
      var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
      var ORD = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'eleventh', 'twelfth',
                 'thirteenth', 'fourteenth', 'fifteenth', 'sixteenth', 'seventeenth', 'eighteenth', 'nineteenth', 'twentieth'];
      var dayWord = function (d) { return d <= 20 ? ORD[d - 1] : (d < 30 ? 'twenty-' + ORD[d - 21] : (d === 30 ? 'thirtieth' : 'thirty-first')); };
      fetch(rollUrl + '?a=card&k=' + encodeURIComponent(key))
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (!d || !d.ok) { missing(); return; }
          var p = d.joined.split('-');
          q('[data-card-name]').textContent = d.first + ' ' + d.last;
          q('[data-card-joined]').textContent = 'this ' + dayWord(+p[2]) + ' day of ' + MONTHS[+p[1] - 1] + ',\u00a0' + p[0];
          q('[data-card-key]').textContent = d.k;
          var years = d.renewed || [];
          var yl = q('[data-card-years]');
          yl.textContent = years.length ? 'Answered the roll in ' + years.join(', ') : '';
          yl.hidden = !years.length;
          var now = new Date();
          status.textContent = 'On the roll. Checked against the live roll on ' + MONTHS[now.getMonth()] + ' ' + now.getDate() + ', ' + now.getFullYear() + '.';
          document.title = d.first + ' ' + d.last + ' | The Revere Society';
          card.hidden = false;
          q('[data-card-actions]').hidden = false;
          // A long name steps down in size until it fits on one line, never below the 28 px the brand book sets
          // for Libre Caslon Display; past that it wraps.
          var name = q('[data-card-name]'), size = 72, unit = card.clientWidth / 850;
          var floor = Math.max(40, Math.ceil(28 / unit));
          name.style.setProperty('--fs', size);
          while (name.scrollWidth > name.clientWidth + 1 && size - 2 >= floor) { size -= 2; name.style.setProperty('--fs', size); }
          if (name.scrollWidth > name.clientWidth + 1) { name.classList.add('wrap'); }
        })
        .catch(function () { status.textContent = 'The roll could not be reached just now. Try again in a minute.'; });
      q('[data-print]').addEventListener('click', function () { window.print(); });
      q('[data-copy]').addEventListener('click', function (e) {
        var b = e.currentTarget;
        var done = function () { b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy the link'; }, 2000); };
        if (navigator.clipboard) { navigator.clipboard.writeText(location.href).then(done, function () {}); }
      });
    });
  }
  // The roll is open for a week from April 18 by the reader's own calendar.
  var rollOpen = document.querySelector('[data-roll-open]');
  if (rollOpen) {
    var now = new Date();
    var open = now.getMonth() === 3 && now.getDate() >= 18 && now.getDate() <= 25;
    rollOpen.hidden = !open;
    document.querySelector('[data-roll-closed]').hidden = open;
  }
  // A page restored from the back button gets its buttons back, except a button still waiting on the pledge.
  window.addEventListener('pageshow', function () {
    document.querySelectorAll('form[data-thanks] button[type="submit"][disabled]').forEach(function (b) {
      b.textContent = b.getAttribute('data-label') || b.textContent;
      if (!b.classList.contains('needs-pledge')) { b.disabled = false; }
    });
  });
  document.querySelectorAll('form[data-thanks] button[type="submit"]').forEach(function (b) {
    b.setAttribute('data-label', b.textContent);
  });

  // An email typed on the home page carries into the join form. With scripts on it travels in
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

  // The old address of Where the five principles come from, #where-they-come-from, still lands on it.
  var origins = document.querySelector('[data-origins]');
  if (origins && location.hash === '#where-they-come-from') {
    try { history.replaceState(null, '', '#' + origins.id); } catch (e) {}
    origins.scrollIntoView();
  }

  var y = document.querySelector('[data-year]');
  if (y) { y.textContent = new Date().getFullYear(); }
  // @reveresoc on About opens a list of every account; the link itself goes to X if the dialog cannot open.
  var soc = document.getElementById('social');
  if (soc && typeof soc.showModal === 'function') {
    document.querySelectorAll('[data-social-open]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return;
        e.preventDefault();
        soc.showModal();
      });
    });
    soc.addEventListener('click', function (e) {
      if (e.target.closest('[data-close]') || e.target === soc) soc.close();
    });
  }
})();
