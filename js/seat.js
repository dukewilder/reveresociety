/* Take a Seat: builds the open-seat search prompt from the reader's address and opens it in the AI they pick.
   Nothing typed here leaves the device except in the link the reader opens. */
(function () {
  var root = document.querySelector('[data-seat]');
  if (!root) return;
  var TEMPLATE = "Search the web and brief me on where I can get a seat at the table in my local government. I live {WHERE}. I have never served on a board before.\n\nCheck every appointed body over my address: city boards and commissions; county boards; school district citizen committees (bond oversight, budget, facilities, health advisory); community college, hospital, transit and toll authorities; the board that hears property tax appeals; regional councils; and state boards open to residents. Citizen advisory and oversight committees matter most, because ordinary residents get appointed to them. Search the school district's own site for its citizen committees and their vacancies, by name. Those are often the best first seats.\n\nUse official government pages. Check today's date and report only current seats and meetings. Every item needs a working link to the official page. If you can't confirm something, leave it out. Don't write \"not found\" or list what you checked. No opinions on politics or parties.\n\nRank open seats this way. Put first the seats anyone can apply for, with no special credentials and a modest time commitment, on bodies that oversee real money, land, schools, policing or taxes. Put seats that need credentials, notarized forms, interviews or full-time hours after those. Name the dollar amount the body controls or oversees whenever an official page states it. If it oversees more than one bond or fund, give the newest or largest. If no official page states an amount, leave it out without comment. List every seat that fits the first rank before any seat that needs credentials. Name a specific board, never a general application portal. List a seat only when an official page shows a vacancy, an open application period or a term ending soon.\n\nDon't narrate your search. Answer in this format, under 350 words, with no tables, written for a phone. Start with the first heading, with no intro line.\n\n**Who represents you**\nOne line each for my city or town council member, county board member and school board member, linked, for my exact address. Use the official district lookup or map to place it. Give one name per office. If you can't place my address, give that office's lookup link instead of guessing.\n\n**Apply now**\n3 open seats if that many exist. A seat with a deadline in the next 30 days belongs here. For each:\n**[Board](link)** · deadline or \"open until filled\" · mark ★ Good first seat only if it meets every part of the first-rank rule above\nWhat it controls, with the dollar amount if known.\nWho can apply and the time it takes, in one line.\nHow to apply, in one line. [Apply](link)\n\n**Opening soon**\nUp to 2 seats opening in the next six months, each with a date and a link, in the same format. If a newly elected council member, commissioner or trustee takes office in that window, list it here, because new officials appoint their own board members. Skip this section if nothing is confirmed.\n\n**Show up**\nTwo meetings, the ones most worth attending in the next month, from posted agendas only: date, time, place, and the agenda item that decides money, appointments or policy. [Agenda](link)\n\n**This week**\nOne sentence on the single best first move.\n\nEnd with: \"Want me to draft your application or an email to the official who appoints it?\"";
  var AIS = { chatgpt: 'https://chatgpt.com/?q=', claude: 'https://claude.ai/new?q=', grok: 'https://grok.com/?q=' };
  var f = function (id) { return document.getElementById(id); };
  var street = f('seat-street'), city = f('seat-city'), state = f('seat-state'), zip = f('seat-zip');
  var hint = root.querySelector('[data-seat-hint]'), copyBtn = root.querySelector('[data-seat-copy]');
  var q = new URLSearchParams(location.search);
  if (q.get('city')) city.value = q.get('city');
  if (q.get('zip') && /^\d{5}$/.test(q.get('zip'))) zip.value = q.get('zip');
  if (q.get('state')) state.value = q.get('state').toUpperCase();
  var clean = function (s) { return s.replace(/\s+/g, ' ').trim(); };
  // the city and state every tool shares, kept on this device (Dylan, December 17, 2026)
  var area = {}; try { area = JSON.parse(localStorage.getItem('revere-area') || '{}') || {}; } catch (e) {}
  if (!city.value && area.city) city.value = area.city;
  if (!state.value && area.state) state.value = area.state;
  var keep = function () { try { area.city = clean(city.value); area.state = state.value; localStorage.setItem('revere-area', JSON.stringify(area)); } catch (e) {} };
  city.addEventListener('input', keep); state.addEventListener('change', keep);
  var ready = function () { return clean(city.value) && state.value; };
  var prompt = function () {
    var st = state.options[state.selectedIndex].text, place = clean(city.value) + ', ' + st + (clean(zip.value) ? ' ' + clean(zip.value) : '');
    var where = clean(street.value) ? 'at ' + clean(street.value) + ', ' + place : 'in ' + place;
    return TEMPLATE.replace('{WHERE}', where);
  };
  var update = function () {
    var ok = ready();
    root.querySelectorAll('[data-ai]').forEach(function (a) {
      if (ok) { a.href = AIS[a.getAttribute('data-ai')] + encodeURIComponent(prompt()); a.removeAttribute('aria-disabled'); }
      else { a.removeAttribute('href'); a.setAttribute('aria-disabled', 'true'); }
    });
    copyBtn.disabled = !ok;
    if (ok) hint.hidden = true;
  };
  [street, city, state, zip].forEach(function (el) { el.addEventListener('input', update); el.addEventListener('change', update); });
  root.querySelectorAll('[data-ai]').forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (!ready()) { e.preventDefault(); hint.hidden = false; (clean(city.value) ? state : city).focus(); }
    });
  });
  root.addEventListener('click', function (e) {
    if (!ready() && e.target.closest('[data-seat-actions]') && e.target.closest('[aria-disabled], [disabled]')) { hint.hidden = false; }
  });
  copyBtn.addEventListener('click', function () {
    if (!ready()) return;
    var done = function () { copyBtn.textContent = 'Copied'; setTimeout(function () { copyBtn.textContent = 'Copy the prompt'; }, 2000); };
    if (navigator.clipboard) navigator.clipboard.writeText(prompt()).then(done, function () {});
  });
  update();
})();
