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
  window.revereRoll = toRoll;   // for page scripts that write to the roll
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

  // ------------------------------------------------------------ the action counter
  // Counts what readers finish (a letter written, a comment sent, a meeting calendar found), never who did it. A count
  // carries the event, the page, a state code or kind where the tool already has one, and the campaign tag of the post
  // that brought the visit. No name, address, text, cookie, or ID that follows a reader. Off with Global Privacy Control
  // or Do Not Track, and off entirely while REVERE_COUNT_URL is empty.
  var SOCIAL = { 'x.com': 'x', 't.co': 'x', 'twitter.com': 'x', 'facebook.com': 'facebook', 'l.facebook.com': 'facebook', 'm.facebook.com': 'facebook',
    'instagram.com': 'instagram', 'l.instagram.com': 'instagram', 'youtube.com': 'youtube', 'tiktok.com': 'tiktok', 'linkedin.com': 'linkedin',
    'lnkd.in': 'linkedin', 'substack.com': 'substack', 'midnightride.reveresociety.org': 'substack', 'google.com': 'google', 'bing.com': 'bing', 'duckduckgo.com': 'duckduckgo' };
  try {
    var qs = new URLSearchParams(location.search), utm = (qs.get('utm_source') || '').toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 30);
    if (utm) { sessionStorage.setItem('revere-src', utm); }
    else if (!sessionStorage.getItem('revere-src') && document.referrer) {
      var rh = new URL(document.referrer).hostname.replace(/^www\./, '');
      if (rh !== location.hostname.replace(/^www\./, '')) { sessionStorage.setItem('revere-src', SOCIAL[rh] || 'other'); }
    }
  } catch (err) {}
  window.rsCount = function (event, dims) {
    try {
      var url = window.REVERE_COUNT_URL;
      if (!url || navigator.globalPrivacyControl || navigator.doNotTrack === '1') return;
      var src = ''; try { src = sessionStorage.getItem('revere-src') || ''; } catch (err) {}
      var body = JSON.stringify({ e: event, d: dims || {}, p: location.pathname, s: src });
      if (navigator.sendBeacon) { navigator.sendBeacon(url, new Blob([body], { type: 'text/plain' })); }
      else { fetch(url, { method: 'POST', body: body, mode: 'no-cors', keepalive: true }).catch(function () {}); }
    } catch (err) {}
  };
  // links that count themselves: data-count="event" with data-count-* labels, the watch kit's files, and the
  // Library's links to the original scans
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a, button');
    if (!a) return;
    var ev = a.getAttribute('data-count');
    if (ev) {
      var d = {};
      [].forEach.call(a.attributes, function (at) { if (at.name.indexOf('data-count-') === 0) d[at.name.slice(11)] = at.value; });
      window.rsCount(ev, d);
      return;
    }
    var href = a.getAttribute('href') || '';
    if (/^\/kit\/[^?#]+\.[a-z0-9]+$/i.test(href)) { window.rsCount('kit-file', { file: href.split('/').pop().replace(/\.[a-z0-9]+$/i, '').toLowerCase().slice(0, 40) }); }
    else if (/^https:\/\/archive\.org\/details\//.test(href) && /^\/library\/[a-z0-9-]+$/.test(location.pathname)) { window.rsCount('scan-open', { work: location.pathname.split('/').pop() }); }
  }, true);

  document.querySelectorAll('form[data-thanks]').forEach(function (f) {
    var k = f.querySelector('input[name="access_key"]');
    if (k && key) { k.value = key; }
    f.addEventListener('submit', function (e) {
      // The join form's choices go to the welcome page in sessionStorage, never in the address. A member may join
      // with the pledge alone (Dylan, December 20, 2026); the welcome page then shows its general start.
      var group = f.querySelector('[data-choices]');
      if (group) {
        var picked = [].map.call(group.querySelectorAll('input[data-choice]:checked'), function (c) { return c.getAttribute('data-choice'); });
        try { sessionStorage.setItem('revere-choices', JSON.stringify(picked)); } catch (err) {}
      }
      var formName = ({ '/word-received': 'word', '/message-sent': 'contact' })[f.getAttribute('data-thanks')] || 'form';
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
      if (!kind) { window.rsCount('form-sent', { form: formName }); }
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
        window.rsCount(kind === 'roll' ? 'roll-answered' : 'joined');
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
      rideSignup(mail.value.trim()).then(function () { window.rsCount('ride-signup'); location.href = '/subscribed'; }, function () { f.submit(); });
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
          q('[data-card-joined]').textContent = 'this ' + dayWord(+p[2]) + ' day of ' + MONTHS[+p[1] - 1] + ', ' + p[0] +
            ', and of the Independence of the United States the ' + indepWords(indepYear(new Date(+p[0], +p[1] - 1, +p[2])), false);
          q('[data-card-key]').textContent = d.k;
          var lamps = q('[data-card-lanterns]');
          if (lamps && d.letters) { lamps.classList.add('lit'); lamps.setAttribute('aria-label', 'The seal of The Revere Society between two lit lanterns'); }
          // A line the roll writes for a member, set at the card's foot.
          var fnd = q('[data-card-found]');
          if (fnd && d.mark && !d.letters) {
            fnd.textContent = d.mark;
            fnd.hidden = false;
          }
          var years = d.renewed || [];
          var yl = q('[data-card-years]');
          // The years answered left the card on December 16, 2026 (Dylan): the key alone stands under the seal.
          if (yl) { yl.textContent = years.length ? 'Answered the roll in ' + years.join(', ') : ''; yl.hidden = !years.length; }
          var now = new Date();
          status.textContent = 'On the roll. Checked against the live roll on ' + MONTHS[now.getMonth()] + ' ' + now.getDate() + ', ' + now.getFullYear() + '.';
          document.title = d.first + ' ' + d.last + ' | The Revere Society';
          card.hidden = false;
          q('[data-card-actions]').hidden = false;
          // A long name steps down in size until it fits on one line, never below the 28 px the brand book sets
          // for Libre Caslon Display; past that it wraps.
          var name = q('[data-card-name]'), size = 80, unit = card.clientWidth / 850;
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
  // The footer dates the page in the year of American Independence, which turns over each July 4.
  var ind = document.querySelector('[data-indep]');
  if (ind) { ind.textContent = indepWords(indepYear(new Date()), true); }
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

  // The Library: a cover opens its card, the arrows walk the shelf, and the address keeps the work, so a link to
  // /library#locke opens Locke and the back button closes the card.
  var shelf = document.querySelector('.books');
  if (shelf && window.HTMLDialogElement) {
    var works = [].slice.call(shelf.children);
    var cardOf = function (li) { return li.querySelector('.bk-card'); };
    var openWork = function () { return works.filter(function (li) { return cardOf(li).open; })[0]; };
    var pushed = false;
    var showWork = function (li, rise) {
      var was = openWork();
      if (was === li) return;
      if (was) cardOf(was).close();
      var c = cardOf(li);
      if (rise) c.setAttribute('data-rise', ''); else c.removeAttribute('data-rise');
      c.showModal(); c.scrollTop = 0;
    };
    var bare = location.pathname + location.search;
    var closeWork = function () {
      var li = openWork();
      if (!li) return;
      if (pushed) { history.back(); return; }
      cardOf(li).close(); history.replaceState(null, '', bare);
      li.querySelector('.bk-open').focus();
    };
    var fromAddress = function () {
      var li = works.filter(function (w) { return '#' + w.id === location.hash; })[0], was = openWork();
      if (li) { showWork(li, true); return; }
      pushed = false;
      if (was) { cardOf(was).close(); was.querySelector('.bk-open').focus(); }
    };
    works.forEach(function (li, i) {
      li.querySelector('.bk-open').addEventListener('click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.button > 0) return;
        e.preventDefault();
        history.pushState(null, '', '#' + li.id); pushed = true;
        showWork(li, true);
      });
      var c = cardOf(li);
      var step = function (by) {
        var to = works[(i + by + works.length) % works.length];
        history.replaceState(null, '', '#' + to.id);
        showWork(to, false);
        cardOf(to).querySelector('[data-step="' + by + '"]').focus({ preventScroll: true });
      };
      c.addEventListener('click', function (e) {
        var s = e.target.closest('[data-step]');
        if (s) { step(+s.getAttribute('data-step')); } else if (e.target === c || e.target.closest('[data-close]')) { closeWork(); }
      });
      c.addEventListener('cancel', function (e) { e.preventDefault(); closeWork(); });
      c.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowRight') { step(1); } else if (e.key === 'ArrowLeft') { step(-1); }
      });
    });
    window.addEventListener('popstate', fromAddress);
    window.addEventListener('hashchange', fromAddress);
    fromAddress();
  }

  // A confirmation page dates itself in words, like a receipt: Received this fourteenth day of December, 2026.
  var receipt = document.querySelector('[data-receipt]');
  if (receipt) {
    var rNow = new Date();
    var rMonths = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    receipt.textContent = receipt.getAttribute('data-receipt') + ' this ' + ordWord(rNow.getDate()) + ' day of ' +
      rMonths[rNow.getMonth()] + ', ' + rNow.getFullYear() + '.';
    receipt.hidden = false;
  }

  // Handed down, the Library's family tree. Pointing to a work lights the line it came down and the works that took it
  // up. Choosing a line of descent shows its register, lights it in Lantern, and numbers its works on the chart.
  // An address ending #tree-dickinson (a work's page links there) opens the tree on that work with its line lit.
  var hd = document.querySelector('.handed');
  if (hd) {
    var hdChart = hd.querySelector('.hd-chart');
    var hdPaths = [].slice.call(hd.querySelectorAll('.over path'));
    var hdPlates = [].slice.call(hd.querySelectorAll('.hd-chart .hd-plate'));
    var hdTabs = [].slice.call(hd.querySelectorAll('.hd-t'));
    var hdLines = [].slice.call(hd.querySelectorAll('.hd-line'));
    var hdUp = {}, hdDown = {};
    hdPaths.forEach(function (p) {
      var a = p.getAttribute('data-a'), b = p.getAttribute('data-b');
      (hdDown[a] = hdDown[a] || []).push(b);
      (hdUp[b] = hdUp[b] || []).push(a);
    });
    var hdReach = function (w, next) {
      var seen = {}, todo = [w];
      while (todo.length) {
        (next[todo.pop()] || []).forEach(function (m) { if (!seen[m]) { seen[m] = true; todo.push(m); } });
      }
      return seen;
    };
    var hdLight = function (w) {
      var up = w ? hdReach(w, hdUp) : {}, down = w ? hdReach(w, hdDown) : {};
      if (hdChart) hdChart.classList.toggle('focus', !!w);
      hdPaths.forEach(function (p) {
        var a = p.getAttribute('data-a'), b = p.getAttribute('data-b');
        p.classList.toggle('lit', !!w && (b === w || !!up[b] || a === w || !!down[a]));
      });
      hdPlates.forEach(function (pl) {
        var n = pl.getAttribute('data-w');
        pl.classList.toggle('near', !!w && n !== w && (!!up[n] || !!down[n]));
      });
    };
    // On a touch screen the first tap on a work lights its line and the second opens it; a tap on open ground clears it.
    var hdTouch = window.matchMedia && window.matchMedia('(hover: none)').matches, hdSel = null;
    hdPlates.forEach(function (pl) {
      var w = pl.getAttribute('data-w');
      pl.addEventListener('click', function (e) {
        if (!hdTouch || hdSel === w) return;
        e.preventDefault(); hdSel = w; hdLight(w);
      });
      pl.addEventListener('mouseenter', function () { if (!hdTouch) hdLight(w); });
      pl.addEventListener('mouseleave', function () { if (!hdTouch) hdLight(null); });
      pl.addEventListener('focus', function () { hdLight(w); });
      pl.addEventListener('blur', function () { if (!hdTouch) hdLight(null); });
    });
    var hdIn = function (el, t) { return (el.getAttribute('data-t') || '').split(' ').indexOf(t) > -1; };
    var hdChoose = function (t, focus) {
      hdTabs.forEach(function (x) {
        var on = x.getAttribute('data-t') === t;
        x.setAttribute('aria-selected', on ? 'true' : 'false');
        x.tabIndex = on ? 0 : -1;
        if (on && focus) x.focus();
      });
      hdLines.forEach(function (l) { l.classList.toggle('on', l.id === 'hd-line-' + t); });
      hdPaths.forEach(function (p) { p.classList.toggle('gold', hdIn(p, t)); });
      hdPaths.forEach(function (p) { if (p.classList.contains('gold')) p.parentNode.appendChild(p); });
      hdPlates.forEach(function (pl) {
        var g = (pl.getAttribute('data-gen') || '').split(' ').filter(function (x) { return x.split(':')[0] === t; })[0];
        var n = pl.querySelector('.hd-n');
        pl.classList.toggle('gold', !!g);
        if (n) n.textContent = g ? g.split(':')[1] : '';
      });
    };
    hdTabs.forEach(function (b, i) {
      b.addEventListener('click', function () { hdChoose(b.getAttribute('data-t')); });
      b.addEventListener('keydown', function (e) {
        var k = e.key === 'ArrowRight' ? 1 : (e.key === 'ArrowLeft' ? -1 : 0);
        if (!k) return;
        e.preventDefault();
        hdChoose(hdTabs[(i + k + hdTabs.length) % hdTabs.length].getAttribute('data-t'), true);
      });
    });
    if (hdChart) hdChart.addEventListener('click', function (e) {
      if (hdTouch && !e.target.closest('.hd-plate')) { hdSel = null; hdLight(null); }
    });
    hd.classList.add('hd-js');
    // on a phone the tree's window opens on the chosen line's earliest work, and returns there when the line changes
    var hdDesk = hd.querySelector('.hd-desk');
    var hdHome = function () {
      if (!hdDesk || hdDesk.scrollWidth <= hdDesk.clientWidth + 1) return;
      var first = hdPlates.filter(function (pl) { return pl.classList.contains('gold') && pl.querySelector('.hd-n').textContent === 'I'; })[0];
      hdDesk.scrollTop = 0;
      if (first) hdDesk.scrollLeft = Math.max(0, first.offsetLeft * (parseFloat(getComputedStyle(hdChart).zoom) || 1) - hdDesk.clientWidth / 2 + 90);
    };
    hdHome();
    hdTabs.forEach(function (b) { b.addEventListener('click', function () { hdSel = null; hdLight(null); hdHome(); }); });
    var hdHash = location.hash.match(/^#tree-([a-z0-9-]+)$/);
    var hdTarget = hdHash && document.getElementById('tree-' + hdHash[1]);
    if (hdTarget) {
      hdLight(hdHash[1]);
      hdSel = hdHash[1];
      hdTarget.scrollIntoView({ block: 'center', inline: 'center' });
    }
  }
})();

// The year of American Independence a day falls in, counted as the founders counted it (the Constitution of
// September 17, 1787 is dated in the twelfth), and its ordinal in words: 251 -> two hundred and fifty-first.
function indepYear(d) { return d.getFullYear() - 1776 + ((d.getMonth() > 6 || (d.getMonth() === 6 && d.getDate() >= 4)) ? 1 : 0); }
function indepWords(n, title) {
  var ones = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve', 'thirteen',
              'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'];
  var tens = ['', '', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety'];
  var ord = { one: 'first', two: 'second', three: 'third', five: 'fifth', eight: 'eighth', nine: 'ninth', twelve: 'twelfth' };
  var words = function (k) {
    if (k < 20) return ones[k];
    if (k < 100) return tens[Math.floor(k / 10)] + (k % 10 ? '-' + ones[k % 10] : '');
    return ones[Math.floor(k / 100)] + ' hundred' + (k % 100 ? ' and ' + words(k % 100) : '');
  };
  var w = words(n), cut = Math.max(w.lastIndexOf(' '), w.lastIndexOf('-')) + 1, last = w.slice(cut);
  last = ord[last] || (/y$/.test(last) ? last.slice(0, -1) + 'ieth' : last + 'th');
  w = w.slice(0, cut) + last;
  if (!title) return w;
  return w.split(' ').map(function (p) {
    return p === 'and' ? p : p.split('-').map(function (x) { return x.charAt(0).toUpperCase() + x.slice(1); }).join('-');
  }).join(' ');
}
// The day of the month in words, as the member card writes it: 14 -> fourteenth.
function ordWord(d) {
  var O = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'eleventh', 'twelfth',
    'thirteenth', 'fourteenth', 'fifteenth', 'sixteenth', 'seventeenth', 'eighteenth', 'nineteenth', 'twentieth'];
  return d <= 20 ? O[d - 1] : (d < 30 ? 'twenty-' + O[d - 21] : (d === 30 ? 'thirtieth' : 'thirty-first'));
}

// /contact?topic=Press (or The Shop, and so on) opens the contact form with that topic chosen
(function () {
  var s = document.getElementById("c-topic");
  if (!s) return;
  var t;
  try { t = new URLSearchParams(location.search).get("topic"); } catch (e) { return; }
  if (!t) return;
  t = t.toLowerCase().replace(/^the\s+/, "");
  for (var i = 0; i < s.options.length; i++) {
    if (s.options[i].text.toLowerCase().replace(/^the\s+/, "") === t) { s.selectedIndex = i; break; }
  }
})();
