// /answer: a member tapped I went or Not yet in a letter from the roll. The address carries the answer after the #
// (answer.letter.key.signature), this page hands it to the roll, and the roll marks it (answer_ in roll/Code.gs).
(function () {
  var q = function (s) { return document.querySelector(s); };
  var h = q('[data-ans-h]'), p = q('[data-ans-p]'), yes = q('[data-ans-yes]'), no = q('[data-ans-no]');
  if (!h) return;
  var say = function (a, b) { h.textContent = a; p.textContent = b; document.title = a.replace(/\.$/, '') + ' | The Revere Society'; };
  var lost = function () { say('That answer did not reach the roll.', 'Reply to the letter it came from, and we will mark it for you.'); };
  var bits = location.hash.slice(1).split('.');
  if (bits.length !== 4 || !/^(yes|no)$/.test(bits[0]) || !window.revereRoll) {
    say('This page opens from a letter.', 'Members reach it from the two buttons in the letters we send after they join.');
    return;
  }
  // a step is a title and a run of strings and [label, address] links
  var run = function (el, x) {
    (typeof x === 'string' ? [x] : x).forEach(function (t) {
      if (typeof t === 'string') { el.appendChild(document.createTextNode(t)); return; }
      if (!/^https:\/\/|^http:\/\//.test(t[1])) { el.appendChild(document.createTextNode(t[0])); return; }
      var a = document.createElement('a');
      a.href = t[1]; a.textContent = t[0];
      el.appendChild(a);
    });
  };
  window.revereRoll({ type: 'answer', a: bits[0], l: bits[1], k: bits[2], s: bits[3] }).then(function (r) {
    if (!r.member) { lost(); return; }
    if (bits[0] === 'yes') {
      say('You kept the watch.', 'It is marked beside your name on the roll.');
      if (r.ask) q('[data-ans-ask]').firstChild.nodeValue = r.ask;
      q('[data-ans-key]').value = bits[2];
      q('[data-ans-letter]').value = bits[1];
      yes.hidden = false;
      return;
    }
    say('The chair is still open.', 'Your answer is marked on the roll.');
    if (r.steps && r.steps.length) {
      var ul = q('[data-ans-steps]');
      ul.textContent = '';
      r.steps.slice(0, 3).forEach(function (s) {
        var li = document.createElement('li'), t = document.createElement('strong'), d = document.createElement('span');
        t.textContent = s[0]; run(d, s[1]);
        li.appendChild(t); li.appendChild(d); ul.appendChild(li);
      });
    }
    no.hidden = false;
  }).catch(lost);
})();
