// 페이지에서 GA4 이벤트를 보낼 때 쓰는 작은 도우미예요.
// 허용된 칸만 남기고, 구매와 체험 시작은 같은 브라우저에서 한 번만 보내요.
(function (root, factory) {
  var api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.bideasyGa4 = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  var REQUIRED = {
    sign_up: ["method"],
    login: ["method"],
    view_item_list: ["plan", "value", "currency"],
    begin_checkout: ["plan", "value", "currency"],
    add_payment_info: ["plan", "value", "currency"],
    purchase: ["transaction_id", "value", "plan", "currency", "is_trial"],
    trial_start: ["plan"],
    subscription_cancel: ["plan"]
  };
  var METHODS = { email: 1, kakao: 1, naver: 1 };
  var PLANS = { pro: 1, pro_plus: 1 };

  // 이벤트 이름과 칸을 받아, 보내도 되는 값만 돌려줘요. 틀리면 null.
  function buildEvent(name, params) {
    var required = REQUIRED[name];
    if (!required || !params || typeof params !== "object") return null;
    var cleaned = {};
    for (var i = 0; i < required.length; i++) {
      var key = required[i];
      var value = params[key];
      if (key === "method") {
        if (!METHODS[value]) return null;
        cleaned.method = value;
      } else if (key === "plan") {
        if (!PLANS[value]) return null;
        cleaned.plan = value;
      } else if (key === "value") {
        var won = asWon(value);
        if (won === null) return null;
        cleaned.value = won;
      } else if (key === "currency") {
        var currency = value === undefined ? "KRW" : value;
        if (currency !== "KRW") return null;
        cleaned.currency = "KRW";
      } else if (key === "transaction_id") {
        var id = asTransactionId(value);
        if (!id) return null;
        cleaned.transaction_id = id;
      } else if (key === "is_trial") {
        var bit = asBit(value);
        if (bit === null) return null;
        cleaned.is_trial = bit;
      }
    }
    return { name: name, params: cleaned };
  }

  // 이 주문번호로 구매 이벤트를 이미 보냈는지 보고, 처음이면 기억해요.
  // 입력: 주문번호, getItem/setItem 이 있는 저장소. 반환: 지금 보내야 하면 true.
  function purchaseOnce(transactionId, storage) {
    var id = asTransactionId(transactionId);
    if (!id || !storage) return false;
    var key = "bideasy_ga4_purchase:" + id;
    if (storage.getItem(key)) return false;
    storage.setItem(key, "1");
    return true;
  }

  // 체험 시작 이벤트를 이 브라우저에서 이미 보냈는지 보고, 처음이면 기억해요.
  // 입력: getItem/setItem 저장소. 반환: 지금 보내야 하면 true.
  function trialOnce(storage) {
    if (!storage) return false;
    var key = "bideasy_ga4_trial_start";
    if (storage.getItem(key)) return false;
    storage.setItem(key, "1");
    return true;
  }

  // gtag 가 있으면 이벤트를 보내요. 구매·체험 시작은 저장소에 없을 때만.
  // 입력: 이벤트 이름, 칸, 선택 저장소 또는 옵션({ event_callback, event_timeout, storage }). 반환: 실제로 보냈으면 true.
  function send(name, params, storage, options) {
    var store = storage;
    var opts = options;
    if (store && typeof store.getItem !== "function") {
      opts = store;
      store = opts.storage || null;
    }
    var built = buildEvent(name, params);
    if (!built) return false;
    store = store || browserStorage();
    if (name === "purchase" && !purchaseOnce(built.params.transaction_id, store)) return false;
    if (name === "trial_start" && !trialOnce(store)) return false;
    var payload = {};
    for (var key in built.params) payload[key] = built.params[key];
    payload.transport_type = "beacon";
    var cb = typeof opts === "function" ? opts : (opts && typeof opts.event_callback === "function" ? opts.event_callback : null);
    var called = false;
    function finish() {
      if (called) return;
      called = true;
      if (cb) cb();
    }
    if (cb) {
      payload.event_callback = finish;
      if (opts && typeof opts.event_timeout === "number" && opts.event_timeout > 0) {
        payload.event_timeout = opts.event_timeout;
      }
    }
    var host = typeof globalThis !== "undefined" ? globalThis : {};
    if (typeof host.gtag === "function") {
      host.gtag("event", built.name, payload);
    } else if (cb) {
      finish();
    }
    return true;
  }

  function asWon(value) {
    if (typeof value === "boolean") return null;
    if (typeof value === "number" && isFinite(value) && value >= 0 && Math.floor(value) === value) return value;
    if (typeof value === "string" && /^[0-9]+$/.test(value)) return Number(value);
    return null;
  }

  function asBit(value) {
    if (value === 1 || value === "1" || value === true) return 1;
    if (value === 0 || value === "0" || value === false) return 0;
    return null;
  }

  function asTransactionId(value) {
    if (typeof value !== "string") return null;
    if (!value || /\s|@/.test(value)) return null;
    return value;
  }

  function browserStorage() {
    try {
      if (typeof localStorage === "undefined") return null;
      localStorage.getItem("bideasy_ga4_purchase:");
      return localStorage;
    } catch (e) {
      return null;
    }
  }

  return { buildEvent: buildEvent, purchaseOnce: purchaseOnce, trialOnce: trialOnce, send: send };
});
