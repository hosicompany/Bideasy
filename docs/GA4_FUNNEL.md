# GA4 퍼널 이벤트

Pro·Pro+ 정기결제와 가입·로그인에서 브라우저 GA4로 보내는 이벤트예요. 측정 ID는 각 페이지에 이미 있는 gtag 설정을 그대로 씁니다. 새 측정 ID나 API 비밀키는 넣지 않습니다.

## 이벤트

| 이벤트 | 언제 | 칸 |
|---|---|---|
| `sign_up` | 이메일 가입이 성공한 직후, 또는 소셜로 **새 계정**이 만들어진 직후 | `method` (`email` / `kakao` / `naver`) |
| `login` | 이메일 로그인이 성공한 직후, 또는 소셜로 **기존 계정**에 들어온 직후 | `method` |
| `view_item_list` | 요금제 화면이 Pro·Pro+ 월 가격을 그릴 때, 플랜마다 한 번 | `plan`, `value`, `currency=KRW` |
| `begin_checkout` | 결제 화면이 현재 플랜·금액으로 열리거나, 월/연 전환으로 금액이 바뀔 때 | `plan`, `value`, `currency=KRW` |
| `add_payment_info` | 서버가 주문을 만든 뒤, 결제창을 열기 직전 | `plan`, `value`, `currency=KRW` |
| `purchase` | 서버가 첫 결제를 확정하고 마이페이지로 보낸 뒤. 같은 주문번호는 한 번 | `transaction_id`, `value`, `plan`, `currency=KRW`, `is_trial` (0/1) |
| `trial_start` | 가입 성공으로 Pro 14일 체험이 시작된 직후. 브라우저당 한 번 | `plan=pro` |
| `subscription_cancel` | 자동 갱신이 실제로 꺼진 뒤 한 번 | `plan` |

개인 정보(이메일, 이름, 전화번호, 사업자번호)는 칸으로 보내지 않습니다. 주문번호에 `@`가 있으면 구매 이벤트는 만들지 않습니다.

`is_trial`은 결제 확정 직전에 체험이 살아 있었으면 1입니다. 이미 확정된 주문으로 콜백이 다시 오면 0입니다.

## 카드 자동갱신

매일 아침 카드로 이어 받는 갱신(`billing.charge_due_subscriptions`)은 사용자 브라우저가 없습니다. GA4로 그 결제를 보내려면 측정 프로토콜용 API 비밀키가 필요한데, 그 키는 추가하지 않습니다. 그래서 갱신 결제는 GA4 `purchase`에 포함되지 않습니다. 첫 결제(토스 빌링 성공, 페이플 콜백 성공)만 마이페이지에서 한 번 집계됩니다.

## 화면은 그대로

2026-10부터 `/pricing`, `/signup`, `/checkout`는 계산기로 임시 이동합니다. 마이페이지의 결제 버튼도 숨겨 둔 상태입니다. 이벤트 코드는 그 페이지 안에만 있고, 이동과 숨김은 바꾸지 않았습니다. 운영 사이트에서 요금제·가입·결제 화면 이벤트는 이 이동을 걷어 낸 뒤에 발생합니다.

## DebugView로 확인

운영 HTML에는 `debug_mode`를 넣지 않습니다. 확인할 때만 아래처럼 합니다.

1. GA4 관리 화면에서 이 웹 스트림의 DebugView를 엽니다.
2. Chrome에 [Google Analytics Debugger](https://chrome.google.com/webstore/detail/google-analytics-debugger/jnkmfdileelhofjcijamephohjechhna)를 켜거나, 확인할 페이지만 개발자 도구 콘솔에 다음을 붙여 넣습니다. `G-...`는 페이지 원본에 이미 있는 측정 ID입니다.

```js
gtag('config', document.documentElement.innerHTML.match(/G-[A-Z0-9]+/)[0], { debug_mode: true });
```

3. 로그인 성공이면 `login`, 가입 성공이면 `sign_up`과 `trial_start`가 보여야 합니다. 칸에 이메일 주소가 없어야 합니다.
4. 요금제 HTML을 이동 없이 열면 `view_item_list`가 Pro, Pro+ 두 번입니다.
5. 결제 확정 주소 예:

`/account?payment=success&amount=19900&type=billing&transaction_id=BILL_1_P_m_1_ab&plan=pro&currency=KRW&is_trial=0`

같은 주소로 새로고침하면 `purchase`는 다시 나오지 않아야 합니다. 브라우저에 `bideasy_ga4_purchase:`로 시작하는 키가 남기 때문입니다.
