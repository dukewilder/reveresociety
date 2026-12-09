// The Revere Society. The shop: products, prices and photos come live from Fourthwall's Storefront API,
// the cart is a Fourthwall cart kept by id in this browser, and checkout is Fourthwall's own page.
// Fourthwall never tells this page that an order went through, and a paid cart keeps its items, so the
// cart is let go the moment the shopper leaves for checkout. Coming back with the browser's Back button
// means checkout was not finished, so that one way back brings the cart back; any other return starts empty.
// Until a product is public in Fourthwall it shows only with ?preview in the address.
(function () {
  var S = window.REVERE_SHOP, root = document.querySelector('[data-shop]');
  if (!S || !root) { return; }
  var PREVIEW = /[?&]preview\b/.test(location.search);
  var KEY = 'revere-cart-v2', OUT = 'revere-cart-checkout';
  var grid = root.querySelector('[data-shop-grid]'), note = root.querySelector('[data-shop-note]');
  var pd = document.getElementById('shop-product'), cd = document.getElementById('shop-cart');
  var cartBtns = Array.prototype.slice.call(document.querySelectorAll('[data-cart-open]'));
  var products = [], cart = null;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function money(v) { return '$' + (Math.round(v * 100) % 100 ? v.toFixed(2) : String(Math.round(v))); }
  function text(html) { var d = document.createElement('div'); d.innerHTML = html || ''; return (d.textContent || '').trim(); }
  function url(path, extra) { return S.api + path + (path.indexOf('?') < 0 ? '?' : '&') + 'storefront_token=' + S.token + '&currency=' + S.currency + (extra || ''); }
  function api(path, body) {
    var o = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {};
    return fetch(url(path), o).then(function (r) { if (!r.ok) { var e = new Error(r.status); e.status = r.status; throw e; } return r.json(); });
  }
  function store(k, v) { try { if (v === undefined) { return localStorage.getItem(k); } if (v) { localStorage.setItem(k, v); } else { localStorage.removeItem(k); } } catch (e) { return null; } }
  function saved(v) { return store(KEY, v); }
  // carts kept before December 9, 2026 may already have been paid for, so they are let go once
  if (store('revere-cart')) { store('revere-cart', null); }

  // the cart handed to checkout: kept only if the shopper comes straight back with Back
  function leaveForCheckout() { if (cart && cart.id) { store(OUT, cart.id); saved(null); } }
  function cameBack(back) {
    var out = store(OUT); if (!out) { return false; }
    store(OUT, null);
    if (back && !saved()) { saved(out); return true; }
    if (!back && cart && cart.id === out) { cart = null; }
    return false;
  }
  function wentBack() {
    var n = window.performance && performance.getEntriesByType && performance.getEntriesByType('navigation')[0];
    return !!(n && n.type === 'back_forward');
  }
  cameBack(wentBack());

  // an option's label: sizes stay as they are; packs read "Pack of 50"
  function optName(v) {
    var n = (v.attributes && v.attributes.size && v.attributes.size.name) || v.name || '';
    var m = /^(\d[\d,]*)(?:\s*pieces)?$/i.exec(n.trim());
    return m ? 'Pack of ' + m[1] : n;
  }
  function isPack(p) { return p.variants.some(function (v) { return /^Pack of/.test(optName(v)); }); }
  function single(p) { return p.variants.length === 1; }
  function lowest(p) { return Math.min.apply(null, p.variants.map(function (v) { return v.unitPrice.value; })); }
  function priceLabel(p) {
    var lo = lowest(p), hi = Math.max.apply(null, p.variants.map(function (v) { return v.unitPrice.value; }));
    return (lo === hi ? '' : 'From ') + money(lo);
  }
  function img(p, i) { var im = p.images[i || 0]; return im ? im.url : ''; }

  // ------------------------------------------------------------ the products
  function load() {
    var bySlug = {};
    var fails = 0;
    var list = api('/collections/all/products', null).then(function (j) { return j.results || []; }).catch(function () { fails++; return []; });
    var named = Promise.all((S.order || []).map(function (s) {
      return api('/products/' + s).catch(function () { fails++; return null; });
    }));
    return Promise.all([list, named]).then(function (r) {
      if (fails > (S.order || []).length) { throw new Error('offline'); }
      // the collection lists only public products and refreshes sooner than a product looked up by its address
      r[0].concat(r[1]).forEach(function (p) { if (p && !bySlug[p.slug]) { bySlug[p.slug] = p; } });
      var order = (S.order || []).concat(r[0].map(function (p) { return p.slug; }));
      var seen = {};
      products = order.filter(function (s) { if (seen[s] || !bySlug[s]) { return false; } seen[s] = 1; return true; })
        .map(function (s) { return bySlug[s]; })
        .filter(function (p) { return p.access && (p.access.type === 'PUBLIC' || (PREVIEW && p.access.type === 'HIDDEN')); });
    });
  }

  function render() {
    if (!products.length) {
      grid.innerHTML = '';
      note.textContent = 'The shop opens soon.';
      note.hidden = false;
      return;
    }
    note.hidden = !PREVIEW;
    if (PREVIEW) { note.textContent = 'Preview. Products not yet in the shop are shown here and nowhere else.'; }
    grid.innerHTML = products.map(function (p, i) {
      var soldOut = p.state && p.state.type === 'SOLD_OUT';
      return '<li class="shop-item"><button class="shop-card" type="button" data-open="' + i + '"' + (soldOut ? ' disabled' : '') + '>' +
        '<span class="shop-img"><img src="' + esc(img(p)) + '" alt="' + esc(p.name) + '" loading="lazy" width="768" height="1024"></span>' +
        '<span class="shop-name">' + esc(p.name.replace(/^The Revere Society\s+/, '')) + '</span>' +
        '<span class="shop-price">' + (soldOut ? 'Sold out' : esc(priceLabel(p))) + '</span></button></li>';
    }).join('');
  }

  // ------------------------------------------------------------ one product
  var current = null;
  function openProduct(i) {
    var p = products[i]; current = p;
    var imgs = p.images.slice(0, 6);
    var opts = single(p) ? '' :
      '<fieldset class="shop-opts"><legend class="kicker">' + (isPack(p) ? 'Pack' : 'Size') + '</legend><div class="shop-opt-row">' +
      p.variants.map(function (v, k) {
        var out = v.stock && v.stock.type === 'LIMITED' && !v.stock.inStock;
        return '<label class="shop-opt"><input type="radio" name="shop-v" value="' + k + '"' + (out ? ' disabled' : '') + '>' +
          '<span>' + esc(optName(v)) + (isPack(p) ? ' <em>' + esc(money(v.unitPrice.value)) + '</em>' : '') + '</span></label>';
      }).join('') + '</div></fieldset>';
    pd.querySelector('[data-pd]').innerHTML =
      '<div class="pd-gallery"><div class="pd-main"><img src="' + esc(img(p)) + '" alt="' + esc(p.name) + '" data-pd-main></div>' +
      (imgs.length > 1 ? '<ul class="pd-thumbs" role="list">' + imgs.map(function (im, k) {
        return '<li><button type="button" data-thumb="' + k + '"' + (k ? '' : ' aria-current="true"') + ' aria-label="Photo ' + (k + 1) + ' of ' + imgs.length + '">' +
          '<img src="' + esc(im.url) + '" alt="" loading="lazy"></button></li>';
      }).join('') + '</ul>' : '') + '</div>' +
      '<div class="pd-info"><h2 id="pd-h">' + esc(p.name) + '</h2>' +
      '<p class="pd-price" data-pd-price>' + esc(priceLabel(p)) + '</p>' +
      '<p class="pd-desc">' + esc(text(p.description)) + '</p>' + opts +
      '<div class="pd-buy"><label class="pd-qty"><span class="kicker">Quantity</span><input type="number" min="1" max="99" value="1" inputmode="numeric" data-qty></label>' +
      '<button class="btn" type="button" data-add' + (single(p) ? '' : ' disabled') + '>' + (single(p) ? 'Add to cart' : (isPack(p) ? 'Choose a pack' : 'Choose a size')) + '</button></div>' +
      '<p class="pd-msg" data-pd-msg role="status" aria-live="polite"></p>' +
      '<p class="pd-small">Made when you order it and shipped by Fourthwall. Shipping is added at checkout.</p></div>';
    pd.showModal();
  }

  pd.addEventListener('click', function (e) {
    var t = e.target.closest('[data-thumb]');
    if (t) {
      var k = +t.getAttribute('data-thumb');
      pd.querySelector('[data-pd-main]').src = current.images[k].url;
      Array.prototype.forEach.call(pd.querySelectorAll('[data-thumb]'), function (b) { b.removeAttribute('aria-current'); });
      t.setAttribute('aria-current', 'true');
      return;
    }
    if (e.target.closest('[data-close]') || e.target === pd) { pd.close(); return; }
    if (e.target.closest('[data-add]')) { add(); }
  });
  pd.addEventListener('change', function (e) {
    if (e.target.name !== 'shop-v') { return; }
    var v = current.variants[+e.target.value];
    pd.querySelector('[data-pd-price]').textContent = money(v.unitPrice.value);
    var b = pd.querySelector('[data-add]'); b.disabled = false; b.textContent = 'Add to cart';
  });

  function chosen() {
    if (single(current)) { return current.variants[0]; }
    var r = pd.querySelector('input[name="shop-v"]:checked');
    return r ? current.variants[+r.value] : null;
  }

  function add() {
    var v = chosen(); if (!v) { return; }
    var q = Math.max(1, Math.min(99, parseInt(pd.querySelector('[data-qty]').value, 10) || 1));
    var b = pd.querySelector('[data-add]'), msg = pd.querySelector('[data-pd-msg]');
    b.disabled = true; msg.textContent = 'Adding…';
    var items = [{ variantId: v.id, quantity: q }];
    var id = saved();
    var go = id ? api('/carts/' + id + '/add', { items: items }).catch(function (e) {
      if (e.status === 404 || e.status === 400) { saved(null); return api('/carts', { items: items }); }
      throw e;
    }) : api('/carts', { items: items });
    go.then(function (c) {
      cart = c; saved(c.id); paintCount();
      msg.innerHTML = 'Added to your cart. <button type="button" class="link" data-cart-open>View cart</button>';
      b.disabled = false;
    }).catch(function () { msg.textContent = 'That did not go through. Try again in a moment.'; b.disabled = false; });
  }

  // ------------------------------------------------------------ the cart
  function count() { return cart && cart.items ? cart.items.reduce(function (n, it) { return n + it.quantity; }, 0) : 0; }
  function paintCount() {
    var n = count();
    cartBtns.forEach(function (b) { var c = b.querySelector('[data-cart-count]'); if (c) { c.textContent = n; } b.hidden = !n && !PREVIEW && !products.length; });
  }
  function fetchCart() {
    var id = saved(); if (!id) { return Promise.resolve(); }
    return api('/carts/' + id).then(function (c) { cart = c; }).catch(function (e) { if (e.status === 404) { saved(null); cart = null; } });
  }

  function paintCart() {
    var box = cd.querySelector('[data-cd]');
    var items = (cart && cart.items) || [];
    if (!items.length) {
      box.innerHTML = '<p class="cd-empty">Your cart is empty.</p>';
      return;
    }
    var total = 0;
    box.innerHTML = '<ul class="cd-items" role="list">' + items.map(function (it) {
      var v = it.variant, line = v.unitPrice.value * it.quantity; total += line;
      var name = (v.product && v.product.name) || v.name, opt = optName(v);
      var pic = (v.images && v.images[0] && v.images[0].url) || '';
      return '<li class="cd-item" data-vid="' + esc(v.id) + '">' + (pic ? '<img src="' + esc(pic) + '" alt="" loading="lazy">' : '<span></span>') +
        '<div><p class="cd-name">' + esc(name.replace(/^The Revere Society\s+/, '')) + '</p>' +
        (opt && opt !== 'One size' ? '<p class="cd-opt">' + esc(opt) + '</p>' : '') +
        '<div class="cd-qty"><button type="button" data-step="-1" aria-label="One fewer">−</button><span aria-live="polite">' + it.quantity + '</span>' +
        '<button type="button" data-step="1" aria-label="One more">+</button><button type="button" class="link" data-remove>Remove</button></div></div>' +
        '<p class="cd-line">' + esc(money(line)) + '</p></li>';
    }).join('') + '</ul>' +
      '<div class="cd-foot"><p class="cd-total"><span>Subtotal</span><span>' + esc(money(total)) + '</span></p>' +
      '<p class="pd-small">Shipping and any sales tax are added at checkout, on Fourthwall’s secure page.</p>' +
      '<a class="btn" href="' + esc(S.checkout + '/checkout/?cartCurrency=' + S.currency + '&cartId=' + encodeURIComponent(cart.id)) + '" data-checkout>Check out</a></div>';
  }

  function openCart() {
    if (pd.open) { pd.close(); }
    paintCart(); cd.showModal();
    fetchCart().then(function () { paintCart(); paintCount(); });
  }

  document.addEventListener('click', function (e) {
    if (e.target.closest('[data-shop-retry]')) { location.reload(); return; }
    if (e.target.closest('[data-cart-open]')) { e.preventDefault(); openCart(); return; }
    var o = e.target.closest('[data-open]');
    if (o) { openProduct(+o.getAttribute('data-open')); }
  });
  cd.addEventListener('click', function (e) {
    if (e.target.closest('[data-close]') || e.target === cd) { cd.close(); return; }
    if (e.target.closest('[data-checkout]')) { leaveForCheckout(); return; }
    var li = e.target.closest('[data-vid]'); if (!li || !cart) { return; }
    var vid = li.getAttribute('data-vid');
    var it = cart.items.filter(function (x) { return x.variant.id === vid; })[0]; if (!it) { return; }
    var step = e.target.closest('[data-step]'), rm = e.target.closest('[data-remove]');
    if (!step && !rm) { return; }
    var q = rm ? 0 : it.quantity + +step.getAttribute('data-step');
    li.classList.add('is-busy');
    var call = q <= 0 ? api('/carts/' + cart.id + '/remove', { items: [{ variantId: vid }] })
      : api('/carts/' + cart.id + '/change', { items: [{ variantId: vid, quantity: Math.min(q, 99) }] });
    call.then(function (c) { cart = c; paintCart(); paintCount(); }).catch(function () { li.classList.remove('is-busy'); });
  });

  // a page brought back whole from the browser's memory: Back keeps the cart, as above
  window.addEventListener('pageshow', function (e) {
    if (!e.persisted) { return; }
    cameBack(true);
    if (cd.open) { cd.close(); }
    fetchCart().then(paintCount);
  });

  load().then(render).catch(function () {
    note.innerHTML = 'The shop could not load just now. <button type="button" class="link" data-shop-retry>Try again</button>';
    note.hidden = false;
  }).then(fetchCart).then(paintCount);
})();
