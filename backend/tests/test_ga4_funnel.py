"""GA4 퍼널 이벤트가 허용된 칸만 가지고, 구매는 주문마다 한 번인지를 확인해요."""
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.ga4_funnel import build_event, purchase_success_params

ROOT = Path(__file__).resolve().parents[2]


CASES = [
    ("sign_up", {"method": "email"}, {"method": "email"}),
    ("login", {"method": "naver"}, {"method": "naver"}),
    (
        "view_item_list",
        {"plan": "pro", "value": 19900, "currency": "KRW"},
        {"plan": "pro", "value": 19900, "currency": "KRW"},
    ),
    (
        "view_item_list",
        {"plan": "pro_plus", "value": "39900"},
        {"plan": "pro_plus", "value": 39900, "currency": "KRW"},
    ),
    (
        "begin_checkout",
        {"plan": "pro", "value": 19900, "currency": "KRW"},
        {"plan": "pro", "value": 19900, "currency": "KRW"},
    ),
    (
        "add_payment_info",
        {"plan": "pro_plus", "value": 383000, "currency": "KRW"},
        {"plan": "pro_plus", "value": 383000, "currency": "KRW"},
    ),
    (
        "purchase",
        {
            "transaction_id": "BILL_9_P_m_1_ab",
            "value": 19900,
            "plan": "pro",
            "currency": "KRW",
            "is_trial": "0",
            "email": "a@b.com",
            "name": "홍길동",
            "phone": "01012345678",
            "business_number": "123-45-67890",
            "user_id": "a@b.com",
        },
        {
            "transaction_id": "BILL_9_P_m_1_ab",
            "value": 19900,
            "plan": "pro",
            "currency": "KRW",
            "is_trial": 0,
        },
    ),
    ("trial_start", {"plan": "pro"}, {"plan": "pro"}),
    ("subscription_cancel", {"plan": "pro_plus"}, {"plan": "pro_plus"}),
]


@pytest.mark.parametrize("name,params,expected", CASES)
def test_each_event_keeps_only_allowed_params(name, params, expected):
    built = build_event(name, params)
    assert built == {"name": name, "params": expected}
    blob = str(built)
    assert "@" not in blob
    assert "홍길동" not in blob
    assert "01012345678" not in blob
    assert "123-45-67890" not in blob


def test_rejects_pii_and_unknown_values():
    assert build_event("sign_up", {"method": "person@bideasy.kr"}) is None
    assert build_event("login", {"method": "sms"}) is None
    assert build_event("begin_checkout", {"plan": "free", "value": 0, "currency": "KRW"}) is None
    assert build_event(
        "purchase",
        {
            "transaction_id": "order@secret",
            "value": 19900,
            "plan": "pro",
            "currency": "KRW",
            "is_trial": 0,
        },
    ) is None
    assert build_event("purchase", {"transaction_id": "BILL_1", "value": -1, "plan": "pro", "currency": "USD", "is_trial": 2}) is None


def test_purchase_redirect_has_receipt_without_email():
    params = purchase_success_params("PYP_3_PP_a_1_cd", 39900, "pro_plus", 1)
    assert params["payment"] == "success"
    assert params["type"] == "billing"
    assert params["transaction_id"] == "PYP_3_PP_a_1_cd"
    assert params["amount"] == "39900"
    assert params["plan"] == "pro_plus"
    assert params["currency"] == "KRW"
    assert params["is_trial"] == "1"
    assert "@" not in str(params)
    assert "email" not in params


def test_pricing_redirect_and_payment_ui_stay():
    nginx = (ROOT / "infra/nginx/conf.d/default.conf").read_text(encoding="utf-8")
    assert "location ~ ^/(pricing|signup|checkout)(\\.html)?$" in nginx
    assert "return 302 /calculator;" in nginx
    account = (ROOT / "infra/nginx/html/account.html").read_text(encoding="utf-8")
    assert "var PAUSED =" in account
    assert "false && sub.winback_eligible" in account


def test_pages_call_each_event():
    pages = {
        "signup.html": ("send('sign_up'", "send('trial_start'"),
        "login.html": ("send('login'",),
        "pricing.html": ("send('view_item_list'",),
        "checkout.html": ("send('begin_checkout'", "send('add_payment_info'"),
        "account.html": ("send('purchase'", "send('subscription_cancel'"),
        "index.html": ("send('sign_up'", "send('login'", "send('trial_start'"),
    }
    html = ROOT / "infra/nginx/html"
    for name, needles in pages.items():
        text = (html / name).read_text(encoding="utf-8")
        for needle in needles:
            assert needle in text, name


def test_node_client_events_and_idempotent_purchase():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    script = ROOT / "infra/nginx/html/assets/ga4.test.cjs"
    proc = subprocess.run([node, str(script)], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stdout + proc.stderr
