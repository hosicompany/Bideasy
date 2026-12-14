"""GA4 퍼널 이벤트가 허용된 칸만 가지고, 구매는 주문마다 한 번인지를 확인해요."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.ga4_funnel import build_event, hash_transaction_id, purchase_success_params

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
            "transaction_id": "tx_0123456789abcdef0123",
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
            "transaction_id": "tx_0123456789abcdef0123",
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


def test_purchase_redirect_has_hashed_tx_without_user_id_or_email():
    test_uid = "948271"
    raw_pyp = f"PYP_{test_uid}_PP_a_1_cd"
    raw_bill = f"BILL_{test_uid}_P_m_1_ab"

    params = purchase_success_params(raw_pyp, 39900, "pro_plus", 1)
    assert params["payment"] == "success"
    assert params["type"] == "billing"
    assert params["amount"] == "39900"
    assert params["plan"] == "pro_plus"
    assert params["currency"] == "KRW"
    assert params["is_trial"] == "1"
    assert "@" not in str(params)
    assert "email" not in params

    tx_id = params["transaction_id"]
    assert re.fullmatch(r"tx_[0-9a-f]{20}", tx_id)
    assert tx_id == hash_transaction_id(raw_pyp)
    assert test_uid not in str(params)
    assert "PYP_" not in str(params)
    assert "BILL_" not in str(params)
    assert raw_pyp not in str(params)

    # 같은 주문번호는 같은 해시, 다른 주문번호는 다른 해시
    same = purchase_success_params(raw_pyp, 39900, "pro_plus", 0)
    other = purchase_success_params(raw_bill, 19900, "pro", 0)
    assert same["transaction_id"] == tx_id
    assert other["transaction_id"] != tx_id
    assert re.fullmatch(r"tx_[0-9a-f]{20}", other["transaction_id"])
    assert test_uid not in str(other)
    assert "BILL_" not in str(other)
    assert raw_bill not in str(other)


def test_purchase_success_params_rejects_invalid_order_id():
    with pytest.raises(ValueError):
        purchase_success_params("order@secret", 19900, "pro", 0)
    with pytest.raises(ValueError):
        purchase_success_params("BILL 123", 19900, "pro", 0)
    with pytest.raises(ValueError):
        purchase_success_params("", 19900, "pro", 0)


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
    scripts = sorted((ROOT / "infra/nginx/html/assets").glob("*.test.cjs"))
    assert scripts
    proc = subprocess.run(
        [node, "--test", *[str(s) for s in scripts]],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
