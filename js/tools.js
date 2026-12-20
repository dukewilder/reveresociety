// The Revere Society. The five tools: Lock It Down, Have Your Say, Emergencies in Force,
// Ask for the Record and Permission Slips. Each block runs only on its own page.
(function () {
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  function longDate(iso) { var p = iso.slice(0, 10).split('-'); return MONTHS[+p[1] - 1] + ' ' + (+p[2]) + ', ' + p[0]; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function getJSON(url) { return fetch(url, { cache: 'no-cache' }).then(function (r) { if (!r.ok) { throw new Error(r.status); } return r.json(); }); }
  function store(k, v) { try { if (v === undefined) { return JSON.parse(localStorage.getItem(k) || 'null'); } localStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } }
  function age(iso, bare) {
    var p = iso.split('-'), d = new Date(+p[0], +p[1] - 1, +p[2]), now = new Date();
    var m = (now.getFullYear() - d.getFullYear()) * 12 + now.getMonth() - d.getMonth() - (now.getDate() < d.getDate() ? 1 : 0);
    var y = Math.floor(m / 12);
    if (bare) { return String(Math.max(y, 0)); }
    return y >= 1 ? y + (y === 1 ? ' year' : ' years') : Math.max(m, 0) + (m === 1 ? ' month' : ' months');
  }
  function ages() { $$('[data-since]').forEach(function (el) { el.textContent = age(el.getAttribute('data-since'), el.hasAttribute('data-bare')); }); }
  var statesP = null, billsIdxP = null;
  // states.json is built at deploy; insurance.json, recognition.json and exchanges.json are refreshed every day by
  // state_watch.py on GitHub and laid over it, so the newest reading always wins
  function stateData() {
    if (statesP) { return statesP; }
    var opt = function (u) { return getJSON(u).catch(function () { return null; }); };
    return (statesP = Promise.all([getJSON('/data/states.json'), null, opt('/data/insurance.json'), opt('/data/recognition.json'), opt('/data/exchanges.json')]).then(function (r) {
      var d = r[0];
      Object.keys(d.states).forEach(function (c) {
        var s = d.states[c];
        if (r[1] && r[1].states[c]) { s.cf = r[1].states[c]; }
        if (r[2] && r[2].states[c]) { s.ins = r[2].states[c]; s.wc = s.ins.wc; }
        if (r[4]) { s.ex = r[4].states[c] || null; }
        if (r[3] && r[3].states[c]) { s.ur = r[3].states[c]; }
      });
      d.checked = { cottage: r[1] && r[1].checked, wc: r[2] && r[2].checked, ex: r[4] && r[4].checked, ur: r[3] && r[3].checked, urEdition: r[3] && r[3].edition };
      $$('[data-checked]').forEach(function (el) { var v = d.checked[el.getAttribute('data-checked')]; if (v) { el.textContent = longDate(v); } });
      return d;
    }));
  }
  function billsIndex() { return billsIdxP || (billsIdxP = getJSON('/data/bills/index.json')); }
  if ($('[data-checked]')) { stateData().catch(function () {}); }

  // ------------------------------------------------------------ the tab bar under each tool's head
  // One tab per part of the tool, so nothing sits at the foot of a long page, and one state picker for every tab. The
  // address bar keeps the tab, so a link to /have-your-say#bills opens on the bills. Without this script every part shows.
  var tabBar = $('[data-tabs]');
  var showPanel = function () {}, openTab = function () {};
  var ruleByUrl = {}, billById = {};
  if (tabBar) {
    var tabs = $$('.tt-tab', tabBar), panels = tabs.map(function (t) { return document.getElementById(t.getAttribute('aria-controls')); });
    var ttState = $('[data-tt-state]', tabBar);
    document.documentElement.classList.add('has-tabs');
    var pick = function (i, focus, push) {
      tabs.forEach(function (t, k) {
        var on = k === i;
        t.setAttribute('aria-selected', on ? 'true' : 'false');
        t.setAttribute('tabindex', on ? '0' : '-1');
        panels[k].hidden = !on;
      });
      if (ttState) { ttState.classList.toggle('tt-off', !tabs[i].hasAttribute('data-uses-state')); }
      if (focus) { tabs[i].focus(); }
      if (push && history.replaceState) { history.replaceState(null, '', '#' + panels[i].id); }
      var r = tabs[i].getBoundingClientRect(), list = tabs[i].parentNode;
      if (r.left < 0 || r.right > window.innerWidth) { list.scrollLeft += r.left - 24; }
    };
    // a tab chosen after the reader has scrolled down opens at its top, just under the bar
    var toTop = function () {
      var head = tabBar.previousElementSibling, target = window.scrollY + head.getBoundingClientRect().bottom - (parseFloat(getComputedStyle(tabBar).top) || 0);
      if (window.scrollY > target + 1) { window.scrollTo(0, target); }
    };
    tabs.forEach(function (t, i) {
      t.addEventListener('click', function (e) { e.preventDefault(); pick(i, false, true); toTop(); });
      t.addEventListener('keydown', function (e) {
        var j = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
        if (j === undefined) { return; }
        e.preventDefault(); pick((j + tabs.length) % tabs.length, true, true);
      });
    });
    openTab = function (id) {
      var i = panels.indexOf(document.getElementById(id));
      if (i >= 0) { pick(i, false, true); toTop(); }
    };
    showPanel = function (el) {
      var p = el && el.closest('.tab-panel'), i = panels.indexOf(p);
      if (i >= 0 && p.hidden) { pick(i, false, false); }
    };
    var fromHash = function () {
      var id = decodeURIComponent(location.hash.slice(1)), el = id && document.getElementById(id);
      var i = el ? panels.indexOf(el.closest('.tab-panel')) : -1;
      pick(i >= 0 ? i : 0, false, false);
      if (el && panels.indexOf(el) < 0) { setTimeout(function () { el.scrollIntoView(); }, 0); }
    };
    // when the tabs and the state picker don't fit on one line, the picker drops its label, then takes a line of its own
    var fit = function () {
      if (!ttState) { return; }
      var inner = tabBar.firstElementChild, list = $('.tt-list', tabBar);
      tabBar.classList.remove('tt-tight', 'tt-terse', 'tt-stack');
      if (window.innerWidth <= 860) { return; }
      var over = function () { return list.scrollWidth > list.clientWidth + 1; };
      ['tt-terse', 'tt-tight', 'tt-stack'].forEach(function (c) { if (over()) { tabBar.classList.add(c); } });
    };
    fit();
    window.addEventListener('resize', fit);
    if (document.fonts && document.fonts.ready) { document.fonts.ready.then(fit); }
    fromHash();
    window.addEventListener('hashchange', fromHash);
    $$('[data-tab-go]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        e.preventDefault();
        var i = panels.indexOf(document.getElementById(a.getAttribute('data-tab-go')));
        if (i >= 0) { pick(i, false, true); toTop(); tabs[i].focus({ preventScroll: true }); }
      });
    });
  }
  // a band's state picker is its own, or else the one in the tab bar
  var pickFor = function (scope) { return $('[data-area="state"]:not([type="hidden"])', scope) || $('[data-tool-state]'); };

  // ------------------------------------------------------------ Lock It Down
  var boxes = $$('[data-step]');
  if (boxes.length) {
    var saved = store('revere-lock') || {};
    var bar = $('[data-progress]');
    var update = function () {
      var n = 0;
      boxes.forEach(function (b) { if (b.checked) { n++; } b.closest('.lstep').classList.toggle('is-done', b.checked); });
      $('[data-done]').textContent = n;
    };
    boxes.forEach(function (b) {
      b.checked = !!saved[b.getAttribute('data-step')];
      b.addEventListener('change', function () { saved[b.getAttribute('data-step')] = b.checked; store('revere-lock', saved); update(); if (b.checked && window.rsCount) { rsCount('lock-step', { step: b.getAttribute('data-step') }); } });
    });
    if (bar) { bar.hidden = false; }
    $('[data-reset]').addEventListener('click', function () { saved = {}; store('revere-lock', saved); boxes.forEach(function (b) { b.checked = false; }); update(); });
    update();
  }

  // ------------------------------------------------------------ Have Your Say
  var clist = $('[data-clist]');
  if (clist) {
    var all = [], shown = 20, q = $('#c-q'), sig = $('#c-sig'), more = $('[data-more]');
    var FRD = 'https://www.federalregister.gov/documents/search?conditions%5Bdocket_id%5D=';
    var docketLinks = function (r) {
      if (!r.d) { return ''; }
      var d = encodeURIComponent(r.d);
      return '<a class="c-link" href="' + FRD + d + '" target="_blank" rel="noopener">Follow this rule</a>';
    };
    var closedAll = [], closedList = $('[data-closed]');
    var closedRow = function (r) {
      var status = r.f ? '<a href="' + esc(r.f.url) + '" target="_blank" rel="noopener">Final rule published ' + longDate(r.f.date) + '</a>' : 'Awaiting the final rule';
      return '<li class="closed-row"><p class="c-close">Closed ' + longDate(r.c) + '</p>' +
        '<p class="closed-t"><a href="' + esc(r.u) + '" target="_blank" rel="noopener">' + esc(r.t) + '</a></p>' +
        '<p class="c-meta">' + esc(r.a) + (r.n ? '. ' + r.n.toLocaleString() + (r.n === 1 ? ' comment.' : ' comments.') : '.') + '</p>' +
        '<p class="closed-s">' + status + docketLinks(r) + '</p></li>';
    };
    var renderClosed = function (term) {
      if (!closedList || !closedAll.length) { return; }
      var cl = closedAll.filter(function (r) { return !term || (r.t + ' ' + r.a).toLowerCase().indexOf(term) >= 0; });
      closedList.innerHTML = cl.map(closedRow).join('') || '<li class="closed-row empty-row"><p>No closed rules match.</p></li>';
    };
    var alertBox = $('[data-alert]');
    var alerts = function (term) {
      if (!alertBox) { return; }
      alertBox.hidden = !term;
      if (!term) { return; }
      var q = 'conditions%5Bterm%5D=' + encodeURIComponent(term) + '&conditions%5Btype%5D%5B%5D=PRORULE';
      $('[data-alert-term]').textContent = '\u201C' + term + '\u201D';
      $('[data-alert-email]').href = 'https://www.federalregister.gov/documents/search?' + q;
      $('[data-alert-rss]').href = 'https://www.federalregister.gov/api/v1/documents.rss?' + q;
    };
    var row = function (r) {
      var act = '<button type="button" class="btn btn-ghost btn-sm" data-write="' + esc(r.u) + '">Comment</button>';
      return '<li class="crow"><p class="c-close">Closes ' + longDate(r.c) + '</p>' +
        '<h3><a href="' + esc(r.u) + '" target="_blank" rel="noopener">' + esc(r.t) + '</a></h3>' +
        '<p class="c-meta">' + esc(r.a) + (r.n ? '. ' + r.n.toLocaleString() + (r.n === 1 ? ' comment.' : ' comments.') : '.') + ' ' + (r.s ? '<span class="tag-sig">Significant</span>' : '') + '</p>' +
        (r.x ? '<details><summary>What it does</summary><p>' + esc(r.x) + '</p></details>' : '') +
        '<p class="c-act">' + act + docketLinks(r) + '</p></li>';
    };
    var render = function () {
      var term = (q.value || '').trim().toLowerCase();
      var list = all.filter(function (r) {
        return (!sig.checked || r.s) && (!term || (r.t + ' ' + r.a + ' ' + r.x).toLowerCase().indexOf(term) >= 0);
      });
      clist.innerHTML = list.slice(0, shown).map(row).join('') || '<li class="crow empty-row"><p>No open rules match.</p></li>';
      $('[data-listcount]').textContent = term ? list.length + (list.length === 1 ? ' rule matches.' : ' rules match.')
        : sig.checked ? list.length + ' rated significant, of ' + all.length + ' open for comment.' : all.length + ' rules open for comment.';
      more.hidden = list.length <= shown;
      alerts((q.value || '').trim());
      renderClosed(term);
    };
    getJSON('/data/comments.json').then(function (d) {
      var now; try { now = new Date().toLocaleDateString('en-CA', { timeZone: 'America/New_York' }); } catch (e) { now = new Date().toISOString().slice(0, 10); }
      all = d.rules.filter(function (r) { return r.c >= now; });
      all.forEach(function (r) { ruleByUrl[r.u] = r; });
      $('[data-updated]').textContent = longDate(d.updated);
      $('[data-filters]').hidden = false;
      render();
    }).catch(function () { $('[data-filters]').hidden = true; });
    getJSON('/data/closed.json').then(function (d) { closedAll = d.rules || []; renderClosed((q.value || '').trim().toLowerCase()); }).catch(function () {});
    getJSON('/data/counts.json').then(function (c) {
      ['laws', 'rules', 'significant'].forEach(function (k) { $$('[data-count="' + k + '"]').forEach(function (el) { if (c[k]) { el.textContent = c[k].toLocaleString(); } }); });
    }).catch(function () {});
    q.addEventListener('input', function () { shown = 20; render(); });
    sig.addEventListener('change', function () { shown = 20; render(); });
    more.addEventListener('click', function () { shown += 20; render(); });
  }

  // ------------------------------------------------------------ Emergencies in Force
  var ledger = $('[data-ledger]');
  if (ledger) {
    var PRES = [['1977-01-20', 'Jimmy Carter', '1977–1981'], ['1981-01-20', 'Ronald Reagan', '1981–1989'], ['1989-01-20', 'George H. W. Bush', '1989–1993'],
      ['1993-01-20', 'Bill Clinton', '1993–2001'], ['2001-01-20', 'George W. Bush', '2001–2009'], ['2009-01-20', 'Barack Obama', '2009–2017'],
      ['2017-01-20', 'Donald Trump', '2017–2021'], ['2021-01-20', 'Joe Biden', '2021–2025'], ['2025-01-20', 'Donald Trump', 'Since 2025']];
    var KIND = { renewed: 'Renewed', declared: 'Declared', ended: 'Ended' };
    var FRS = 'https://www.federalregister.gov/documents/search?conditions%5Bterm%5D=', CGS = 'https://www.congress.gov/search?q=';
    var powers = function (P, order) {
      var p = P && P[order]; if (!p) { return ''; }
      var n = p.cites;
      var cite = n == null ? 'Count unavailable' : n + (n === 1 ? ' document cites' : ' documents cite') + ' it in the past year';
      var votes = (p.votes || []).map(function (v) {
        return '<li><a href="' + esc(v.url) + '" target="_blank" rel="noopener">' + esc(v.bill) + '</a>, ' + longDate(v.date) + '. ' + esc(v.result) + '.</li>';
      }).join('');
      var cq = encodeURIComponent(JSON.stringify({ source: 'legislation', search: '"' + p.term + '" national emergency' }));
      return '<details class="e-more"><summary>Powers and record</summary><dl class="e-dl">' +
        '<dt>Laws it invokes</dt><dd><p>' + esc(p.acts.join('; ')) + '</p></dd>' +
        '<dt>What it does</dt><dd><p>' + esc(p.effect) + '</p></dd>' +
        '<dt>In the Federal Register</dt><dd><p>' + cite + '. <a href="' + FRS + encodeURIComponent('"' + p.term + '"').replace(/%20/g, '+') + '" target="_blank" rel="noopener">See them</a></p></dd>' +
        '<dt>In Congress</dt><dd>' + (votes ? '<ul class="e-votes">' + votes + '</ul>' : '<p>No vote on ending it in the 119th Congress.</p>') +
        '<p><a href="' + CGS + cq + '" target="_blank" rel="noopener">Search resolutions on Congress.gov</a></p></dd>' +
        (p.court ? '<dt>Courts</dt><dd><p>' + esc(p.court.text) + ' <a href="' + esc(p.court.url) + '" target="_blank" rel="noopener">Read the opinion</a></p></dd>' : '') +
        '</dl></details>';
    };
    Promise.all([getJSON('/data/emergencies.json'), getJSON('/data/emergency_powers.json').catch(function () { return {}; })]).then(function (res) {
      var d = res[0], P = res[1].powers;
      var open = {}; $$('.e-more[open]', ledger).forEach(function (x) { open[x.closest('.erow').id] = 1; });
      var openG = $$('details.lgroup', ledger).map(function (g) { return g.open; });
      var groups = [];
      d.emergencies.forEach(function (e) {
        var t = PRES.filter(function (p) { return e.declared >= p[0]; }).pop();
        if (!groups.length || groups[groups.length - 1].start !== t[0]) { groups.push({ start: t[0], name: t[1], years: t[2], rows: [] }); }
        groups[groups.length - 1].rows.push(e);
      });
      // each president's orders fold under his name, and the latest opens; a group the reader opened stays open
      ledger.innerHTML = groups.map(function (g, gi) {
        var isOpen = openG.length === groups.length ? openG[gi] : gi === groups.length - 1;
        return '<details class="lgroup"' + (isOpen ? ' open' : '') + '><summary class="lgroup-head"><div><p class="kicker">' + g.years + '</p><h3>' + g.name + '</h3></div>' +
          '<p class="count">' + g.rows.length + ' in force</p></summary><ol class="erows">' + g.rows.map(function (e) {
            var p = e.declared.split('-');
            var renew = e.renewed ? 'Renewed <time datetime="' + e.renewed + '">' + longDate(e.renewed) + '</time>'
                                  : 'First renewal due ' + longDate((+p[0] + 1) + '-' + p[1] + '-' + p[2]);
            var rid = e.order.toLowerCase().replace('e.o. ', 'eo-').replace('proclamation ', 'proclamation-');
            return '<li class="erow" id="' + rid + '"><p class="e-date"><time datetime="' + e.declared + '">' + longDate(e.declared) + '</time></p>' +
              '<p class="e-main"><a class="e-title" href="' + esc(e.link) + '" target="_blank" rel="noopener">' + esc(e.title) + '</a>' +
              '<span class="e-order">' + esc(e.order) + '</span></p><p class="e-renew"><span>In force <span data-since="' + e.declared + '"></span></span><span>' + renew + '</span></p>' + powers(P, e.order) + '</li>';
          }).join('') + '</ol></details>';
      }).join('');
      var hashRow = location.hash && document.getElementById(location.hash.slice(1));
      if (hashRow && ledger.contains(hashRow)) { hashRow.closest('details').open = true; showPanel(hashRow); hashRow.scrollIntoView(); }
      Object.keys(open).forEach(function (id) { var r = document.getElementById(id); var m = r && $('.e-more', r); if (m) { m.open = true; } });
      var set = function (k, v) { var el = $('[data-em="' + k + '"]'); if (el) { el.textContent = v; } };
      set('count', d.emergencies.length);
      set('total', d.declared_total);
      set('checked', longDate(d.checked));
      var oldest = $('[data-em="oldest"]'); if (oldest && d.emergencies[0]) { oldest.setAttribute('data-since', d.emergencies[0].declared); }
      var latest = $('[data-latest]');
      if (latest && d.latest) {
        latest.innerHTML = d.latest.slice(0, 4).map(function (x) {
          var t = x.title.replace(/^Continuation of the National Emergency (With Respect to|Concerning) /, ''); t = t.charAt(0).toUpperCase() + t.slice(1);
          return '<li><span class="l-date">' + longDate(x.date) + '</span><span class="l-kind">' + (KIND[x.kind] || '') + '</span><a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(t) + '</a></li>';
        }).join('');
      }
      ages();
    }).catch(function () {});
  }

  // ------------------------------------------------------------ Ask for the Record
  // A new request, a reminder once the deadline passes, or an appeal of a denial. Each state's deadline and where a
  // refusal goes come from /data/states.json; the letter counts the days and offers the due date as a calendar file.
  var builder = $('[data-builder]');
  if (builder) {
    var rec = JSON.parse($('#records-data').textContent);
    var states = {}; rec.states.forEach(function (s) { states[s[0]] = { name: s[1], law: s[2], cite: s[3], residents: s[4] }; });
    var routes = {};
    var FED = { d: 'twenty working days', cite: '5 U.S.C. § 552(a)(6)(A)(i)', n: 20, u: 'b' };
    var f = function (id) { return $('#' + id); };
    var letterEl = $('[data-letter]'), warn = $('[data-warn]'), where = $('[data-where]'), mail = $('[data-mail]'), text = '';
    var dueBox = $('[data-due]'), dueText = $('[data-due-text]'), dueDate = null;
    var radio = function (n) { return $('input[name="' + n + '"]:checked').value; };
    var fmt = function (d) { return MONTHS[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); };
    var addDays = function (d, n, unit) {
      var x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
      while (n > 0) { x.setDate(x.getDate() + 1); if (unit !== 'b' || (x.getDay() !== 0 && x.getDay() !== 6)) { n--; } }
      return x;
    };
    // a letter counted by its kind, level and state, never its words
    var recCount = function (how) {
      if (!window.rsCount) { return; }
      var fed = radio('level') === 'federal', sel = $('[data-state-row] select');
      rsCount('records-letter', { kind: radio('kind'), level: fed ? 'federal' : 'state', state: fed || !sel ? '' : sel.value, how: how });
    };
    var sentDate = function () { var v = f('b-sent').value; if (!/^\d{4}-\d{2}-\d{2}$/.test(v)) { return null; } var p = v.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); };
    var build = function () {
      var fed = radio('level') === 'federal', kind = radio('kind');
      $('[data-state-row]').hidden = fed;
      $('[data-waiver]').hidden = !fed || kind !== 'new';
      $('[data-sent-row]').hidden = kind === 'new';
      f('b-fee').closest('div').hidden = kind !== 'new';
      $('[data-what-label]').textContent = kind === 'new' ? 'Records you want' : 'Records you asked for';
      $('[data-examples]').hidden = kind !== 'new';
      var code = f('b-state').value, st = states[code], r = routes[code];
      var dl = fed ? FED : (r && r[0] ? { d: r[0], cite: r[1], n: r[2], u: r[3] } : null);
      var law = fed ? rec.federal.law + ', ' + rec.federal.cite : (st ? st.law + ' (' + st.cite + ')' : '[your state’s public records law]');
      var agency = f('b-agency').value.trim() || '[Agency]';
      var what = f('b-what').value.trim() || '[The records you want]';
      var sign = '\n\nThank you,\n' + (f('b-name').value.trim() || '[Your name]') + '\n' + (f('b-contact').value.trim() || '[Your email or mailing address]');
      var today = new Date(), sent = sentDate(), sentS = sent ? fmt(sent) : '[the date you sent it]';
      var asked = 'On ' + sentS + ', I asked ' + agency + ' for copies of the following records under the ' + law + ':\n\n' + what + '\n\n';
      var subject = 'Public records request';
      dueDate = null; warn.hidden = true; warn.textContent = '';
      if (kind === 'new') {
        var fee = f('b-fee').value.replace(/[^0-9.]/g, '');
        var feeLine = fee ? 'more than $' + fee + ' in fees' : 'any fees';
        var feeP = (fed && f('b-waive').checked)
          ? 'I ask that you waive all fees. These records concern the operations of the government, releasing them is likely to contribute significantly to public understanding of those operations, and I do not seek them for commercial use. If you deny the waiver, please tell me before charging ' + feeLine + '.'
          : 'Please tell me before charging ' + feeLine + '.';
        text = fmt(today) + '\n\n' + (fed ? 'FOIA Officer' : 'Public Records Officer') + '\n' + agency + '\n\n' +
          'Under the ' + law + ', I request copies of the following records:\n\n' + what + '\n\n' +
          'Please send them electronically, by email if possible.\n\n' + feeP + '\n\n' +
          'If you withhold any part of these records, please release the rest and cite the exemption that applies to each part you withhold.\n\n' +
          (dl ? 'The law requires a response within ' + dl.d + ' (' + dl.cite + ').' : 'Please respond as promptly as the law requires.') + sign;
        if (dl) { dueDate = addDays(today, dl.n, dl.u); }
      } else if (kind === 'late') {
        subject = 'Overdue public records request';
        var due = dl && sent ? addDays(sent, dl.n, dl.u) : null;
        text = fmt(today) + '\n\n' + (fed ? 'FOIA Officer' : 'Public Records Officer') + '\n' + agency + '\n\n' + asked +
          (dl ? 'The law required a response within ' + dl.d + ' (' + dl.cite + ')' + (due ? ', and that time ran out on ' + fmt(due) + '.' : '.') : 'I have not received the records or a response.') + '\n\n' +
          (fed ? 'Please give me the tracking number for this request and the date you expect to complete it, as the Act requires (5 U.S.C. § 552(a)(7)(B)). If I do not hear from you, I may treat the request as denied and take it to court, as the Act allows (5 U.S.C. § 552(a)(6)(C)(i)).'
               : 'Please tell me in writing when the records will be released. If you are withholding any part of them, cite the exemption that applies to each part and release the rest.' +
                 (r && r[4] ? ' If I do not hear from you, I will treat your silence as a denial and appeal it.' : '')) + sign;
        if (due && due > today) { warn.hidden = false; warn.textContent = 'The deadline hasn’t passed yet. It falls on ' + fmt(due) + '.'; }
      } else {
        subject = fed ? 'Freedom of Information Act appeal' : 'Appeal of a public records denial';
        text = fmt(today) + '\n\n' + (fed ? 'FOIA Appeals Officer' : 'Head of the agency') + '\n' + agency + '\n\nRe: ' + subject + '\n\n' + asked +
          'The agency denied all or part of the request, and I appeal that decision.\n\n' +
          (fed ? 'The Act requires the agency to release any reasonably segregable part of a record once the exempt portions are deleted (5 U.S.C. § 552(b)), and to decide this appeal within twenty working days (5 U.S.C. § 552(a)(6)(A)(ii)). '
               : '') +
          'Please release the records, or explain in writing which exemption covers each part you withhold and why, and release every part no exemption reaches.' + sign;
      }
      letterEl.textContent = text;
      mail.href = 'mailto:?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(text);
      if (!fed && st && st.residents && kind === 'new') {
        warn.hidden = false;
        warn.textContent = st.name + '’s law guarantees access only to its own residents. Agencies there may still answer you; if they won’t, a resident can file for you.';
      }
      dueBox.hidden = !dueDate;
      if (dueDate) {
        dueText.textContent = 'If the agency gets your letter today, the law gives it until ' + fmt(dueDate) + ' to answer' +
          (dl.u === 'b' ? ', counting weekdays only. A holiday in between adds a day.' : '.');
      }
      var slug = st ? st.name.toLowerCase().replace(/ /g, '-') : '';
      var guide = st ? ' <a href="https://www.rcfp.org/open-government-guide/' + slug + '/" target="_blank" rel="noopener">The Reporters Committee’s ' + st.name + ' guide</a> has the law in full.' : '';
      if (kind === 'appeal') {
        where.innerHTML = fed ? 'File the appeal within ninety days of the denial, unless the denial letter gives you longer, and put “FOIA Appeal” in the subject line. The <a href="https://www.archives.gov/ogis" target="_blank" rel="noopener">Office of Government Information Services</a> mediates disputes while you wait.'
          : (r ? esc(r[5]) + ' Where the law names no other office, send the letter to the head of the agency.' : 'Choose a state to see where its law sends an appeal.') + guide;
      } else if (kind === 'late') {
        where.innerHTML = fed ? 'Send it to the same FOIA office, with the tracking number if you have one.' : 'Send it to the same records officer or clerk.' + guide;
      } else if (fed) {
        where.innerHTML = 'Send it to the agency’s FOIA office. Most take requests online; find yours at <a href="https://www.foia.gov/agency-search.html" target="_blank" rel="noopener">FOIA.gov</a>.';
      } else {
        where.innerHTML = 'Send it to the agency’s records officer or clerk. Most post a records email or online portal on their website.' +
          (st && !(r && r[0]) ? ' ' + esc(st.name) + '’s law sets no fixed number of days for an answer.' : '') + guide;
      }
    };
    $$('input, select, textarea', builder).forEach(function (el) { el.addEventListener('input', build); el.addEventListener('change', build); });
    $$('[data-example]').forEach(function (b) {
      b.addEventListener('click', function () {
        var t = b.getAttribute('data-example'), ag = f('b-agency').value.trim();
        if (ag) { t = t.replace(/\[agency\]/g, ag); }
        f('b-what').value = t; f('b-what').focus(); build();
      });
    });
    $('[data-copy]').addEventListener('click', function (e) {
      var btn = e.currentTarget;
      recCount('copy');
      var done = function () { btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = 'Copy the letter'; }, 2000); };
      if (navigator.clipboard) { navigator.clipboard.writeText(text).then(done, function () {}); }
      else { var r = document.createRange(); r.selectNodeContents(letterEl); var s = getSelection(); s.removeAllRanges(); s.addRange(r); document.execCommand('copy'); done(); }
    });
    $$('[data-kind-go]').forEach(function (b) {
      b.addEventListener('click', function () {
        var r = $('input[name="kind"][value="' + b.getAttribute('data-kind-go') + '"]'); r.checked = true; build();
        showPanel(builder);
        builder.closest('.tool-form').scrollIntoView({ behavior: 'smooth', block: 'start' });
        setTimeout(function () { f('b-sent').focus({ preventScroll: true }); }, 500);
      });
    });
    mail.addEventListener('click', function () { recCount('email'); });
    $('[data-ics]').addEventListener('click', function () {
      if (!dueDate) { return; }
      if (window.rsCount) { rsCount('records-calendar'); }
      var ymd = function (d) { return d.getFullYear() + ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2); };
      var next = new Date(dueDate.getFullYear(), dueDate.getMonth(), dueDate.getDate() + 1);
      var agency = (f('b-agency').value.trim() || 'the agency').replace(/[,;\\]/g, ' ');
      var ics = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//The Revere Society//Ask for the Record//EN', 'BEGIN:VEVENT',
        'UID:' + Date.now() + '@reveresociety.org', 'DTSTAMP:' + new Date().toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z',
        'DTSTART;VALUE=DATE:' + ymd(dueDate), 'DTEND;VALUE=DATE:' + ymd(next),
        'SUMMARY:Records request due from ' + agency,
        'DESCRIPTION:The law gives ' + agency + ' until today to answer your public records request. If it hasn’t\\, write the reminder at reveresociety.org/ask-for-the-record.',
        'END:VEVENT', 'END:VCALENDAR'].join('\r\n');
      var link = document.createElement('a');
      link.href = URL.createObjectURL(new Blob([ics], { type: 'text/calendar' }));
      link.download = 'records-request-deadline.ics';
      document.body.appendChild(link); link.click(); link.remove();
    });
    stateData().then(function (d) { Object.keys(d.states).forEach(function (c) { routes[c] = d.states[c].rec; }); build(); }).catch(function () {});
    build();
  }

  // ------------------------------------------------------------ Permission Slips
  var finder = $('[data-finder]');
  if (finder) {
    // the License Finder needs the state chosen in the tab bar
    finder.addEventListener('submit', function (e) {
      if (!$('#p-state').value) { e.preventDefault(); var t = $('#t-state'); t.focus(); t.classList.add('tt-need'); setTimeout(function () { t.classList.remove('tt-need'); }, 1600); return; }
      if (window.rsCount) { rsCount('license-search', { state: $('#p-state').value }); }
    });
    $$('[data-job]').forEach(function (b) {
      b.addEventListener('click', function () { $('#p-job').value = b.getAttribute('data-job'); if (!$('#p-state').value) { $('#t-state').focus(); } });
    });
  }

  // ------------------------------------------------------------ your state, on every tool
  // One city and state, kept on this device under revere-area, fills in every state picker and city field on the site,
  // Take a Seat's included. Nothing here leaves the device except in a link the reader opens.
  var ord = function (n) { var v = n % 100; return n + ((v > 10 && v < 14) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th')); };
  var money = function (n) { return '$' + Number(n).toLocaleString('en-US'); };
  var link = function (u, t) { return '<a href="' + esc(u) + '" target="_blank" rel="noopener">' + esc(t) + '</a>'; };
  var table = function (rows, small) {
    return '<table class="ins-table' + (small ? ' ins-table-sm' : '') + '"><tbody>' + rows.map(function (r) { return '<tr><th scope="row">' + r[0] + '</th><td>' + r[1] + '</td></tr>'; }).join('') + '</tbody></table>';
  };
  var isoToday = function () { var d = new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); };
  var JOB_ALIAS = { 'child care': 'Child Care Home, Family', 'daycare': 'Child Care Home, Family', 'day care': 'Child Care Home, Family', 'emt': 'Emergency Medical Technician',
    'security guard': 'Security Guard, Unarmed', 'landscaper': 'Landscape Contractor (Residential)', 'landscaping': 'Landscape Contractor (Residential)',
    'truck driver': 'Truck Driver, Tractor-Trailer', 'pest control': 'Pest Control Applicator', 'hvac': 'HVAC Contractor (Residential)', 'nail technician': 'Manicurist',
    'nail tech': 'Manicurist', 'esthetician': 'Skin Care Specialist', 'tree trimmer': 'Tree Trimmer', 'locksmith': 'Locksmith', 'bartender': 'Bartender' };
  var findJob = function (jobs, q) {
    q = (q || '').toLowerCase().trim(); if (q.length < 3) { return null; }
    var name = JOB_ALIAS[q] || null, hit = null;
    jobs.forEach(function (j) { if (name ? j[0] === name : j[0].toLowerCase() === q) { hit = j; } });
    if (hit) { return hit; }
    var m = jobs.filter(function (j) { return j[0].toLowerCase().indexOf(q) === 0; });
    return m.length === 1 ? m[0] : null;
  };
  // a row of large figures, the same on every tab: [[figure, label], ...]
  var tally = function (figs) {
    return figs.map(function (f) { return '<div><p class="tally-n">' + f[0] + '</p><p class="kicker">' + f[1] + '</p></div>'; }).join('');
  };
  var NO_FAULT = { FL: 1, HI: 1, KS: 1, MA: 1, MI: 1, MN: 1, NY: 1, ND: 1, UT: 1, KY: 2, NJ: 2, PA: 2 };
  var CARD = {
    regline: function (s) {
      return esc(s.n) + '’s agencies publish their proposed rules in the ' + esc(s.reg[0]) + '. Each notice names who takes comments, how to send them, and the last day.';
    },
    reglink: function (s) { return link(s.reg[1], 'Open the ' + s.reg[0]); },
    lic: function (s) {
      var l = s.lic;
      return tally([[l[0] + '<span class="tally-of"> of 102</span>', 'Jobs it licenses'], [money(l[1]), 'Average fees'], [l[2].toLocaleString(), 'Days of training']]);
    },
    licline: function (s) {
      var t = { Gold: ' honors a license in good standing from any other state, for newcomers and residents alike.',
        Silver: ' honors a license in good standing from any other state once you live there.',
        Bronze: ' honors a license from another state only when that state’s requirements are substantially similar to its own.' }[s.ur];
      return 'The Institute for Justice studied 102 lower-income jobs, from barber to locksmith, and ranks ' + esc(s.n) + ' ' + ord(s.lic[3]) + ' of 51 for how heavily it licenses them, where 1st is the worst. ' +
        'If you move there with a license, ' + esc(s.n) + (t || ' has no law that honors it. A license from elsewhere counts only under an interstate compact or a licensing board’s own rules.');
    },
    // ---- Insurance, from insurance.json and exchanges.json, both refreshed on GitHub
    ins: function (s) {
      var a = s.ins.auto, figs = [];
      if (a.bi) { figs.push([money(a.bi[0]), 'Injuries to one person'], [money(a.bi[1]), 'All injuries in one crash']); }
      figs.push([money(a.pd), 'Damage to property']);
      if (!a.bi) { a.req.forEach(function (x) { var m = x.match(/^(.*?) (?:of|with) .*?(\$[\d,]+)/); if (m && figs.length < 3) { figs.push([m[2], m[1]]); } }); }
      return tally(figs);
    },
    insline: function (s, c) {
      var a = s.ins.auto, out = [], low = function (x) { return x.charAt(0).toLowerCase() + x.slice(1); };
      var and = function (xs) { xs = xs.map(low); return xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + (xs.length > 2 ? ',' : '') + ' and ' + xs[xs.length - 1]; };
      if (NO_FAULT[c]) { out.push(s.n + ' is a no-fault state, so after a crash your own policy pays your medical bills first, whoever caused it' + (NO_FAULT[c] === 2 ? ', unless you choose to keep the full right to sue.' : '.')); }
      if (a.req.length) { out.push('Every policy must also carry ' + and(a.req) + '.'); }
      if (a.unless.length) { out.push('Every policy includes ' + and(a.unless) + ' unless you turn it down in writing.'); }
      if (a.note) { out.push(a.note); }
      return esc(out.join(' '));
    },
    health: function (s) {
      var ex = s.ex && s.ex.own ? s.ex : null;
      return esc(s.ins.health) + ' Buy your own coverage ' + (ex ? 'through ' + esc(ex.name) + ', ' + esc(s.n) + '’s own marketplace,' : 'on HealthCare.gov') +
        ' during open enrollment each fall, or within 60 days of losing other coverage, marrying, having a child, or moving.';
    },
    healthgo: function (s) { var ex = s.ex && s.ex.own ? s.ex : null; return ex ? link(ex.url, ex.name) : link('https://www.healthcare.gov/', 'HealthCare.gov'); },
    hire: function (s) {
      return 'In ' + esc(s.n) + ', workers’ compensation is ' + esc(s.ins.wc.charAt(0).toLowerCase() + s.ins.wc.slice(1)) + (s.ins.fund ? ' Only the state fund sells it.' : '') + (s.ins.tdi ? ' ' + esc(s.ins.tdi) : '');
    },
    doi: function (s) { return 'The ' + esc(s.n) + ' insurance department takes complaints against insurers and agents and checks whether an agent is licensed.'; },
    doigo: function (s) { return link(s.ins.doi, 'The insurance department'); }
  };
  var jobCard = function (jobs) {
    var el = $('[data-st="job"]'), inp = $('#p-job'); if (!el || !inp) { return; }
    var j = findJob(jobs, inp.value);
    if (!j || !j[1]) { el.innerHTML = ''; return; }
    var cost = j[3] ? money(j[2]) + ' in fees and ' + j[3].toLocaleString() + ' days of training and experience' : money(j[2]) + ' in fees, with no training required';
    el.innerHTML = '<p class="ins-sub">' + esc(j[0]) + '</p><p>' + (j[1] === 51 ? 'Every state and D.C. license this work. The license costs ' + cost + ' on average.'
      : j[1] + ' states license this work, counting D.C., and ' + (51 - j[1]) + ' let people do it without one. Where it is licensed, it costs ' + cost + ' on average.') + '</p>';
  };
  $$('[data-area-scope]').forEach(function (scope) {
    var pick = pickFor(scope);
    if (!pick || !$('[data-st]', scope)) { return; }
    var render = function () {
      Promise.all([stateData()]).then(function (r) {
        var d = r[0], c = pick.value, s = d.states[c];
        $$('[data-st]', scope).forEach(function (el) {
          var k = el.getAttribute('data-st');
          if (k === 'job') { jobCard(d.jobs); return; }
          if (s && CARD[k]) { el.innerHTML = CARD[k](s, c, r[1]); if (el.classList.contains('tally')) { el.setAttribute('data-n', el.children.length); } }
        });
      }).catch(function () {});
    };
    pick.addEventListener('change', render);
    var pj = $('#p-job');
    if (pj && $('[data-st="job"]', scope)) {
      pj.addEventListener('input', render);
      $$('[data-job]').forEach(function (b) { b.addEventListener('click', render); });
    }
  });

  // ------------------------------------------------------------ your legislature, from /data/bills/XX.json
  // The tab opens on figures for the chosen state (the session, the bills that moved this month, the laws about to take
  // effect), then the bills themselves, newest action first, each with Testify while testimony can still count.
  var billBox = $('[data-bills]');
  if (billBox) {
    var bScope = billBox.closest('[data-area-scope]'), bPick = pickFor(bScope), bQ = $('[data-bills-q]'), bCount = $('[data-bills-count]');
    var bMore = $('[data-bills-more]'), bWrap = bMore.parentNode, bAll = [], bShown = 10, bState = '', bOpen = false;
    var bTally = $('[data-st="session"]', bScope), bLine = $('[data-st="sessionline"]', bScope);
    var caps = function (t) { var letters = t.replace(/[^A-Za-z]/g, ''); return letters && letters === letters.toUpperCase() ? t.charAt(0) + t.slice(1).toLowerCase() : t; };
    var days = function (a, b) { return Math.round((new Date(b + 'T12:00:00') - new Date(a + 'T12:00:00')) / 864e5); };
    var addDays = function (iso, n) { var d = new Date(iso + 'T12:00:00'); d.setDate(d.getDate() + n); return d.toISOString().slice(0, 10); };
    // Texas and a few others tag subjects with index codes and dashes: "Courts--Judges (I0140)" reads as Courts, judges
    var subjects = function (xs) {
      var seen = {};
      return xs.map(function (x) { x = x.replace(/\s*\([A-Z]?\d+\)/g, '').replace(/--/g, ', ').trim().toLowerCase(); return x.charAt(0).toUpperCase() + x.slice(1); })
        .filter(function (x) { var k = x.toLowerCase(); if (seen[k]) { return false; } seen[k] = 1; return true; }).slice(0, 3).join('. ');
    };
    var DONE = /signed|effective|chapter|became law|enacted|veto|died|dead|failed|withdrawn|filed with secretary of state|act no\.|public act|session law/i;
    var lastEnd = '';
    var bRender = function () {
      var term = (bQ.value || '').trim().toLowerCase(), t = isoToday();
      var list = bAll.filter(function (b) { return !term || (b[0] + ' ' + b[1] + ' ' + b[3] + ' ' + b[5].join(' ')).toLowerCase().indexOf(term) >= 0; });
      billBox.innerHTML = list.slice(0, bShown).map(function (b) {
        billById[b[0]] = b;
        var future = b[2] > t, done = future || DONE.test(b[3]);
        // testimony counts while the legislature can still act: in session, or filed for the coming one
        var live = !done && (bOpen || !lastEnd || b[2] > lastEnd);
        var when = future ? 'Takes effect ' + longDate(b[2]) : longDate(b[2]) + '. ' + esc(b[3]);
        return '<li class="crow"><p class="c-close">' + when + (done && !future ? '' : '') + '</p>' +
          '<h3><a href="' + esc(b[6]) + '" target="_blank" rel="noopener"><span class="bl-id">' + esc(b[0]) + '</span> ' + esc(caps(b[1])) + '</a></h3>' +
          (b[5].length ? '<p class="c-meta">' + esc(subjects(b[5])) + '</p>' : '') +
          (live ? '<p class="c-act"><button type="button" class="btn btn-ghost btn-sm" data-write-bill="' + esc(b[0]) + '">Testify</button></p>' : '') + '</li>';
      }).join('');
      bCount.textContent = term ? list.length + (list.length === 1 ? ' bill matches.' : ' bills match.')
        : bAll.length ? bAll.length + ' bills, newest action first.' : '';
      bWrap.hidden = list.length <= bShown;
    };
    var bHead = function (c, idx, d) {
      var name = bPick.options[bPick.selectedIndex].text, t = isoToday();
      var body = c === 'DC' ? 'The D.C. Council' : 'The ' + name + ' legislature';
      var ses = (idx && idx.sessions && idx.sessions[c.toLowerCase()]) || [];
      var now = ses.filter(function (x) { return x[1] && x[1] <= t && (!x[2] || x[2] >= t); }).pop();
      var next = ses.filter(function (x) { return x[1] > t; })[0];
      var past = ses.filter(function (x) { return x[2] && x[2] < t; }).sort(function (a, b) { return a[2] < b[2] ? -1 : 1; }).pop();
      bOpen = !!now; lastEnd = past ? past[2] : '';
      var bills = d ? d.bills || [] : [], month = addDays(t, -30);
      var moved = bills.filter(function (b) { return b[2] <= t && b[2] >= month; }).length;
      var soon = bills.filter(function (b) { return b[2] > t; }).length;
      var figs = [];
      if (now && now[2]) { figs.push([Math.max(0, days(t, now[2])), 'Days left in the session']); }
      else if (now) { figs.push([days(now[1], t), 'Days into the session']); }
      else if (next) { figs.push([days(t, next[1]), 'Days until the next session']); }
      else if (past) { figs.push([longDate(past[2]).replace(/, \d{4}$/, ''), 'Its last session ended']); }
      figs.push([moved, 'Bills that moved in 30 days']);
      if (soon) { figs.push([soon, 'New laws taking effect soon']); }
      bTally.innerHTML = tally(figs);
      bTally.setAttribute('data-n', figs.length);
      var line = now ? body + ' is in session' + (now[2] ? ' until ' + longDate(now[2]) : '') + '. Its committees hold hearings while it sits, and most take written testimony.'
        : next ? body + ' is out of session. Its next session opens ' + longDate(next[1]) + ', and bills are being filed for it now.'
        : body + ' is out of session' + (past ? ', and its last session ended ' + longDate(past[2]) : '') + '.';
      bLine.innerHTML = esc(line) + ' ' + link(stateLeg[c] || '#', body.replace('The ', 'The ') + ' online');
    };
    var stateLeg = {};
    var bLoad = function () {
      var c = bPick.value; if (!c || c === bState) { return; }
      bState = c; bAll = []; bShown = 10; billBox.innerHTML = ''; bCount.textContent = 'Loading the bills.';
      Promise.all([billsIndex().catch(function () { return null; }), getJSON('/data/bills/' + c.toLowerCase() + '.json').catch(function () { return null; }),
                   stateData().catch(function () { return null; })]).then(function (r) {
        if (bState !== c) { return; }
        if (r[2] && r[2].states[c]) { stateLeg[c] = r[2].states[c].leg; }
        bHead(c, r[0], r[1]);
        if (!r[1]) { bCount.textContent = bPick.options[bPick.selectedIndex].text + '’s bills are being gathered now and appear here within a day.'; return; }
        bAll = r[1].bills || [];
        var u = $('[data-bills-updated]'); if (u) { u.textContent = 'Last refreshed ' + longDate(r[1].updated) + '.'; }
        bRender();
      });
    };
    bPick.addEventListener('change', bLoad);
    bQ.addEventListener('input', function () { bShown = 10; bRender(); });
    bMore.addEventListener('click', function () { bShown += 20; bRender(); });
  }

  // ------------------------------------------------------------ the writer, a sheet over Have Your Say
  // Comment on a federal rule, Testify on a bill, or Comment on a state rule opens the same sheet with what is known
  // filled in. The comment builds as you type, and one button copies it and opens the place it goes. Nothing leaves the device.
  var sheet = $('#writer');
  if (sheet) {
    var W = function (id) { return document.getElementById(id); };
    var wOut = $('[data-w-letter]'), wText = '', wKind = 'federal', wRule = null, wBill = null, wStates = null, wGo = '';
    var wPick = $('[data-tool-state]');
    var radio = function (n) { var r = $('input[name="' + n + '"]:checked'); return r ? r.value : ''; };
    var ASK = { against: 'What you want instead', change: 'The changes you want', 'for': 'Anything you want added' };
    stateData().then(function (d) { wStates = d.states; }).catch(function () {});
    var sent = function (x) { x = x.trim(); return x && !/[.!?]$/.test(x) ? x + '.' : x; };
    var build = function () {
      var stand = radio('w-stand'), v = function (id) { return W(id).value.trim(); };
      var who = v('w-who'), hit = v('w-hit'), ask = v('w-ask'), name = v('w-name'), city = v('w-city');
      var sc = wPick ? wPick.value : '', st = wStates && sc ? wStates[sc] : null;
      var place = [city, st ? st.n : ''].filter(Boolean).join(', ');
      $('[data-w-ask-label]').textContent = ASK[stand];
      var me = 'My name is ' + (name || '[your name]') + (place ? ', and I live in ' + place + '.' : '.') + (who ? ' ' + sent(who) : '');
      var L = [];
      if (wKind === 'bill') {
        var id = wBill ? wBill[0] : '[the bill]';
        L.push('Written testimony on ' + id + (wBill ? '\n' + caps(wBill[1]) : ''), '', 'To the members of the committee:', '', me, '');
        L.push(stand === 'for' ? 'I ask you to vote for ' + id + '.' : stand === 'change' ? 'I ask you to vote against ' + id + ' unless it is amended.' : 'I ask you to vote against ' + id + '.');
        if (hit) { L.push('', sent(hit)); }
        if (stand === 'change') { L.push('', 'I ask the committee to amend it. ' + (sent(ask) || '[Name the changes.]')); } else if (ask) { L.push('', sent(ask)); }
        L.push('', 'Please make this testimony part of the committee’s record.');
      } else {
        var title = wRule ? wRule.t : v('w-title'), agency = wRule ? wRule.a : v('w-agency');
        L.push(agency || '[The agency]', 'Re: ' + (title || '[the rule]'));
        if (wRule && wRule.d) { L.push('Docket No. ' + wRule.d); }
        L.push('', 'To the ' + (agency || 'agency') + ':', '', me, '');
        L.push(stand === 'for' ? 'I support this proposed rule.' : stand === 'change' ? 'I oppose this proposed rule as written.' : 'I oppose this proposed rule.');
        if (hit) { L.push('', sent(hit)); }
        if (stand === 'change') { L.push('', 'I ask the agency to make these changes before it adopts the rule. ' + (sent(ask) || '[Name the changes.]')); }
        else if (stand === 'against') { L.push('', sent(ask) || 'I ask the agency to withdraw it.'); }
        else { L.push('', 'I ask the agency to adopt it as proposed.' + (ask ? ' ' + sent(ask) : '')); }
        L.push('', 'Please make this comment part of the public record and consider it before the final rule is adopted.');
      }
      L.push('', name || '[your name]'); if (place) { L.push(place); }
      wText = L.join('\n'); wOut.textContent = wText;
      var ok = { who: who.length > 8, hit: /\d/.test(hit) || hit.length > 120, ask: stand !== 'change' || ask.length > 4 };
      $$('[data-w-check]').forEach(function (li) { li.classList.toggle('on', !!ok[li.getAttribute('data-w-check')]); });
      // where it goes, and the one button that copies it and opens that place
      var go = $('[data-w-go]'), where = $('[data-w-where]'), cnt = $('[data-w-count]'), n = wText.length;
      cnt.textContent = wKind === 'federal' ? n.toLocaleString() + ' of 5,000 characters' : n.toLocaleString() + ' characters';
      cnt.classList.toggle('w-over', wKind === 'federal' && n > 5000);
      if (wKind === 'federal') {
        wGo = wRule ? (wRule.k || wRule.u) : '';
        go.textContent = wRule && wRule.k ? 'Copy and open the form' : 'Copy and open the rule';
        where.textContent = (wRule && wRule.k ? 'The form opens on Regulations.gov. Paste your comment into its box, or attach it as a file if it runs past 5,000 characters. '
          : 'This rule takes comments outside Regulations.gov, and its notice says where to send them. ') + (wRule ? 'Comments close at the end of ' + longDate(wRule.c) + ', Eastern time. ' : '') +
          'Regulations.gov posts every comment in public with the name on it.';
      } else if (wKind === 'state') {
        wGo = st ? st.reg[1] : '';
        go.textContent = st ? 'Copy and open the register' : 'Copy';
        where.textContent = 'Find the rule in the register. Its notice names the person who takes comments, how to send them, and the last day.' + (st ? '' : ' Choose your state above for its register.');
      } else {
        wGo = st ? st.leg : (wBill ? wBill[6] : '');
        go.textContent = st ? 'Copy and open the legislature' : 'Copy and open the bill';
        where.textContent = 'Committees take written testimony before they vote, by email or an online form. Your legislature’s site lists each committee’s hearings and how to send it. Send yours to the committee that has ' + (wBill ? wBill[0] : 'the bill') + '.';
      }
    };
    var copy = function (then) {
      var done = function () { if (then) { then(); } };
      if (navigator.clipboard) { navigator.clipboard.writeText(wText).then(done, done); }
      else { var rg = document.createRange(); rg.selectNodeContents(wOut); var sel = getSelection(); sel.removeAllRanges(); sel.addRange(rg); try { document.execCommand('copy'); } catch (e) {} done(); }
    };
    var flash = function (btn, label) { var was = btn.textContent; btn.textContent = label; setTimeout(function () { btn.textContent = was; }, 2000); };
    $('[data-w-copy]').addEventListener('click', function (e) { var b = e.currentTarget; copy(function () { flash(b, 'Copied'); }); });
    $('[data-w-go]').addEventListener('click', function (e) {
      var b = e.currentTarget;
      if (window.rsCount) { rsCount('comment-sent', { kind: wKind, state: wKind === 'federal' ? '' : (wPick ? wPick.value : '') }); }
      // open the window inside the click so no browser blocks it, then copy
      var win = wGo ? window.open(wGo, '_blank') : null;
      if (win) { try { win.opener = null; } catch (err) {} }
      copy(function () { flash(b, win || !wGo ? 'Copied' : 'Copied. Allow pop-ups to open it'); });
    });
    $$('input, textarea', sheet).forEach(function (el) { el.addEventListener('input', build); el.addEventListener('change', build); });
    if (wPick) { wPick.addEventListener('change', build); }
    var opener = null;
    var openSheet = function (kind, from) {
      wKind = kind; opener = from;
      var stName = wStates && wPick && wPick.value && wStates[wPick.value] ? wStates[wPick.value].n : '';
      $('[data-wr-kicker]').textContent = kind === 'bill' ? 'Testimony on a bill' + (stName ? ' in ' + stName : '') : kind === 'state' ? 'Comment on a proposed ' + (stName ? stName + ' ' : 'state ') + 'rule' : 'Comment on a federal rule';
      $('[data-wr-title]').textContent = kind === 'bill' ? wBill[0] + ' ' + caps(wBill[1]) : kind === 'state' ? 'Your comment' : wRule.t;
      $('[data-wr-meta]').textContent = kind === 'federal' ? wRule.a + (wRule.d ? '. Docket ' + wRule.d : '') + '. Comments close ' + longDate(wRule.c) + '.' : kind === 'bill' ? (wBill[3] ? 'Latest action ' + longDate(wBill[2]) + '. ' + wBill[3] : '') : '';
      $('[data-wr-manual]').hidden = kind !== 'state';
      $('[data-w-out-label]').textContent = kind === 'bill' ? 'Your testimony' : 'Your comment';
      build();
      if (sheet.showModal) { sheet.showModal(); } else { sheet.setAttribute('open', ''); }
      sheet.querySelector('.wr-body').scrollTop = 0;
      setTimeout(function () { (kind === 'state' ? W('w-title') : W('w-who')).focus({ preventScroll: true }); }, 30);
    };
    var closeSheet = function () { if (sheet.close) { sheet.close(); } else { sheet.removeAttribute('open'); } };
    $('[data-wr-close]').addEventListener('click', closeSheet);
    sheet.addEventListener('close', function () { if (opener && opener.focus) { opener.focus({ preventScroll: true }); } });
    sheet.addEventListener('click', function (e) { if (e.target === sheet) { closeSheet(); } });
    document.addEventListener('click', function (e) {
      var b = e.target.closest('[data-write], [data-write-bill], [data-write-kind]');
      if (!b) { return; }
      e.preventDefault();
      if (b.hasAttribute('data-write')) { wRule = ruleByUrl[b.getAttribute('data-write')]; if (wRule) { wBill = null; openSheet('federal', b); } }
      else if (b.hasAttribute('data-write-bill')) { wBill = billById[b.getAttribute('data-write-bill')]; if (wBill) { wRule = null; openSheet('bill', b); } }
      else { wRule = null; wBill = null; openSheet('state', b); }
    });
  }


  // fill every picker from the saved area, then keep them in step
  var fields = $$('[data-area]');
  if (fields.length) {
    var saved = store('revere-area') || {};
    var fire = function (el) { el.dispatchEvent(new Event('change', { bubbles: true })); el.dispatchEvent(new Event('input', { bubbles: true })); };
    var syncing = false;
    fields.forEach(function (el) {
      var k = el.getAttribute('data-area');
      var save = function () {
        if (syncing) { return; }
        var v = el.value.replace(/\s+/g, ' ').trim(), a = store('revere-area') || {};
        a[k] = v; store('revere-area', a);
        syncing = true;
        fields.forEach(function (o) { if (o !== el && o.getAttribute('data-area') === k && o.value !== el.value) { o.value = el.value; fire(o); } });
        syncing = false;
      };
      el.addEventListener(k === 'city' ? 'input' : 'change', save);
    });
    syncing = true;
    fields.forEach(function (el) {
      var v = saved[el.getAttribute('data-area')];
      if (v && !el.value) { el.value = v; }
      if (el.value) { fire(el); }
    });
    syncing = false;
  }
})();
