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
  var statesP = null;
  function stateData() { return statesP || (statesP = getJSON('/data/states.json')); }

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
      var done = function () { btn.textContent = 'Copied'; setTimeout(function () { btn.textContent = 'Copy the letter'; }, 2000); };
      if (navigator.clipboard) { navigator.clipboard.writeText(text).then(done, function () {}); }
      else { var r = document.createRange(); r.selectNodeContents(letterEl); var s = getSelection(); s.removeAllRanges(); s.addRange(r); document.execCommand('copy'); done(); }
    });
    $$('[data-kind-go]').forEach(function (b) {
      b.addEventListener('click', function () {
        var r = $('input[name="kind"][value="' + b.getAttribute('data-kind-go') + '"]'); r.checked = true; build();
        builder.closest('.tool-form').scrollIntoView({ behavior: 'smooth', block: 'start' });
        setTimeout(function () { f('b-sent').focus({ preventScroll: true }); }, 500);
      });
    });
    $('[data-ics]').addEventListener('click', function () {
      if (!dueDate) { return; }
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
  var CARD = {
    reg: function (s) {
      return '<p>' + esc(s.n) + '’s agencies publish their proposed rules in one place, and most take written comments before a rule becomes final.</p><p class="area-go">' + link(s.reg[1], s.reg[0]) + '</p>';
    },
    leg: function (s) { return '<p class="area-go">' + link(s.leg, s.n === 'District of Columbia' ? 'The D.C. Council' : 'The ' + s.n + ' legislature') + '</p>'; },
    em: function (s) {
      return '<div class="ins-cols"><div><p class="ins-sub">How long it lasts</p><p>' + esc(s.em[0]) + '</p></div><div><p class="ins-sub">Who can end it</p><p>' + esc(s.em[1]) +
        '</p></div><div><p class="ins-sub">The law</p><p>' + esc(s.em[2]) + '</p></div></div>';
    },
    priv: function (s, c) {
      var out, p = s.priv;
      if (c === 'CA') {
        out = '<p>California’s Delete Act lets you send one request, through the state’s DROP site, that tells every registered data broker to delete what it holds on you and stop selling it. Brokers have had to process those requests since August 1, 2026.</p><p class="area-go">' + link(s.broker, 'Use DROP') + '</p>';
        return out;
      }
      var law = p ? (/’s /.test(p[0]) ? esc(p[0]) : 'The ' + esc(p[0])) : '';
      if (p && p[1] <= isoToday()) { out = '<p>' + law + ' lets you tell a company that holds your personal data to delete it and to stop selling it. Send the request through each company’s privacy page.</p>'; }
      else if (p) { out = '<p>' + law + ' takes effect ' + longDate(p[1]) + '. From then you can tell a company that holds your personal data to delete it and to stop selling it.</p>'; }
      else { out = '<p>' + esc(s.n) + ' has no general privacy law that lets you make a company delete your data.</p>'; }
      if (s.broker) { out += '<p>' + esc(s.n) + ' keeps a public list of the data brokers registered there.</p><p class="area-go">' + link(s.broker, 'See the list') + '</p>'; }
      return out;
    },
    acp: function (s, c) {
      var a = s.acp;
      if (!a.url) { return '<p>' + esc(s.n) + ' has no address confidentiality program.</p>'; }
      var office = a.office.replace('Office Of', 'Office of').replace('Dept.', 'Department');
      if (c === 'AR') { return '<p>Arkansas keeps a victim’s address confidential only on a driver’s license, through its ' + esc(office) + '.</p><p class="area-go">' + link(a.url, 'How to apply') + '</p>'; }
      return '<p>' + esc(s.n) + '’s ' + esc(a.prog) + ', run by the ' + esc(office) + ', gives victims of abuse, stalking, and similar crimes a substitute address to use on public records, so the real one stays off them.</p><p class="area-go">' + link(a.url, 'How to apply') + '</p>';
    },
    voter: function (s) {
      return '<div class="ins-cols ins-cols-h"><div><p class="ins-sub">Who can get the voter list</p><p>' + esc(s.voter[0]) + '</p></div>' +
        '<div><p class="ins-sub">What the law keeps off it</p><p>' + esc(s.voter[1]) + '</p></div></div>';
    },
    lic: function (s) {
      var l = s.lic;
      return '<p>The Institute for Justice studied 102 lower-income jobs, from barber to locksmith, and ranked every state on how many it licenses and how hard it makes the license.</p>' + table([
        ['Jobs ' + esc(s.n) + ' licenses, of 102', l[0]], ['Average fees', money(l[1])], ['Average days of training and experience', l[2].toLocaleString()],
        ['Rank, where 1st is the worst', ord(l[3]) + ' of 51']]);
    },
    ur: function (s) {
      var t = { Gold: ' honors a license in good standing from any other state, for newcomers and residents alike.',
        Silver: ' honors a license in good standing from any other state once you live there.',
        Bronze: ' honors a license from another state only when that state’s requirements are substantially similar to its own.' }[s.ur];
      return '<p>' + esc(s.n) + (t || ' has no law that honors licenses from other states. A license from elsewhere counts there only under an interstate compact or a licensing board’s own rules.') + '</p>' +
        (t ? '<p>Its licensing board can still charge its own fee and give its own exam.</p>' : '');
    },
    cf: function (s) {
      var f = s.cf, v = function (x) { return x === 'Gray area' ? 'Unsettled' : esc(x); };
      var ship = f.ship === 'Allowed' ? (f.ship_scope === 'Including to other states' ? 'To other states too' : f.ship_scope ? 'Within the state' : 'Allowed') : v(f.ship);
      var fee = function (a, b) { return v(a) + (b && b !== 'Free' ? ', ' + esc(b.replace('About ', 'about ')) : b === 'Free' ? ', no fee' : ''); };
      return '<div class="cf-two"><div><p class="ins-sub">Getting started</p>' + table([['Sales limit', f.limit ? esc(f.limit) : (f.limit_note && f.limit_note.indexOf('Some') >= 0 ? 'None for most foods' : 'None')],
        ['Permit', fee(f.permit, f.permit_fee)], ['Training', fee(f.training, f.training_fee)], ['Kitchen inspection', v(f.inspection)]], true) +
        '</div><div><p class="ins-sub">Where and what you can sell</p>' + table([['Sell online', v(f.online)], ['Ship orders', ship], ['Sell in stores', v(f.stores)], ['Foods that need refrigeration', v(f.perishable)]], true) + '</div></div>' +
        '<p class="ins-note">Forrager updated these rules ' + (f.updated ? f.updated.replace(/^(\w+) (\d+), (\d+)$/, '$1 $2, $3') : '') + '. ' + link(s.cfu, 'The full rules for ' + s.n) + '</p>';
    }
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
    var pick = $('[data-area="state"]', scope);
    if (!pick || !$('[data-st]', scope)) { return; }
    var render = function () {
      stateData().then(function (d) {
        var c = pick.value, s = d.states[c];
        $$('[data-st]', scope).forEach(function (el) {
          var k = el.getAttribute('data-st');
          if (k === 'job') { jobCard(d.jobs); return; }
          if (s && CARD[k]) { el.innerHTML = CARD[k](s, c); }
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

  // ------------------------------------------------------------ federal declarations in your state, from /data/fema.json
  var femaBox = $('[data-fema]');
  if (femaBox) {
    var femaP = null, femaPick = $('[data-area="state"]', femaBox.closest('[data-area-scope]'));
    var femaRender = function () {
      femaP = femaP || getJSON('/data/fema.json');
      femaP.then(function (d) {
        var u = $('[data-fema-updated]'); if (u) { u.textContent = 'Last updated ' + longDate(d.updated) + '.'; }
        var c = femaPick.value; if (!c) { return; }
        var list = d.states[c] || [], name = femaPick.options[femaPick.selectedIndex].text;
        if (!list.length) { femaBox.innerHTML = '<p>No federal declaration for ' + esc(name) + ' in the past year, and none older is still open.</p>'; return; }
        femaBox.innerHTML = '<ol class="fm-list">' + list.map(function (x, k) {
          var when = x.end ? 'Incident ' + longDate(x.begin) + ' to ' + longDate(x.end) : 'Incident began ' + longDate(x.begin) + ' and is still open';
          var areas = x.areas.length > 6 ? '<details class="fm-areas"><summary>' + x.areas.length + ' counties and areas</summary><p>' + esc(x.areas.join(', ')) + '</p></details>'
                                          : '<p class="fm-meta">' + esc(x.areas.join(', ')) + '</p>';
                    return '<li class="fm-row"' + (k >= 6 ? ' hidden data-later="1"' : '') + '><p class="fm-kind">'  + esc(x.type) + ', declared ' + longDate(x.declared) + '</p>' +
            '<h4><a href="https://www.fema.gov/disaster/' + x.n + '" target="_blank" rel="noopener">' + esc(x.title) + '</a></h4>' +
            '<p class="fm-meta">' + when + '.' + (x.help.length ? ' ' + esc(x.help.join(', ')) + '.' : '') + '</p>' + areas + '</li>';
        }).join('') + '</ol>' + (list.length > 6 ? '<p class="more-wrap mt-morewrap"><button type="button" class="btn btn-ghost btn-sm" data-fema-more>Show all ' + list.length + '</button></p>' : '');
        var more = $('[data-fema-more]', femaBox);
        if (more) { more.addEventListener('click', function () { $$('[data-later]', femaBox).forEach(function (r) { r.hidden = false; }); more.parentNode.remove(); }); }
      }).catch(function () { femaBox.innerHTML = '<p class="ins-empty">The declarations didn’t load. Reload the page to try again.</p>'; });
    };
    femaPick.addEventListener('change', femaRender);
  }

  // ------------------------------------------------------------ meetings in your town, from /data/meetings.json
  var meetBox = $('[data-meetings]');
  if (meetBox) {
    var mPick = $('[data-meet-pick]'), mNote = $('[data-meet-note]'), mScope = meetBox.closest('[data-area-scope]');
    var mState = $('[data-area="state"]', mScope), mCity = $('[data-area="city"]', mScope), M = null, chosen = false;
    var DAY = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    var dayOf = function (iso) { var p = iso.split('-'); var d = new Date(+p[0], +p[1] - 1, +p[2]); return DAY[d.getDay()] + ', ' + MONTHS[d.getMonth()] + ' ' + d.getDate(); };
    var norm = function (x) { return (x || '').toLowerCase().replace(/^(city of|town of)\s+/, '').replace(/^saint /, 'st ').replace(/^st\.? /, 'st ').replace(/[^a-z ]/g, '').trim(); };
    var showPlace = function () {
      var i = mPick.value; if (i === '') { meetBox.innerHTML = ''; return; }
      var pl = M.places[+i], today = isoToday();
      var mins = function (t) { var m = /(\d+):(\d+)\s*([AP])M/i.exec(t || ''); return m ? (+m[1] % 12 + (m[3].toUpperCase() === 'P' ? 12 : 0)) * 60 + +m[2] : 0; };
      var evs = pl.events.filter(function (e) { return e.d >= today; }).sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : mins(a.t) - mins(b.t); });
      if (!evs.length) { meetBox.innerHTML = '<p>' + esc(pl.name) + ' has posted no meetings for the next thirty days. <a href="' + esc(pl.home) + '" target="_blank" rel="noopener">See its calendar</a></p>'; return; }
      meetBox.innerHTML = '<ol class="mt-rows">' + evs.map(function (e, k) {
        var links = (e.agenda ? '<a href="' + esc(e.agenda) + '" target="_blank" rel="noopener">Agenda</a>' : '') + (e.page ? '<a href="' + esc(e.page) + '" target="_blank" rel="noopener">Meeting page</a>' : '');
        var items = '';
        if (e.items && e.items.length) {
          var money = e.items.filter(function (it) { return it[0]; }).length;
          items = '<details class="mt-items"><summary>' + (e.n || e.items.length) + (e.n === 1 ? ' item' : ' items') + ' on the agenda' + (money ? ', ' + money + ' on money, taxes, contracts, or zoning' : '') + '</summary><ul>' +
            e.items.map(function (it) { return '<li' + (it[0] ? ' class="mt-flag"' : '') + '>' + (it[1] ? '<span class="mt-num">' + esc(it[1]) + '</span>' : '') + esc(it[2]) + (it[3] ? ' <span class="mt-type">' + esc(it[3]) + '</span>' : '') + '</li>'; }).join('') +
            (e.n > e.items.length ? '<li class="mt-more">The full agenda has ' + (e.n - e.items.length) + ' more.</li>' : '') + '</ul></details>';
        }
                return '<li class="mt-row' + (e.x ? ' is-x' : '') + (k >= 6 ? ' mt-later" hidden data-later="1' : '') + '"><p class="mt-when">'  + dayOf(e.d) + (e.t ? ', ' + esc(e.t) : '') + (e.x ? ' <span class="mt-x">Cancelled</span>' : '') + '</p>' +
          '<h4>' + esc(e.body) + '</h4>' + (e.loc ? '<p class="mt-loc">' + esc(e.loc) + '</p>' : '') + (links ? '<p class="mt-links">' + links + '</p>' : '') + items + '</li>';
      }).join('') + '</ol>' + (evs.length > 6 ? '<p class="more-wrap mt-morewrap"><button type="button" class="btn btn-ghost btn-sm" data-meet-more>Show all ' + evs.length + ' meetings</button></p>' : '');
      var more = $('[data-meet-more]', meetBox);
      if (more) { more.addEventListener('click', function () { $$('[data-later]', meetBox).forEach(function (r) { r.hidden = false; }); more.parentNode.remove(); }); }
    };
    var match = function () {
      if (!M || chosen) { return; }
      var st = mState.value, city = norm(mCity && mCity.value), hit = '', county = '';
      M.places.forEach(function (p, i) {
        if (p.st !== st) { return; }
        if (p.kind === 'city' && city && norm(p.name) === city) { hit = String(i); }
        if (p.kind === 'county' && city && (M.towns[p.st + '|' + p.name] || []).some(function (t) { return norm(t) === city; })) { county = String(i); }
      });
      var inState = M.places.filter(function (p) { return p.st === st; }).length;
      mPick.value = hit || county || '';
      mNote.hidden = !(st && !hit);
      if (st && !hit) {
        var cityName = mCity && mCity.value.trim();
        mNote.textContent = county ? 'Your town isn’t listed on its own, so this is your county.'
          : (cityName ? cityName + ' isn’t in the list yet. ' : '') + (inState ? inState + (inState === 1 ? ' place' : ' places') + ' in ' + mState.options[mState.selectedIndex].text + ' ' + (inState === 1 ? 'is' : 'are') + ' in the list.' : 'No place in ' + mState.options[mState.selectedIndex].text + ' is in the list yet.');
      }
      showPlace();
    };
    getJSON('/data/meetings.json').then(function (d) {
      M = d;
      var u = $('[data-meet-updated]'); if (u) { u.textContent = 'Last updated ' + longDate(d.updated) + '.'; }
      var groups = {};
      d.places.forEach(function (p, i) { (groups[p.st] = groups[p.st] || []).push([p.name, i]); });
      var names = {}; $$('option', mState).forEach(function (o) { names[o.value] = o.textContent; });
      mPick.innerHTML = '<option value="">Choose a city or county</option>' + Object.keys(groups).sort(function (a, b) { return names[a] < names[b] ? -1 : 1; }).map(function (st) {
        return '<optgroup label="' + esc(names[st]) + '">' + groups[st].map(function (x) { return '<option value="' + x[1] + '">' + esc(x[0]) + '</option>'; }).join('') + '</optgroup>';
      }).join('');
      match();
    }).catch(function () { meetBox.innerHTML = '<p class="ins-empty">The meetings didn’t load. Reload the page to try again.</p>'; });
    mPick.addEventListener('change', function () { chosen = mPick.value !== ''; mNote.hidden = true; showPlace(); });
    mState.addEventListener('change', function () { chosen = false; match(); });
    if (mCity) { mCity.addEventListener('input', function () { chosen = false; match(); }); }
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
