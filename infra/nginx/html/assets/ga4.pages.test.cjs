// account.html·index.html 인라인 스크립트를 node vm 으로 직접 실행해
// 해지 흐름(ReferenceError 방지)·소셜 콜백 이동 대기·결제 쿼리 정리를 검증해요.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const HTML_DIR = path.resolve(__dirname, "..");
const GA4_SRC = fs.readFileSync(path.join(__dirname, "ga4.js"), "utf8");
const ACCOUNT_HTML = fs.readFileSync(path.join(HTML_DIR, "account.html"), "utf8");
const INDEX_HTML = fs.readFileSync(path.join(HTML_DIR, "index.html"), "utf8");

function extractScript(html, needle) {
  const re = /<script>([\s\S]*?)<\/script>/g;
  let m;
  while ((m = re.exec(html)) !== null) {
    if (m[1].includes(needle)) return m[1];
  }
  throw new Error("inline script not found: " + needle);
}

const ACCOUNT_SCRIPT = extractScript(ACCOUNT_HTML, "BD.mountNav('account')");
const INDEX_OAUTH_SCRIPT = extractScript(INDEX_HTML, "BIDEASY_TOKEN");

function createMemoryStorage(initial = {}) {
  const data = Object.assign({}, initial);
  return {
    getItem(k) { return Object.prototype.hasOwnProperty.call(data, k) ? data[k] : null; },
    setItem(k, v) { data[k] = String(v); },
    removeItem(k) { delete data[k]; },
    _data: data,
  };
}

async function flushMicrotasks(rounds = 8) {
  for (let i = 0; i < rounds; i++) {
    await new Promise((resolve) => setImmediate(resolve));
  }
}

