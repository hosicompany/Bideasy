// ga4.js 가 이벤트 칸을 지키고, 구매는 한 번만 보내는지 확인해요.
const assert = require("assert");
const ga4 = require("./ga4.js");

function memory() {
  const data = {};
  return {
    getItem(key) { return Object.prototype.hasOwnProperty.call(data, key) ? data[key] : null; },
    setItem(key, value) { data[key] = String(value); },
  };
}

const cases = [
  ["sign_up", { method: "email" }, { method: "email" }],
  ["login", { method: "kakao" }, { method: "kakao" }],
  ["view_item_list", { plan: "pro", value: 19900, currency: "KRW" }, { plan: "pro", value: 19900, currency: "KRW" }],
  ["view_item_list", { plan: "pro_plus", value: "39900" }, { plan: "pro_plus", value: 39900, currency: "KRW" }],
  ["begin_checkout", { plan: "pro", value: 19900, currency: "KRW" }, { plan: "pro", value: 19900, currency: "KRW" }],
  ["add_payment_info", { plan: "pro_plus", value: 383000, currency: "KRW" }, { plan: "pro_plus", value: 383000, currency: "KRW" }],
  ["purchase", {
    transaction_id: "tx_0123456789abcdef0123",
    value: 19900,
    plan: "pro",
    currency: "KRW",
    is_trial: 1,
    email: "a@b.com",
    name: "홍길동",
    phone: "01012345678",
    business_number: "123-45-67890",
  }, {
    transaction_id: "tx_0123456789abcdef0123",
    value: 19900,
    plan: "pro",
    currency: "KRW",
    is_trial: 1,
  }],
  ["trial_start", { plan: "pro" }, { plan: "pro" }],
  ["subscription_cancel", { plan: "pro_plus" }, { plan: "pro_plus" }],
];

for (const [name, input, expected] of cases) {
  const built = ga4.buildEvent(name, input);
  assert.deepStrictEqual(built, { name, params: expected });
  const blob = JSON.stringify(built);
  assert.equal(blob.includes("@"), false);
  assert.equal(blob.includes("홍길동"), false);
  assert.equal(blob.includes("01012345678"), false);
  assert.equal(blob.includes("123-45-67890"), false);
}

assert.equal(ga4.buildEvent("sign_up", { method: "a@b.com" }), null);
assert.equal(ga4.buildEvent("purchase", { transaction_id: "a@b.com", value: 1, plan: "pro", currency: "KRW", is_trial: 0 }), null);
assert.equal(ga4.buildEvent("begin_checkout", { plan: "free", value: 0, currency: "KRW" }), null);
assert.equal(ga4.buildEvent("login", { method: "email", email: "a@b.com" }).params.email, undefined);

const store = memory();
const id = "tx_fedcba9876543210abcd";
assert.equal(ga4.purchaseOnce(id, store), true);
assert.equal(ga4.purchaseOnce(id, store), false);
assert.equal(ga4.trialOnce(store), true);
assert.equal(ga4.trialOnce(store), false);

const seen = [];
global.gtag = (kind, name, params) => seen.push({ kind, name, params });
const sendStore = memory();
assert.equal(ga4.send("purchase", {
  transaction_id: id,
  value: 39900,
  plan: "pro_plus",
  currency: "KRW",
  is_trial: 0,
  email: "secret@bideasy.kr",
}, sendStore), true);
assert.equal(ga4.send("purchase", {
  transaction_id: id,
  value: 39900,
  plan: "pro_plus",
  currency: "KRW",
  is_trial: 0,
}, sendStore), false);
assert.equal(seen.length, 1);
assert.equal(seen[0].name, "purchase");
assert.equal(seen[0].params.email, undefined);
assert.equal(JSON.stringify(seen[0].params).includes("@"), false);
assert.equal(sendStore.getItem("bideasy_ga4_purchase:" + id), "1");

// event_callback 지원: gtag 호출 시 1회만 실행되고, gtag 없으면 즉시 실행된다.
let cbCount = 0;
let capturedCb = null;
global.gtag = (kind, name, params) => {
  seen.push({ kind, name, params });
  capturedCb = params.event_callback;
};
assert.equal(ga4.send("login", { method: "kakao" }, { event_callback: () => { cbCount += 1; }, event_timeout: 1200 }), true);
assert.equal(typeof capturedCb, "function");
assert.equal(cbCount, 0);
capturedCb();
capturedCb();
assert.equal(cbCount, 1);

// gtag가 없으면 event_callback이 즉시 1회 호출된다.
let missingGtagCb = 0;
delete global.gtag;
assert.equal(ga4.send("sign_up", { method: "naver" }, { event_callback: () => { missingGtagCb += 1; } }), true);
assert.equal(missingGtagCb, 1);

console.log("ga4 client ok");
