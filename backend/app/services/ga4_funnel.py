# 브라우저 GA4로 보낼 퍼널 이벤트를 만드는 모듈이에요.
# 결제·가입이 확정된 뒤에만 쓰고, 허용된 칸 말고는 값을 넣지 않아요.
# 이메일·이름·전화번호·사업자번호는 여기서 빠져나가요.

from __future__ import annotations

import hashlib
import hmac

from app.core.config import settings

# 이벤트마다 꼭 있어야 하는 칸. 이 목록에 없는 칸은 버려요.
_REQUIRED: dict[str, frozenset[str]] = {
    "sign_up": frozenset({"method"}),
    "login": frozenset({"method"}),
    "view_item_list": frozenset({"plan", "value", "currency"}),
    "begin_checkout": frozenset({"plan", "value", "currency"}),
    "add_payment_info": frozenset({"plan", "value", "currency"}),
    "purchase": frozenset({"transaction_id", "value", "plan", "currency", "is_trial"}),
    "trial_start": frozenset({"plan"}),
    "subscription_cancel": frozenset({"plan"}),
}

_METHODS = frozenset({"email", "kakao", "naver"})
_PLANS = frozenset({"pro", "pro_plus"})


def build_event(name: str, params: dict | None) -> dict | None:
    """이벤트 이름과 입력 칸을 받아, GA4에 보내도 되는 값만 돌려줘요.

    입력: name 은 이벤트 이름, params 는 칸 이름과 값.
    반환: {"name", "params"} 또는, 이름이 잘못됐거나 필수 칸이 없으면 None.
    """
    required = _REQUIRED.get(name)
    if required is None or not isinstance(params, dict):
        return None

    cleaned: dict[str, object] = {}
    if "method" in required:
        method = params.get("method")
        if method not in _METHODS:
            return None
        cleaned["method"] = method
    if "plan" in required:
        plan = params.get("plan")
        if plan not in _PLANS:
            return None
        cleaned["plan"] = plan
    if "value" in required:
        value = _won(params.get("value"))
        if value is None:
            return None
        cleaned["value"] = value
    if "currency" in required:
        currency = params.get("currency", "KRW")
        if currency != "KRW":
            return None
        cleaned["currency"] = "KRW"
    if "transaction_id" in required:
        transaction_id = _transaction_id(params.get("transaction_id"))
        if transaction_id is None:
            return None
        cleaned["transaction_id"] = transaction_id
    if "is_trial" in required:
        is_trial = _bit(params.get("is_trial"))
        if is_trial is None:
            return None
        cleaned["is_trial"] = is_trial

    if set(cleaned) != required:
        return None
    return {"name": name, "params": cleaned}


def hash_transaction_id(order_id: str) -> str | None:
    """주문번호를 서버 비밀 키 기반 HMAC-SHA256 앞 20자리 hex('tx_' 접두사)로 바꿔요.

    내부 사용자 ID가 들어 있는 원본 주문번호가 URL·GA4로 나가지 않도록 하고,
    같은 주문번호에는 항상 같은 값을 돌려줘 주문당 1회 중복 방지를 유지해요.
    """
    cleaned = _transaction_id(order_id)
    if cleaned is None:
        return None
    key = (settings.JWT_SECRET_KEY or "").encode("utf-8")
    digest = hmac.new(key, cleaned.encode("utf-8"), hashlib.sha256).hexdigest()[:20]
    return f"tx_{digest}"


def purchase_success_params(order_id: str, amount: int, plan: str, is_trial: int) -> dict[str, str]:
    """결제가 확정된 뒤 마이페이지 주소에 붙일 칸을 만들어요.

    입력: 주문번호, 금액(원), 플랜(pro 또는 pro_plus), 체험 중 결제면 1 아니면 0.
    반환: payment=success 와 금액·플랜·통화·해시된 transaction_id·체험 여부. 이메일·원본 주문번호는 없어요.
    """
    event = build_event(
        "purchase",
        {
            "transaction_id": hash_transaction_id(order_id),
            "value": amount,
            "plan": plan,
            "currency": "KRW",
            "is_trial": is_trial,
        },
    )
    if event is None:
        raise ValueError("purchase receipt is incomplete")
    p = event["params"]
    return {
        "payment": "success",
        "amount": str(p["value"]),
        "type": "billing",
        "transaction_id": str(p["transaction_id"]),
        "plan": str(p["plan"]),
        "currency": "KRW",
        "is_trial": str(p["is_trial"]),
    }


def _won(value: object) -> int | None:
    """원 단위 금액으로 바꿔요. 음수나 글자가 섞이면 버려요."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float) and value.is_integer() and value >= 0:
        return int(value)
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _bit(value: object) -> int | None:
    """체험 여부를 0 또는 1로 바꿔요."""
    if value in (0, 1, "0", "1", False, True):
        return int(value)
    return None


def _transaction_id(value: object) -> str | None:
    """주문번호만 받아요. 이메일처럼 @가 있거나 빈 칸이 있으면 버려요."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text != value or any(ch.isspace() for ch in text) or "@" in text:
        return None
    return text
