// Form settings for reveresociety.org.
// A Web3Forms access key is public by design, and it sends submissions only to the inbox it was made for.
window.REVERE_FORMS_KEY = "d61fc8e5-20a8-4da2-b646-47473bc7dfe4";

// The member roll's web app.
window.REVERE_ROLL_URL = "https://script.google.com/macros/s/AKfycbxxeDN_DIK0jOzxZZArPSzg22FGWxG_XiD67aD8TpgBiJuZ2KbkmGMBDovWxY-_3R--Qg/exec";

// The shop. Products, prices and photos come live from Fourthwall's Storefront API, and checkout is Fourthwall's.
// A storefront token is public by design: it can read the shop and build a cart, and nothing else.
// order: the shop's products in the order the page shows them. Products marked public in Fourthwall
// appear on their own; the list keeps the order and covers products still hidden (shown only with ?preview).
window.REVERE_SHOP = {
  token: "ptkn_b8209e27-2a35-4e08-ac29-a9c65bad388b",
  api: "https://storefront-api.fourthwall.com/v1",
  checkout: "https://the-revere-society-shop.fourthwall.com",
  currency: "USD",
  order: ["the-revere-society-tee-2", "the-revere-society-polo-2", "the-revere-society-sweatshirt", "the-revere-society-cap",
          "the-revere-society-beanie", "the-revere-society-business-cards", "the-revere-society-flyers", "the-revere-society-sticker"]
};

// The action counter (counter/worker.js, a Cloudflare Worker). Empty turns counting off.
// It receives an event name and a few fixed labels (a state code, a kind), never anything a reader typed.
window.REVERE_COUNT_URL = "https://revere-counter.reveresoc.workers.dev/";
