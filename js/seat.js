/* Take a Seat (rebuilt December 18, 2026). The reader's address goes to the Census Bureau's public address lookup, which
   names every government over it: city or town, township, county, school district, and the legislative districts. Each
   government is matched to /data/seat/XX.json, where the nightly crawl keeps its official website, the page where it posts
   agendas, its boards and commissions page, and its board portal's open seats.
   When the street can't be placed, the lookup runs on the ZIP's center or the town's center, and says so. When the Census
   lookup itself is down, the town, its counties, and the school districts based in it come from the data file alone.
   The address goes only to the Census Bureau, from the reader's own browser.

   On /posts the form only carries the address to /take-a-seat, where the results show. */
(function () {
  var root = document.querySelector('[data-seat]');
  if (!root) return;
  var f = function (id) { return document.getElementById(id); };
  var street = f('seat-street'), city = f('seat-city'), state = f('seat-state'), zip = f('seat-zip');
  var form = root.querySelector('form'), hint = root.querySelector('[data-seat-hint]');
  var out = document.querySelector('[data-seat-out]');
  var clean = function (s) { return (s || '').replace(/\s+/g, ' ').trim(); };
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var q = new URLSearchParams(location.search);
  // the street never goes in an address bar or a server log: /posts hands it over in this tab's session storage
  var handed = {}; try { handed = JSON.parse(sessionStorage.getItem('revere-seat') || '{}') || {}; sessionStorage.removeItem('revere-seat'); } catch (e) {}
  if (handed.street) street.value = handed.street;
  ['city', 'state', 'zip'].forEach(function (k) { if (handed[k] && !q.get(k)) q.set(k, handed[k]); });
  if (q.get('city')) city.value = q.get('city');
  if (q.get('zip') && /^\d{5}$/.test(q.get('zip'))) zip.value = q.get('zip');
  if (q.get('state')) state.value = q.get('state').toUpperCase();
  // the city and state every tool shares, kept on this device (Dylan, December 17, 2026)
  var area = {}; try { area = JSON.parse(localStorage.getItem('revere-area') || '{}') || {}; } catch (e) {}
  if (!city.value && area.city) city.value = area.city;
  if (!state.value && area.state) state.value = area.state;
  var keep = function () { try { area.city = clean(city.value); area.state = state.value; localStorage.setItem('revere-area', JSON.stringify(area)); } catch (e) {} };
  city.addEventListener('input', keep); state.addEventListener('change', keep);
  var ready = function () { return clean(city.value) && state.value; };

  if (!out) {               // the short form on /posts: carry the address over
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!ready()) { hint.hidden = false; (clean(city.value) ? state : city).focus(); return; }
      try { sessionStorage.setItem('revere-seat', JSON.stringify({ street: clean(street.value), city: clean(city.value), state: state.value, zip: clean(zip.value) })); } catch (e2) {}
      location.href = '/take-a-seat';
    });
    return;
  }

  var norm = function (s) {
    return clean((s || '').toLowerCase().replace(/&/g, 'and').replace(/\bsaint\b/g, 'st').replace(/\bst\.\s/g, 'st ')
      .replace(/\bmount\b/g, 'mt').replace(/[^a-z0-9 ]/g, ' '));
  };
  var host = function (u) { try { return new URL(u).hostname.replace(/^www\./, ''); } catch (e) { return ''; } };
  var stName = function () { return state.options[state.selectedIndex].text; };

  // ------------------------------------------------------------------ data
  var cache = {};
  var getJSON = function (url) {
    if (!cache[url]) cache[url] = fetch(url).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
    return cache[url];
  };
  var n = 0, down = false;
  var census = function (path, params, ms) {          // JSONP: the Census lookup sends no CORS headers
    return new Promise(function (resolve, reject) {
      if (down) { reject(new Error('down')); return; }   // it already failed once on this search: don't wait twice
      var cb = '__seat' + (++n) + Date.now(), s = document.createElement('script'), done = false;
      var finish = function (fn, v) { if (done) return; done = true; try { delete window[cb]; } catch (e) { window[cb] = undefined; } s.remove(); fn(v); };
      window[cb] = function (d) { finish(resolve, d); };
      params.benchmark = 'Public_AR_Current'; params.vintage = params.vintage || 'Current_Current'; params.layers = 'all';
      params.format = 'jsonp'; params.callback = cb;
      s.src = 'https://geocoding.geo.census.gov/geocoder/geographies/' + path + '?' + new URLSearchParams(params);
      s.onerror = function () { down = true; finish(reject, new Error('lookup')); };
      setTimeout(function () { down = true; finish(reject, new Error('timeout')); }, ms || 10000);
      document.head.appendChild(s);
    });
  };
  var pick = function (geos, re) {
    var out = [];
    Object.keys(geos || {}).forEach(function (k) { if (re.test(k)) out = out.concat(geos[k]); });
    return out;
  };

  // ------------------------------------------------------------------ cards
  var LABEL = { c: 'County', p: 'City', m: 'Town', s: 'School district' };
  var site = function (u, words) {
    return 'https://www.google.com/search?q=' + encodeURIComponent('site:' + host(u) + ' ' + words);
  };
  var ICON = '<svg class="seat-ic" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M6 3h7v7M13 3 5 11" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>';
  var row = function (label, href, note, main) {
    return '<li><a class="seat-row' + (main ? ' seat-row-main' : '') + (main === 2 ? ' seat-row-seats' : '') + '" href="' + esc(href) + '" target="_blank" rel="noopener">' +
      '<span class="seat-row-t">' + esc(label) + ICON + '</span>' + (note ? '<span class="seat-row-n">' + note + '</span>' : '') +
      '<span class="visually-hidden"> (opens in a new tab)</span></a></li>';
  };
  var card = function (id, rec, fallbackName) {
    var k = id.charAt(0), school = k === 's';
    rec = rec || [LABEL[k], fallbackName];
    var kind = rec[0], name = rec[1], web = rec[2] || '', ag = rec[3] || '', bd = rec[5] || '',
        open = rec[6], gb = rec[7] || '', mt = rec[10] || [], sv = rec[11] || [], mb = rec[12] || '';
    var rows = '', h = host(web), searchNote = 'A search of ' + esc(h);
    var agLabel = school ? 'Board meetings and agendas' : 'Meetings and agendas';
    var bdLabel = school ? 'Citizen committees' : 'Boards and commissions';
    if (web) {
      rows += ag ? row(agLabel, ag, '', true) : row(agLabel, site(web, school ? 'board meeting agenda' : 'meeting agenda'), searchNote, true);
      if (gb) rows += row('Open seats', gb.replace(/\/$/, '') + '/vacancies', 'Every seat open now and every term ending within six months, with the application', 2);
      rows += bd ? row(bdLabel, bd, open === 1 ? 'This page posts openings' : '', true)
                 : row(bdLabel, site(web, school ? 'citizen advisory committee' : 'boards commissions apply'), searchNote, true);
      if (mb) rows += row(school ? 'Who sits on the board' : 'Who sits on it', mb, /wikipedia\.org/.test(mb) ? 'The members as its Wikipedia article lists them' : (rec[14] && rec[14].length) ? 'How to reach each one' : (school ? 'Its trustees and how to reach them' : 'Its members and how to reach them'), true);
      rows += row('Official website', web, esc(h));
    } else {
      var who = name + ' ' + (school ? '' : kind + ' ') + stName();
      rows += row(agLabel, 'https://www.google.com/search?q=' + encodeURIComponent(who + (school ? ' school board agenda' : ' meeting agenda')), 'A web search', true);
      rows += row(bdLabel, 'https://www.google.com/search?q=' + encodeURIComponent(who + (school ? ' citizen advisory committee' : ' boards and commissions')), 'A web search', true);
      rows += row('Official website', 'https://www.google.com/search?q=' + encodeURIComponent(who + ' official website'), 'A web search');
    }
    // the next meetings it has posted, from today on
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var next = mt.filter(function (m) { return new Date(m[0] + 'T12:00:00') >= today; }).slice(0, 3);
    var regular = next.length && next.every(function (m) { return m[5]; });
    // 1: the schedule its own pages state; 2: the days it met on all year, from its Legistar calendar (seat_legistar.py)
    var pattern = regular && next.every(function (m) { return m[5] === 2; });
    var meets = next.length ? '<div class="seat-sec"><p class="seat-sec-h">' + (regular ? 'Regular meetings' : 'Next meetings') + '</p>' +
      (regular ? '<p class="seat-sec-note">' + (pattern ? 'The days it has met on all year. Its calendar posts each agenda a few days before.' : 'The days its published schedule sets. The agenda goes up a few days before.') + '</p>' : '') +
      '<ul class="seat-meets" role="list">' +
      next.map(function (m) {
        var d = new Date(m[0] + 'T12:00:00');
        var day = d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
        return '<li><a href="' + esc(m[3] || ag || web) + '" target="_blank" rel="noopener"><span class="seat-when">' + esc(day) + (m[1] ? ', ' + esc(m[1]) : '') +
          '</span><span class="seat-what">' + esc(m[2]) + ICON + '</span>' + (m[4] ? '<span class="seat-count">' + esc(m[4]) + '</span>' : '') +
          '<span class="visually-hidden"> (opens in a new tab)</span></a></li>';
      }).join('') + '</ul></div>' : '';
    // open seats its own pages list
    var seatItem = function (v) {
        var label = v[0] || 'Boards and commissions';
        return '<li><a href="' + esc(v[2]) + '" target="_blank" rel="noopener"><span class="seat-what">' + esc(label) + ICON + '</span>' +
          '<span class="seat-count">' + [v[1] ? v[1] + (v[1] === 1 ? ' seat' : ' seats') + ' listed as open' : '',
            v[3] && v[4] === 'expired' ? v[3] + (v[3] === 1 ? ' term has run out' : ' terms have run out') :
            v[3] && v[4] ? v[3] + (v[3] === 1 ? ' term ends' : ' terms end') + ' by ' + new Date(v[4] + 'T12:00').toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) : ''].filter(Boolean).join(', ') +
          '</span><span class="visually-hidden"> (opens in a new tab)</span></a></li>';
    };
    // five boards in view, the rest behind a fold (Austin lists more than thirty)
    var seatsOpen = sv.length ? '<div class="seat-sec seat-sec-open"><p class="seat-sec-h">Open seats its site lists</p><ul class="seat-opens" role="list">' +
      sv.slice(0, 5).map(seatItem).join('') + '</ul>' +
      (sv.length > 5 ? '<details class="seat-more"><summary>' + (sv.length - 5) + ' more ' + (sv.length - 5 === 1 ? 'board' : 'boards') + ' with open seats</summary><ul class="seat-opens" role="list">' +
        sv.slice(5).map(seatItem).join('') + '</ul></details>' : '') + '</div>' : '';
    // the people its members page names (seat_people.py)
    var pp = rec[14] || [];
    var lead = pp.length === 1 && /mayor|president|supervisor|chair|executive|judge/i.test(pp[0][1]);   // one officer, not the whole board
    var people = pp.length ? '<div class="seat-sec"><p class="seat-sec-h">' + (lead ? 'Who leads it' : school ? 'Who sits on the board' : 'Who sits on it') + '</p><ul class="seat-people" role="list">' +
      pp.slice(0, 9).map(function (p) { return '<li><span class="seat-pn">' + esc(p[0]) + '</span><span class="seat-pt">' + esc(p[1]) + '</span></li>'; }).join('') +
      '</ul>' + (pp.length > 9 ? '<p class="seat-sec-note">And ' + (pp.length - 9) + ' more on its members page.</p>' : '') + '</div>' : '';
    return '<li class="seat-card"><div class="seat-card-h"><p class="seat-k">' + esc(kind) + '</p><h3>' + esc(name) + '</h3></div>' +
      meets + seatsOpen + people + '<ul class="seat-rows" role="list">' + rows + '</ul>' + fix(id, kind, name) + '</li>';
  };

  // ------------------------------------------------------------------ "wrong or missing": a correction for the review queue
  var nfix = 0;
  var fix = function (id, kind, name) {
    var f = 'sf' + (++nfix);
    return '<details class="seat-fix"><summary>Something wrong or missing on this card?</summary>' +
      '<form class="seat-fix-f" data-seat-fix data-k="' + esc(state.value + ':' + id) + '" data-n="' + esc(name + ' (' + kind + ')') + '">' +
      '<label class="label" for="' + f + 'w">What it is about</label><select class="field" id="' + f + 'w" name="about">' +
      ['The meetings', 'Who sits on it', 'Open seats', 'A link', 'Something else'].map(function (o) { return '<option>' + o + '</option>'; }).join('') + '</select>' +
      '<label class="label" for="' + f + 'n">What it should say</label><textarea class="field" id="' + f + 'n" name="note" required maxlength="1500"></textarea>' +
      '<label class="label" for="' + f + 'l">A page that shows it <span class="opt">(optional)</span></label><input class="field" id="' + f + 'l" name="link" inputmode="url">' +
      '<input type="checkbox" name="botcheck" class="honey" tabindex="-1" autocomplete="off" aria-hidden="true">' +
      '<button class="btn" type="submit">Send the correction</button>' +
      '<p class="seat-fix-s" role="status" aria-live="polite"></p></form></details>';
  };
  document.addEventListener('submit', function (e) {
    var fm = e.target;
    if (!fm.matches || !fm.matches('[data-seat-fix]')) return;
    e.preventDefault();
    var say = fm.querySelector('.seat-fix-s'), btn = fm.querySelector('button');
    if (fm.botcheck.checked) return;
    btn.disabled = true; say.textContent = 'Sending…';
    fetch('https://api.web3forms.com/submit', { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify({ access_key: window.REVERE_FORMS_KEY, form: 'seat-fix', subject: 'Take a Seat correction: ' + fm.dataset.n,
        from_name: 'reveresociety.org', record: fm.dataset.k, government: fm.dataset.n, about: fm.about.value,
        what_it_should_say: fm.note.value, page: fm.link.value }) })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d.success) throw new Error('no');
        fm.innerHTML = '<p class="seat-fix-s">Thank you. We check every correction against the government’s own pages, and the card changes once it holds up.</p>';
      })
      .catch(function () { btn.disabled = false; say.textContent = 'It didn’t go through. Try again, or use the contact form.'; });
  });

  // ------------------------------------------------------------------ the AI step, now told exactly where to look
  var AIS = { chatgpt: 'https://chatgpt.com/?q=', claude: 'https://claude.ai/new?q=', grok: 'https://grok.com/?q=' };
  var aiPrompt = function (where, bodies) {
    var list = bodies.map(function (b) {
      var r = b.rec || [], parts = ['- ' + (r[1] || b.name) + ' (' + (r[0] || '').toLowerCase() + ')'];
      if (r[2]) parts.push('website ' + r[2]);
      if (r[3]) parts.push('agendas ' + r[3]);
      if (r[5]) parts.push('boards ' + r[5]);
      if (r[7]) parts.push('open seats ' + r[7].replace(/\/$/, '') + '/vacancies');
      return parts.join(', ');
    }).join('\n');
    return 'I live ' + where + '. These are the local governments over my address, with their official pages:\n' + list +
      '\n\nRead those pages and brief me on the next 30 days. Check today\'s date first.\n\n' +
      '**Meetings this month**\nThe next meeting of each body in the next 30 days, from posted agendas only, with the date, time, and place. Under each, the agenda items that raise taxes or fees, spend money or approve contracts, change zoning, or set police policy, one line each with the dollar amount where the agenda states it, and how to sign up to speak. If an agenda isn\'t posted yet, give the date and the page where it will be.\n\n' +
      '**Open seats**\nUp to five boards, commissions, or citizen committees of these bodies with a seat open now or a term ending in the next six months, from the official pages only. For each, what it decides, who can apply, the deadline, and the link to apply. Put first the seats anyone can apply for that oversee money, land, schools, policing, or taxes.\n\n' +
      '**This week**\nOne sentence on the best first move.\n\n' +
      'Every item needs a working link to the official page. Leave out anything you can\'t confirm. No opinions on politics or parties. Under 450 words, written for a phone, no tables, and no narration of your search.';
  };

  // ------------------------------------------------------------------ who represents the address (data/reps, seat_reps.py)
  var dkey = function (t) {          // the same key as seat_reps.py's dkey()
    return String(t || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').replace(/\b(district|and)\b/g, ' ').replace(/\b0+(\d)/g, '$1').replace(/\s+/g, '');
  };
  var LOWER = { CA: 'Assembly member', NY: 'Assembly member', NV: 'Assembly member', WI: 'Assembly member', NJ: 'Assembly member',
                MD: 'Delegate', VA: 'Delegate', WV: 'Delegate' };
  var showReps = function (reps, geos, approx) {
    var st = state.value, rows = [];
    var person = function (label, p, where) {
      var bits = [];
      if (p[2]) bits.push('<a href="tel:' + esc(p[2].replace(/[^\d+]/g, '')) + '">' + esc(p[2]) + '</a>');
      if (p[3]) bits.push('<a href="mailto:' + esc(p[3]) + '">Email</a>');
      return '<li class="seat-rep"><p class="seat-k">' + esc(label) + '</p><p class="seat-rep-n">' +
        (p[1] ? '<a href="' + esc(p[1]) + '" target="_blank" rel="noopener">' + esc(p[0]) + ICON + '<span class="visually-hidden"> (opens in a new tab)</span></a>' : esc(p[0])) +
        '</p>' + (where ? '<p class="seat-rep-d">' + esc(where) + '</p>' : '') + (bits.length ? '<p class="seat-rep-c">' + bits.join('') + '</p>' : '') + '</li>';
    };
    var empty = function (label, where) {
      return '<li class="seat-rep"><p class="seat-k">' + esc(label) + '</p><p class="seat-rep-d">No sitting member is listed for ' + esc(where) + '.</p></li>';
    };
    var chamber = function (geo, table, label) {
      if (!geo || /not defined/i.test(geo.NAME || '')) return;
      var k = dkey(geo.BASENAME || geo.NAME), ppl = table[k];
      if (!ppl) {                                   // Idaho and others seat members by A and B within a district
        ppl = [];
        Object.keys(table).forEach(function (x) { if (x.length === k.length + 1 && x.indexOf(k) === 0 && /[a-z]$/.test(x)) ppl = ppl.concat(table[x]); });
      }
      if (!ppl.length) { rows.push(empty(label, geo.NAME)); return; }
      ppl.forEach(function (p) { rows.push(person(label, p, geo.NAME)); });
    };
    if (geos) {
      chamber(pick(geos, /State Legislative Districts - Lower/)[0], reps.lower, LOWER[st] || 'State representative');
      chamber(pick(geos, /State Legislative Districts - Upper/)[0], reps.upper, 'State senator');
      var cd = pick(geos, /Congressional Districts/)[0];
      if (cd && !/not defined/i.test(cd.NAME || '')) {
        var n = /at large/i.test(cd.NAME) ? '0' : String(parseInt(cd.BASENAME, 10));
        var lab = (st === 'DC' || st === 'PR') ? (st === 'PR' ? 'Resident commissioner in Congress' : 'Delegate to Congress') : 'U.S. representative';
        var where = n === '0' ? (st === 'DC' || st === 'PR' ? '' : 'At large for ' + stName()) : 'Congressional district ' + n;
        (reps.house[n] || []).forEach(function (p) { rows.push(person(lab, p, where)); });
        if (!reps.house[n]) rows.push(empty(lab, where.toLowerCase()));
      }
    }
    reps.senate.forEach(function (p) { rows.push(person('U.S. senator', p, stName())); });
    if (!rows.length) return;
    leg.innerHTML = '<h2 class="seat-rep-h">Who represents you</h2>' +
      (approx && geos ? '<p class="seat-rep-note">The districts at the center of ' + esc(approx) + '. Give your street for your own.</p>' : '') +
      '<ul class="seat-reps" role="list">' + rows.join('') + '</ul>' +
      '<p class="seat-rep-foot"><a href="/have-your-say">The bills moving in ' + esc(stName()) + '</a> are on Have Your Say. Names come from Open States and the congress-legislators project and are updated every day.</p>';
    leg.hidden = false;
  };

  // ------------------------------------------------------------------ the lookup
  var status = out.querySelector('[data-seat-status]'), list = out.querySelector('[data-seat-list]'),
      where = out.querySelector('[data-seat-where]'), leg = out.querySelector('[data-seat-leg]'),
      more = out.querySelector('[data-seat-more]');
  var say = function (t) { status.textContent = t; status.hidden = !t; };

  var findTown = function (data, name) {
    var nm = norm(name).replace(/^(city|town|village|borough|township) of /, '').replace(/ (city|town|village|borough|township)$/, '');
    var hits = data.n.filter(function (x) { return x[0] === nm; });
    hits.sort(function (a, b) { return 'pmc'.indexOf(a[1].charAt(0)) - 'pmc'.indexOf(b[1].charAt(0)); });
    return hits[0];
  };

  var run = function () {
    var st = state.value, addr = clean(street.value), cityV = clean(city.value), zipV = clean(zip.value);
    down = false;
    out.hidden = false; list.innerHTML = ''; leg.hidden = true; more.hidden = true; more.open = false; where.textContent = '';
    var go = form.querySelector('.seat-go'); go.disabled = true; go.textContent = 'Looking up…';
    var settle = function () { go.disabled = false; go.textContent = 'Find my local governments'; };
    say('Looking up the governments over your address…');
    var dataP = getJSON('/data/seat/' + st + '.json');
    var place = cityV + ', ' + st + (zipV ? ' ' + zipV : '');
    var exact = false, near = '', pt = null, zctr = null, added = '';
    var repsP = getJSON('/data/reps/' + st + '.json').catch(function () { return null; });
    var geoP;
    if (addr) {
      var ask = function (line) {
        return census('onelineaddress', { address: line }).then(function (d) {
          var m = d && d.result && d.result.addressMatches;
          if (m && m.length) { exact = true; pt = m[0].coordinates; return m[0].geographies; }
          throw new Error('no match');
        });
      };
      // a suite or apartment number can trip the lookup
      var plain = clean(addr.replace(/[,\s]*(#|\b(suite|ste|unit|apt|apartment|floor|fl|rm|room)\b).*$/i, ''));
      geoP = ask(addr + ', ' + place).catch(function (e) {
        if (down || !plain || plain === addr) throw e;
        return ask(plain + ', ' + place);
      });
    } else geoP = Promise.reject(new Error('no street'));
    geoP = geoP.catch(function () {      // the ZIP's center, else the town's center
      var pt = zipV ? getJSON('/data/seat/zip/' + zipV.slice(0, 3) + '.json').then(function (z) {
        if (z[zipV]) { near = 'ZIP ' + zipV; zctr = z[zipV]; return z[zipV]; } throw new Error('zip');
      }) : Promise.reject(new Error('no zip'));
      pt = pt.catch(function () {
        return dataP.then(function (data) {
          var t = findTown(data, cityV);
          if (t) { near = cityV; return [t[2], t[3]]; }
          throw new Error('town');
        });
      });
      return pt.then(function (ll) {
        pt = { x: ll[1], y: ll[0] };
        return census('coordinates', { x: ll[1], y: ll[0] }).then(function (d) {
          if (d && d.result && d.result.geographies) return d.result.geographies;
          throw new Error('no geos');
        });
      });
    });
    Promise.all([dataP, geoP.then(function (g) { return { g: g }; }, function (e) { return { e: e }; })]).then(function (res) {
      var data = res[0], g = res[1].g, bodies = [];
      var add = function (id, name) {
        if (bodies.some(function (b) { return b.id === id; })) return;
        var rec = data.b[id];
        if (!rec && id.charAt(0) === 'm') return;      // a township with no government of its own
        if (rec && rec[0] === 'Town' && id.charAt(0) === 'm' && bodies.some(function (b) { return b.rec && b.rec[0] === 'Town' && b.rec[1] === rec[1]; })) return;
        bodies.push({ id: id, rec: rec, name: name });
      };
      if (g) {
        pick(g, /^Incorporated Places/).forEach(function (x) { add('p' + x.GEOID, x.BASENAME); });
        pick(g, /^County Subdivisions/).forEach(function (x) { add('m' + x.GEOID, x.BASENAME); });
        pick(g, /^Counties/).forEach(function (x) { if (data.b['c' + x.GEOID]) add('c' + x.GEOID, x.NAME); });
        pick(g, /School Districts/).forEach(function (x) { add('s' + x.GEOID, x.NAME); });
        if (!exact) {
          var named = findTown(data, cityV), zc = zctr;
          if (named && !bodies.some(function (b) { return b.id === named[1]; }) &&
              (!zc || Math.abs(zc[0] - named[2]) + Math.abs(zc[1] - named[3]) < 0.5)) {      // within about 25 miles
            bodies.unshift({ id: named[1], rec: data.b[named[1]], name: named[0] }); added = data.b[named[1]] ? data.b[named[1]][1] : cityV;
          }
        }
      } else {                           // the Census lookup is down: the town, its counties, and the districts based there
        var t = findTown(data, cityV);
        if (t) {
          add(t[1]);
          (data.p[t[1]] || []).forEach(function (c) { if (data.b[c]) add(c); });
        }
        var nm = norm(cityV);
        Object.keys(data.sc).forEach(function (s) { if (data.sc[s] === nm) add(s); });
        near = near || cityV;
      }
      if (exact) where.textContent = 'The governments over ' + addr + ', ' + cityV + ', ' + stName() + '.';
      else if (g) where.textContent = (addr ? 'The Census Bureau couldn’t place ' + addr + ', so these are the governments over the center of ' : 'The governments over the center of ') +
        (near || cityV) + (added ? ' and of ' + added : '') + ', ' + stName() + '. ' + (addr ? 'Check the street for a typo to get yours exactly.' : 'Add your street to get yours exactly.');
      else where.textContent = 'The governments of ' + cityV + ', ' + stName() + '. Give your street to place your address exactly.';
      settle();
      if (!bodies.length) {
        say('That town isn’t on the Census Bureau’s list for ' + stName() + '. Check the spelling, or give your ZIP or street.');
        return;
      }
      say('');
      if (window.rsCount) window.rsCount('seat-lookup', { state: st || '', exact: exact ? 'street' : 'town' });
      list.innerHTML = bodies.map(function (b) { return card(b.id, b.rec, b.name); }).join('');
      repsP.then(function (reps) {
        if (!reps) return;
        // members sit for the lines they were elected on until the new term starts (seat_reps.py sets reps.lines)
        var gp = (g && pt && reps.lines && reps.lines !== 'Current_Current') ?
          census('coordinates', { x: pt.x, y: pt.y, vintage: reps.lines }, 8000).then(function (d) { return (d && d.result && d.result.geographies) || g; }, function () { return g; }) :
          Promise.resolve(g);
        return gp.then(function (geos) { showReps(reps, geos, exact ? '' : (near || cityV)); });
      });
      var wh = 'in ' + place;   // the street address stays out of the assistant's link (no addresses in URLs)
      var p = aiPrompt(wh, bodies);
      more.querySelectorAll('[data-ai]').forEach(function (a) { a.href = AIS[a.getAttribute('data-ai')] + encodeURIComponent(p); });
      var copy = more.querySelector('[data-seat-copy]');
      copy.onclick = function () {
        if (navigator.clipboard) navigator.clipboard.writeText(p).then(function () {
          copy.textContent = 'Copied'; setTimeout(function () { copy.textContent = 'Copy the request'; }, 2000);
        }, function () {});
      };
      more.hidden = false;
      out.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, function () {
      settle();
      say('The lookup didn’t load. Check your connection and try again.');
    });
  };

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!ready()) { hint.hidden = false; (clean(city.value) ? state : city).focus(); return; }
    hint.hidden = true;
    var u = new URL(location.href);
    ['street', 'city', 'state', 'zip'].forEach(function (k) { u.searchParams.delete(k); });
    u.searchParams.set('city', clean(city.value)); u.searchParams.set('state', state.value);
    if (clean(zip.value)) u.searchParams.set('zip', clean(zip.value));
    history.replaceState(null, '', u);
    run();
  });
  if ((q.get('city') && q.get('state') || handed.city) && ready()) run();
})();
