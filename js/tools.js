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
      b.addEventListener('change', function () { saved[b.getAttribute('data-step')] = b.checked; store('revere-lock', saved); update(); });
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
      return (r.r ? '<a class="c-link" href="https://www.regulations.gov/docket/' + d + '" target="_blank" rel="noopener">Docket</a>' : '') +
        '<a class="c-link" href="' + FRD + d + '" target="_blank" rel="noopener">Follow this rule</a>';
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
      var act = r.k ? '<a class="btn btn-ghost btn-sm" href="' + esc(r.k) + '" target="_blank" rel="noopener">Comment</a>'
                    : '<a class="btn btn-ghost btn-sm" href="' + esc(r.u) + '" target="_blank" rel="noopener">How to comment</a>';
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
      var groups = [];
      d.emergencies.forEach(function (e) {
        var t = PRES.filter(function (p) { return e.declared >= p[0]; }).pop();
        if (!groups.length || groups[groups.length - 1].start !== t[0]) { groups.push({ start: t[0], name: t[1], years: t[2], rows: [] }); }
        groups[groups.length - 1].rows.push(e);
      });
      ledger.innerHTML = groups.map(function (g) {
        return '<section class="lgroup"><div class="lgroup-head"><div><p class="kicker">' + g.years + '</p><h3>' + g.name + '</h3></div>' +
          '<p class="count">' + g.rows.length + ' in force</p></div><ol class="erows">' + g.rows.map(function (e) {
            var p = e.declared.split('-');
            var renew = e.renewed ? 'Renewed <time datetime="' + e.renewed + '">' + longDate(e.renewed) + '</time>'
                                  : 'First renewal due ' + longDate((+p[0] + 1) + '-' + p[1] + '-' + p[2]);
            var rid = e.order.toLowerCase().replace('e.o. ', 'eo-').replace('proclamation ', 'proclamation-');
            return '<li class="erow" id="' + rid + '"><p class="e-date"><time datetime="' + e.declared + '">' + longDate(e.declared) + '</time></p>' +
              '<p class="e-main"><a class="e-title" href="' + esc(e.link) + '" target="_blank" rel="noopener">' + esc(e.title) + '</a>' +
              '<span class="e-order">' + esc(e.order) + '</span></p><p class="e-renew"><span>In force <span data-since="' + e.declared + '"></span></span><span>' + renew + '</span></p>' + powers(P, e.order) + '</li>';
          }).join('') + '</ol></section>';
      }).join('');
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
  var builder = $('[data-builder]');
  if (builder) {
    var rec = JSON.parse($('#records-data').textContent);
    var states = {}; rec.states.forEach(function (s) { states[s[0]] = { name: s[1], law: s[2], cite: s[3], residents: s[4] }; });
    var f = function (id) { return $('#' + id); };
    var letterEl = $('[data-letter]'), warn = $('[data-warn]'), where = $('[data-where]'), mail = $('[data-mail]'), text = '';
    var level = function () { return $('input[name="level"]:checked').value; };
    var today = function () { var d = new Date(); return MONTHS[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); };
    var build = function () {
      var fed = level() === 'federal';
      $('[data-state-row]').hidden = fed;
      $('[data-waiver]').hidden = !fed;
      var st = states[f('b-state').value];
      var law = fed ? rec.federal.law + ', ' + rec.federal.cite : (st ? st.law + ' (' + st.cite + ')' : '[your state’s public records law]');
      var agency = f('b-agency').value.trim() || '[Agency]';
      var what = f('b-what').value.trim() || '[The records you want]';
      var fee = f('b-fee').value.replace(/[^0-9.]/g, '');
      var feeLine = fee ? 'more than $' + fee + ' in fees' : 'any fees';
      var feeP = (fed && f('b-waive').checked)
        ? 'I ask that you waive all fees. These records concern the operations of the government, releasing them is likely to contribute significantly to public understanding of those operations, and I do not seek them for commercial use. If you deny the waiver, please tell me before charging ' + feeLine + '.'
        : 'Please tell me before charging ' + feeLine + '.';
      text = today() + '\n\n' + (fed ? 'FOIA Officer' : 'Public Records Officer') + '\n' + agency + '\n\n' +
        'Under the ' + law + ', I request copies of the following records:\n\n' + what + '\n\n' +
        'Please send them electronically, by email if possible.\n\n' + feeP + '\n\n' +
        'If you withhold any part of these records, please release the rest and cite the exemption that applies to each part you withhold.\n\n' +
        (fed ? 'The Act requires a response within ' + rec.federal.days + '.' : 'Please respond as promptly as the law requires.') + '\n\n' +
        'Thank you,\n' + (f('b-name').value.trim() || '[Your name]') + '\n' + (f('b-contact').value.trim() || '[Your email or mailing address]');
      letterEl.textContent = text;
      mail.href = 'mailto:?subject=' + encodeURIComponent('Public records request') + '&body=' + encodeURIComponent(text);
      if (!fed && st && st.residents) {
        warn.hidden = false;
        warn.textContent = st.name + '’s law guarantees access only to its own residents. Agencies there may still answer you; if they won’t, a resident can file for you.';
      } else { warn.hidden = true; }
      if (fed) {
        where.innerHTML = 'Send it to the agency’s FOIA office. Most take requests online; find yours at <a href="https://www.foia.gov/agency-search.html" target="_blank" rel="noopener">FOIA.gov</a>.';
      } else {
        var slug = st ? st.name.toLowerCase().replace(/ /g, '-') : '';
        where.innerHTML = 'Send it to the agency’s records officer or clerk. Most post a records email or online portal on their website.' +
          (st ? ' Deadlines and appeals: <a href="https://www.rcfp.org/open-government-guide/' + slug + '/" target="_blank" rel="noopener">the Reporters Committee’s ' + st.name + ' guide</a>.' : '');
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
      var done = function () { btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = 'Copy the letter'; }, 2000); };
      if (navigator.clipboard) { navigator.clipboard.writeText(text).then(done, function () {}); }
      else { var r = document.createRange(); r.selectNodeContents(letterEl); var s = getSelection(); s.removeAllRanges(); s.addRange(r); document.execCommand('copy'); done(); }
    });
    build();
  }

  // ------------------------------------------------------------ Permission Slips
  var finder = $('[data-finder]');
  if (finder) {
    $$('[data-job]').forEach(function (b) {
      b.addEventListener('click', function () { $('#p-job').value = b.getAttribute('data-job'); $('#p-state').focus(); });
    });
  }

  // the insurance the law makes you carry, read from /data/insurance.json, which the refresh workflow keeps current
  var insPick = $('[data-ins-state]');
  if (insPick) {
    var ins = null;
    var money = function (n) { return '$' + Number(n).toLocaleString('en-US'); };
    var list = function (head, items) { return items.length ? '<p class="ins-sub">' + head + '</p><ul class="ins-list">' + items.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : ''; };
    var part = function (k, h) { var el = $('[data-ins-part="' + k + '"]'); if (el) { el.innerHTML = h; } };
    var show = function () {
      var code = insPick.value, st = ins && ins.states[code];
      if (!st) { return; }
      var a = st.auto, rows = [];
      if (a.bi) { rows.push(['Injuries to one person', money(a.bi[0])], ['All injuries in one crash', money(a.bi[1])]); }
      rows.push(['Damage to property', money(a.pd)]);
      var left = '<p class="ins-sub">Liability minimums</p>' +
        '<table class="ins-table"><caption class="visually-hidden">Liability minimums in ' + esc(st.name) + '</caption><tbody>' +
        rows.map(function (r) { return '<tr><th scope="row">' + r[0] + '</th><td>' + r[1] + '</td></tr>'; }).join('') + '</tbody></table>' +
        (a.changed ? '<p class="ins-note">These minimums changed on ' + longDate(a.changed) + '.</p>' : '');
      var right = list('Also required', a.req) + list('On the policy unless you turn it down in writing', a.unless) +
        (a.note ? '<p class="ins-note">' + esc(a.note) + '</p>' : '');
      part('drive', right ? '<div class="ins-cols ins-cols2"><div>' + left + '</div><div>' + right + '</div></div>' : '<div class="ins-solo">' + left + '</div>');
      part('hire', '<p class="ins-sub">Workers\u2019 comp</p><p>' + esc(st.wc) + (st.fund ? ' Only the state fund sells it.' : '') + '</p>' +
        (st.tdi ? '<p class="ins-sub">Disability insurance</p><p>' + esc(st.tdi) + '</p>' : ''));
      part('health', '<p>' + esc(st.health) + '</p>');
      part('sell', '<p>A license to sell in ' + esc(st.name) + ' comes from its insurance department. <a href="' + esc(st.doi) + '" target="_blank" rel="noopener">Go to the ' + esc(st.name) + ' insurance department</a></p>');
    };
    getJSON('/data/insurance.json').then(function (d) {
      ins = d;
      var c = $('[data-ins-checked]');
      if (c && d.checked) { c.textContent = 'Checked against published state tables on ' + longDate(d.checked) + '.'; }
      show();
    }).catch(function () {
      part('drive', '<p class="ins-empty">The minimums didn\u2019t load. Reload the page to try again.</p>');
    });
    insPick.addEventListener('change', show);
    var ps = $('#p-state');
    if (ps) { ps.addEventListener('change', function () { if (!insPick.value && ps.value) { insPick.value = ps.value; show(); } }); }
  }
})();