function runAccountPage({ tier = "pro", newlyCancelled = true, search = "", storage = createMemoryStorage() } = {}) {
  let autoRenew = true;
  let subCalls = 0;
  let cancelCalls = 0;
  const toasts = [];
  const gaEvents = [];
  const replaceStates = [];

  function makeEl(id) {
    const listeners = {};
    const spanStub = {
      insertAdjacentHTML() {},
      lastChild: { textContent: "" },
    };
    return {
      id,
      innerHTML: "",
      style: {},
      firstChild: { textContent: "" },
      addEventListener(type, fn) {
        listeners[type] = listeners[type] || [];
        listeners[type].push(fn);
      },
      querySelector() { return spanStub; },
      _listeners: listeners,
    };
  }

  const elements = {
    "pay-result": makeEl("pay-result"),
    "sub-card": makeEl("sub-card"),
    profile: makeEl("profile"),
    notif: makeEl("notif"),
    account: makeEl("account"),
    edit: makeEl("edit"),
    logoutbtn: makeEl("logoutbtn"),
    pwbtn: makeEl("pwbtn"),
  };

  let cancelBtn = null;
  const subCard = elements["sub-card"];
  Object.defineProperty(subCard, "innerHTML", {
    get() { return this._html || ""; },
    set(val) {
      this._html = String(val);
      cancelBtn = this._html.includes('id="btn-cancel"') ? makeEl("btn-cancel") : null;
    },
  });

  const locationObj = {
    pathname: "/account",
    search,
    hash: "",
    href: "/account" + search,
  };

  const sandbox = {
    URLSearchParams,
    Headers,
    Date,
    Number,
    String,
    Math,
    Object,
    Array,
    JSON,
    Error,
    encodeURIComponent,
    localStorage: storage,
    location: locationObj,
    history: {
      replaceState(_state, _title, url) {
        replaceStates.push(url);
        const [p, rest = ""] = String(url).split("?");
        locationObj.pathname = p;
        locationObj.search = rest ? "?" + rest : "";
      },
    },
    confirm: () => true,
    gtag(kind, name, params) {
      gaEvents.push({ kind, name, params });
    },
    BD: {
      API_BASE: "https://api.test/api/v1",
      mountNav() {},
      getToken: () => "fake-jwt",
      toast(msg, kind) { toasts.push([msg, kind]); },
      icon: () => "",
    },
    document: {
      getElementById(id) {
        if (id === "btn-cancel") return cancelBtn;
        return elements[id] || null;
      },
      querySelectorAll() { return []; },
      createElement: () => makeEl("div"),
      body: { appendChild() {}, removeChild() {} },
    },
    fetch: async (url, init = {}) => {
      const ok = (body) => ({
        ok: true,
        status: 200,
        json: async () => body,
        text: async () => JSON.stringify(body),
      });
      if (url.endsWith("/users/me")) {
        return ok({ email: "buyer@example.com", social_provider: null });
      }
      if (url.endsWith("/payments/subscription")) {
        subCalls += 1;
        return ok({
          tier,
          is_trial: false,
          is_active: true,
          billing_cycle: "monthly",
          expires_at: "2027-01-01T00:00:00Z",
          winback_eligible: false,
          winback_discount_pct: 50,
        });
      }
      if (url.endsWith("/payments/billing")) {
        return ok({ auto_renew: autoRenew, billing_cycle: "monthly", card: "신한 ****1234" });
      }
      if (url.endsWith("/payments/subscribe/cancel") && init.method === "POST") {
        cancelCalls += 1;
        autoRenew = false;
        return ok({ success: true, newly_cancelled: newlyCancelled });
      }
      throw new Error("unexpected fetch: " + url);
    },
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;

  const ctx = vm.createContext(sandbox);
  vm.runInContext(GA4_SRC, ctx, { filename: "ga4.js" });
  vm.runInContext(ACCOUNT_SCRIPT, ctx, { filename: "account.html" });

  return {
    toasts,
    gaEvents,
    replaceStates,
    storage,
    locationObj,
    getSubCardHtml: () => subCard.innerHTML,
    getSubCalls: () => subCalls,
    getCancelCalls: () => cancelCalls,
    async clickCancel() {
      assert.ok(cancelBtn, "btn-cancel should be rendered");
      const handlers = cancelBtn._listeners.click || [];
      assert.equal(handlers.length, 1);
      await handlers[0]();
      await flushMicrotasks();
    },
  };
}

test("account.html: cancelSubscription with newly_cancelled=true succeeds without ReferenceError and sends subscription_cancel once", async () => {
  const page = runAccountPage({ tier: "pro", newlyCancelled: true });
  await flushMicrotasks();

  assert.equal(page.getSubCalls(), 1);
  assert.ok(page.getSubCardHtml().includes("ON"));

  await page.clickCancel();

  assert.equal(page.getCancelCalls(), 1);
  assert.deepEqual(page.toasts, [["자동 갱신을 해지했어요", undefined]]);
  assert.equal(page.getSubCalls(), 2, "loadSubscription should refresh subscription card");
  assert.ok(page.getSubCardHtml().includes("해지됨"));

  const cancelEvents = page.gaEvents.filter((e) => e.name === "subscription_cancel");
  assert.equal(cancelEvents.length, 1);
  assert.equal(cancelEvents[0].params.plan, "pro");
});

test("account.html: cancelSubscription sends pro_plus plan for Pro+ subscriber", async () => {
  const page = runAccountPage({ tier: "pro_plus", newlyCancelled: true });
  await flushMicrotasks();
  await page.clickCancel();

  assert.deepEqual(page.toasts, [["자동 갱신을 해지했어요", undefined]]);
  const cancelEvents = page.gaEvents.filter((e) => e.name === "subscription_cancel");
  assert.equal(cancelEvents.length, 1);
  assert.equal(cancelEvents[0].params.plan, "pro_plus");
});

test("account.html: cancelSubscription with newly_cancelled=false skips subscription_cancel event", async () => {
  const page = runAccountPage({ tier: "pro", newlyCancelled: false });
  await flushMicrotasks();
  await page.clickCancel();

  assert.deepEqual(page.toasts, [["자동 갱신을 해지했어요", undefined]]);
  assert.equal(page.getSubCalls(), 2);
  const cancelEvents = page.gaEvents.filter((e) => e.name === "subscription_cancel");
  assert.equal(cancelEvents.length, 0);
});

test("account.html: purchase sends hashed transaction_id once and strips payment query params via history.replaceState", async () => {
  const tx = "tx_0123456789abcdef0123";
  const search = `?payment=success&amount=19900&type=billing&transaction_id=${tx}&plan=pro&currency=KRW&is_trial=0`;
  const storage = createMemoryStorage();

  const first = runAccountPage({ search, storage });
  await flushMicrotasks();

  const purchases = first.gaEvents.filter((e) => e.name === "purchase");
  assert.equal(purchases.length, 1);
  assert.equal(purchases[0].params.transaction_id, tx);
  assert.equal(purchases[0].params.value, 19900);
  assert.equal(purchases[0].params.plan, "pro");
  assert.equal(storage.getItem("bideasy_ga4_purchase:" + tx), "1");
  assert.deepEqual(first.replaceStates, ["/account"]);
  assert.equal(first.locationObj.search, "");

  // 같은 해시 값으로 재방문해도 중복 전송되지 않음
  const second = runAccountPage({ search, storage });
  await flushMicrotasks();
  assert.equal(second.gaEvents.filter((e) => e.name === "purchase").length, 0);
});

function runIndexOAuth({ hash = "", search = "", loadGa4 = true, gtagImpl, storage = createMemoryStorage() } = {}) {
  const redirects = [];
  const replaceStates = [];
  const gaEvents = [];
  const timers = [];
  let nextTimerId = 1;

  const sandbox = {
    URLSearchParams,
    encodeURIComponent,
    localStorage: storage,
    location: {
      pathname: "/",
      origin: "https://bideasy.kr",
      hash,
      search,
      replace(url) { redirects.push(url); },
    },
    history: {
      replaceState(_s, _t, url) { replaceStates.push(url); },
    },
    postMessage() {},
    setTimeout(fn, delay) {
      const id = nextTimerId++;
      const entry = { id, fn, delay, cleared: false };
      timers.push(entry);
      return id;
    },
    clearTimeout(id) {
      const entry = timers.find((t) => t.id === id);
      if (entry) entry.cleared = true;
    },
  };
  if (gtagImpl !== null) {
    sandbox.gtag = gtagImpl || ((kind, name, params) => {
      gaEvents.push({ kind, name, params });
    });
  }
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;

  const ctx = vm.createContext(sandbox);
  if (loadGa4) vm.runInContext(GA4_SRC, ctx, { filename: "ga4.js" });
  vm.runInContext(INDEX_OAUTH_SCRIPT, ctx, { filename: "index.html" });

  return {
    redirects,
    replaceStates,
    gaEvents,
    timers,
    storage,
    fireTimers() {
      for (const t of timers) {
        if (!t.cleared) t.fn();
      }
    },
  };
}

test("index.html: signup waits for both sign_up and trial_start callbacks before redirecting once", () => {
  const res = runIndexOAuth({ hash: "#token=tok-1&auth=signup&method=kakao" });

  assert.deepEqual(res.replaceStates, ["/"]);
  assert.equal(res.storage.getItem("access_token"), "tok-1");
  assert.deepEqual(res.gaEvents.map((e) => e.name), ["sign_up", "trial_start"]);
  assert.equal(res.gaEvents[0].params.method, "kakao");
  assert.equal(res.gaEvents[1].params.plan, "pro");
  assert.equal(res.redirects.length, 0, "must not navigate before callbacks complete");

  // 첫 번째 콜백만 끝나면 아직 이동하지 않음
  res.gaEvents[0].params.event_callback();
  assert.equal(res.redirects.length, 0);

  // 두 번째 콜백이 끝나면 정확히 1회 이동 + 타이머 해제
  res.gaEvents[1].params.event_callback();
  assert.deepEqual(res.redirects, ["/dashboard"]);
  assert.equal(res.timers.length, 1);
  assert.equal(res.timers[0].cleared, true);

  // 중복 콜백·타이머가 와도 1회만 이동
  res.gaEvents[0].params.event_callback();
  res.gaEvents[1].params.event_callback();
  assert.deepEqual(res.redirects, ["/dashboard"]);

  // 같은 브라우저에서 재가입 시 trial_start 중복 방지 유지 -> sign_up 1건만 기다리고 이동
  const second = runIndexOAuth({ hash: "#token=tok-2&auth=signup&method=naver", storage: res.storage });
  assert.deepEqual(second.gaEvents.map((e) => e.name), ["sign_up"]);
  assert.equal(second.redirects.length, 0);
  second.gaEvents[0].params.event_callback();
  assert.deepEqual(second.redirects, ["/dashboard"]);
});

test("index.html: redirects once after safety timeout when gtag callback never arrives", () => {
  const res = runIndexOAuth({ hash: "#token=tok-3&auth=login&method=naver" });

  assert.deepEqual(res.gaEvents.map((e) => e.name), ["login"]);
  assert.equal(res.redirects.length, 0);
  assert.equal(res.timers.length, 1);
  assert.ok(res.timers[0].delay >= 1000 && res.timers[0].delay <= 1500);

  res.fireTimers();
  assert.deepEqual(res.redirects, ["/dashboard"]);

  // 타임아웃 뒤 늦은 콜백이 와도 다시 이동하지 않음
  res.gaEvents[0].params.event_callback();
  assert.deepEqual(res.redirects, ["/dashboard"]);
});

test("index.html: redirects immediately once when bideasyGa4 is absent (blocked)", () => {
  const res = runIndexOAuth({ hash: "#token=tok-4&auth=signup&method=kakao", loadGa4: false });
  assert.deepEqual(res.redirects, ["/dashboard"]);
  assert.equal(res.timers.length, 0);
});

test("index.html: redirects immediately without delay when auth param is absent", () => {
  const res = runIndexOAuth({ hash: "#token=tok-5" });
  assert.equal(res.gaEvents.length, 0);
  assert.equal(res.timers.length, 0);
  assert.deepEqual(res.redirects, ["/dashboard"]);
});
