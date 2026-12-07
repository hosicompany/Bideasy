# BidEasy — 개발 가이드 & 핸드오프 문서

> **이 문서가 BidEasy의 유일한 정본(Source of Truth)입니다.** OneDrive `Coding\MyProject\01_Bid Easy\CLAUDE.md`는 구버전(Flutter 시절) — 참조 금지.
> **새 세션은 이 문서 + `git log --oneline -30` 을 먼저 읽으세요.** 코드 전반의 맥락·결정·현재 상태·대기 작업이 여기에 정리돼 있습니다.
> 🔀 **다른 IDE·다른 에이전트로 이어받는 중이라면** `docs/HANDOFF_SESSION.md` 를 먼저 읽으세요 (2026-08-08 신설 — 현재 좌표·열린 위험·진행 중 3갈래·검증 재현법). 규칙의 정본은 여전히 이 문서입니다.
> 🖥️ **새 PC에서 처음 세팅하는 중이라면** `docs/HANDOFF_MIGRATION.md` 를 먼저 읽으세요 (2026-08-01 PC 이관 — 비공개 파일 복원·`preserve/*` WIP 브랜치·환경 재구축). 셋업이 끝났으면 무시해도 됩니다.

상세(갱신 이력): `docs/claude/changelog.md` — 날짜별 핸드오프 이력을 볼 때 읽는다.

---

## 0. 한 줄 정체성

**나라장터 공고 옆에서 참가조건·A값·낙찰하한선·주의 조항을 확인하는 도구.** 크롬 익스텐션 + 웹앱(bideasy.kr) + 공유 FastAPI 백엔드로 구성된 3-Tier SaaS. 외부 획득 메시지는 `나라장터 공고 옆에서, 자격·A값·하한선을 한 번에.`, 브랜드 엔드라인은 `투찰 전 마지막 확인, BidEasy.`다. **낙찰가는 예측하지 않고**, 확인 가능한 공고 기준과 근거를 같은 화면에 보여주는 Chrome 사이드패널 워크플로우에 집중한다.

---

상세(현재 상태·대기 작업·운영 스냅샷): `docs/claude/handoff-status.md` — 핸드오프·진행 상황·다음 주제를 확인할 때 읽는다.

## ⚠️ 함정·금지 목록 (필독 — 위반 시 운영 사고)

1. **`BILLING_ENC_KEY` 변경·재생성 절대 금지** — 변경/분실 시 암호화된 빌링키 전부 복호화 불가(고객 전원 재카드등록). `infra/.env.production`에만 존재, 안전 백업 필수.
2. **KPI·마케팅에 '낙찰률' 사용 금지** — 개찰데이터 검증 결과 승률 지표는 과적합(8%→23%) + 사정률 추첨은 랜덤. 핵심 지표 = 유효율 95% + 입찰당 재사용률.
3. ~~**`deploy.sh`가 안 하는 것**: `celery_beat` 재생성 안 함~~ → **해소됨(PR #39·#40)**. 이제 `./deploy.sh deploy` 가 `celery_beat` 를 force-recreate 하고 기동 실패 시 배포를 실패로 종료한다. 또 `deploy.sh` 자신이 바뀌면 pull 된 새 스크립트로 `exec` 재시작한다. **수동 재생성 안내는 폐기** — 다른 문서에 남아 있으면 정정할 것.
4. **config fail-fast**: `APP_ENV=production`에서 `JWT_SECRET_KEY` 미설정 또는 `POSTGRES_PASSWORD=bideasy_pass`(기본값)면 앱 기동 실패.
5. **비-root 컨테이너(uid 10001)**: named 볼륨(`infra_strategy_data`·`infra_celerybeat_data`)이 root 소유면 백그라운드 워커 쓰기 실패. 최초 1회 `docker run --rm -v <볼륨>:/d alpine chown -R 10001:10001 /d`.
6. **헬스체크 10초 오탐**: deploy.sh는 app 재생성 10초 뒤 체크 → `WARNING: Health check failed`는 대개 오탐. 진짜 상태는 `https://api.bideasy.kr/health`(200 + `database:connected`).
7. **app 수동 재생성 시 nginx reload 필수** — 도커 IP가 바뀌어 nginx가 옛 IP로 502. `./deploy.sh deploy`는 자동 처리(수동 compose up 시 누락 주의).
8. **페이플 콜백 리다이렉트는 303** (307이면 정적 `/account`에 POST 재전송 → nginx 405).
9. **버전 표기**: 현재 v1.2 (2026-07-08 랜딩 개편 시 v1.1→v1.2) — 변경 성격(MAJOR/MINOR/PATCH)을 판단해 랜딩 푸터에 반영.
10. **이메일 발송은 `services/nurture.py` 경유만** — `mailer.send()` 직접 호출 금지(동의 게이트·원장 우회). 광고성은 `send_marketing`, 거래 고지는 `send_transactional`. **거래 메일에 할인·권유 문구를 끼우면 그 메일 전체가 광고물**이 되어 동의 없이 보낸 위법 발송이 된다.
11. **동의 없는 연락처에 광고 발송 금지 — 소급 동의도 금지.** 2026-07-30 이전 리드는 증적이 없다. 발송 대상은 반드시 `can_send_marketing`/`sendable_filter` 통과분만. 문구를 고칠 때는 **새 버전 키를 추가**(기존 삭제 금지)하고 화면 `data-consent-version` 도 함께 올린다(`tests/test_consent.py::TestConsentTextDrift` 가 감시).
12. **`OUTBOUND_EMAIL_ENABLED` 를 임의로 끄지 말 것** — 현재 true(라이브). 끄면 모든 발송이 조용히 `dry_run` 이 되어 "보낸 줄 알았는데 안 감" 사고가 난다. 반대로 켠 채 대량 시퀀스를 돌리기 전에는 **반송·불만 억제**(§다음 주제)가 먼저다 — 반송률 5%·불만율 0.1% 초과 시 AWS 계정 정지.
13. **`dedupe_key` 없이 주기 발송 금지** — 규칙은 **수신자 기준** `"{template}:email:{sha1(이메일)}[:{주기}]"`. `lead.id` 로 잡지 말 것 — `/leads/capture` 는 upsert 없이 매번 새 `Lead` 행을 만들어서, 같은 사람이 재진단·더블클릭하면 키가 갈라져 같은 메일이 여러 통 나간다.
14. **`can_send_marketing` 에 폴백을 되살리지 말 것** — `marketing_confirmed_at` **만** 본다. `marketing_consent_at` 으로 폴백하면 ① 더블 옵트인 확인 대기가 발송 가능으로 새고 ② SQL 판본 `sendable_filter`(이 컬럼 필수)와 판정이 갈라진다. 판정이 두 갈래면 언젠가 위법 발송 쪽으로 갈라진다.
15. **리드에게 보내는 첫 메일은 광고가 될 수 없다** — `/leads/capture` 는 인증·주소 소유 확인이 없는 공개 폼이다. 캡처 직후 나가는 건 `lead_optin_confirm`(거래·광고 미포함)뿐이고, 광고는 **확인 클릭 이후**에만. 확인은 `POST /optin` 으로만 처리한다(리드·회원 공용 `endpoints/optin.py`)(GET 으로 확정하면 메일 스캐너 프리페치가 사용자 대신 눌러 더블 옵트인이 무의미해진다 — 수신거부와 같은 규칙).
16. **가입·진단 폼은 이메일 소유를 확인하지 않는다** — `/signup`·`/leads/capture` 둘 다 체크박스만으로는 광고 대상이 되지 않는다(`grant_marketing(confirmed=False)` → 확인 링크 클릭). 새 가입 경로를 만들 때 이 계약을 빠뜨리면 제3자 주소로 광고가 나간다. **소셜 가입은 광고 동의 UI 자체가 없어** 시퀀스 광고 대상이 되지 않는다(거래 메일은 받는다).
16-1. **가입 응답 경로의 메일은 1통을 넘기지 말 것** — `/auth/register` 는 퍼널의 목이다. SES 가 한 번 느려지면 가입이 504 로 실패하는데 계정은 이미 커밋돼 재시도하면 "이미 등록된 이메일"이 된다. 동의자는 확인 메일만 받고 웰컴은 확인 직후(`optin.py`)에 보낸다. `mailer` 의 SES 타임아웃(연결 3초·읽기 4초·재시도 0)과 nginx `/api/v1/auth/` 의 `proxy_read_timeout` 도 이 이유로 고정돼 있다.
16-2. **인앱 알림은 메일보다 먼저 커밋할 것** — 발송 실패 시 `db.rollback()` 이 아직 pending 인 `Notification` 까지 지운다. 체험 알림의 대상 쿼리는 '하루짜리 창'이라 다음 날엔 창 밖 — 그 사용자는 영영 알림을 못 받고 카운터는 성공으로 집계된다(`trial_tasks._notify_then_mail`).
17. **발송 배치는 리드 단위로 예외를 가둘 것** — 데이터 결함 1건(제목에 섞인 개행 등)이 배치를 끊으면 매주 같은 지점에서 전원이 조용히 메일을 못 받는다(beat 는 실패를 알리지 않는다). 실패는 원장에 `failed` + **`dedupe_key` 를 놓은 상태**로 남아야 재시도가 가능하다.
18. **대용량 테이블 마이그레이션은 배포 전에 `EXPLAIN ANALYZE` 로 실측할 것** — 문법이 맞고 SQLite 소표본에서 통과해도 운영 규모에서는 전혀 다른 계획이 나온다. 2026-08-12 실사고: `opening_participants`(46만 행) 중복 정리를 `DELETE WHERE id NOT IN (SELECT MIN(id) … GROUP BY …)` 로 썼다가 **15분을 넘겨 배포를 세웠다**(취소·롤백). `row_number()` 창 함수로 바꾸니 **1.03초**. 판정 쿼리는 `SELECT` 부분만 떼어 운영에서 `EXPLAIN ANALYZE` 하면 안전하게 잴 수 있다.
19. ~~**마이그레이션이 실패해도 코드는 이미 배포돼 있다**~~ → **해소됨(2026-08-13)**. 종전 `deploy.sh` 는 pull → build → 재시작 → `alembic upgrade` 순서라, 마이그레이션만 실패하면 **새 코드 + 구 스키마**라는 최악 조합이 남았다(2026-08-12 사고에서 실제로 `valid_participants_count` 없는 상태로 앱이 떴다). 이제 마이그레이션이 **app 재시작보다 먼저** 돌고, `exec` 가 아니라 `dc run --rm --no-deps app alembic upgrade head` 라 **구 app 이 서비스를 계속하는 동안** 스키마만 올라간다 — 마이그레이션이 실패하면 배포가 거기서 서고 구 코드·구 스키마 조합이 유지된다. 순서 역전은 `tests/test_deploy_script.py` 가 막는다(옛 `exec app alembic upgrade head` 문자열 부재를 강제). 실패 시 대응은 그대로: ① 무거운 단계 직전까지 수동 `alembic upgrade <rev>` 로 맞추고 ② 원인을 고친다.
20. **PR 두 개가 같은 리비전을 `revises` 하면 머지 순간 head 가 갈라진다** — 배포의 `alembic upgrade head` 가 "Multiple head revisions" 로 실패한다. 마이그레이션이 있는 PR 을 병행할 때는 **머지 순서를 정하고, 뒤에 머지되는 쪽의 `down_revision` 을 앞 PR 의 head 로 고쳐서** 체인을 직선으로 만든다(2026-08-12 #106·#108 에서 실제로 겪음).
18. **LLM 은 목킹 테스트로 끝내지 말 것 — 반드시 실호출로 확인** (2026-08-02, 3연속 실증). 테스트 605건이 전부 green 인데 정본 모델은 한 번도 성공한 적이 없었다. 최신 모델은 **거의 전부 추론형**이라 두 함정이 기본값이 됐다: ⓐ **reasoning 이 `max_tokens` 를 먼저 먹어 본문이 빈 채로 온다**(Claude 5 는 4,000 중 2,143 을 reasoning 에 씀 → `content=None`). 긴 출력이 필요하면 12,000~16,000 을 잡을 것. ⓑ **Claude 계열은 `response_format=json_object` 를 줘도 ```json 펜스로 감싼다**(→ `Expecting value: line 1 column 1`). 둘 다 `llm_gateway.py` 가 처리하므로 **LLM 호출은 반드시 이 관문을 지날 것**(직접 `OpenAI()` 를 만들지 말 것). 참고: Claude 계열은 `temperature` 를 400 으로 거부한다.
19. **검수 게이트의 화이트리스트는 단일 소스에서 끌어올 것** — 하한율을 게이트에 하드코딩했더니 요율 개정분(`87.745`·`86.745`)이 전부 '출처 없는 수치'로 잡혀 **실발행 4편을 100% 오탐**했다. `lower_limits.py` 를 따라가게 해서 드리프트를 없앴다. 문장 분리도 **숫자 사이 마침표를 자르면 안 된다**(`89.745%` → `89`/`745%`).
20. **힉스필드 CLI 는 워크스페이스 선택이 안 되면 전부 실패한다** — 인증 토큰이 멀쩡해도 `generate` 계열이 "No workspace selected" 로 죽는다(`higgsfield workspace set <id>`, 설정은 유지됨). ⚠️ 에러 힌트가 `hf ...` 라고 안내하는데 **이 PC의 `hf` 는 huggingface_hub** 이니 `higgsfield`/`higgs` 를 쓸 것. 생성물은 2752x1536·4MB 로 나오므로 **리사이즈(1376x768)+양자화가 필수**(독자가 모바일 중심). ⚠️ 그래도 PNG 는 사진형에 최악이라 장당 450KB~1.3MB 다 → **배치 후 `python backend/scripts/webp_blog_assets.py` 를 반드시 돌릴 것**(2026-08-03 신설, 멱등). **PNG 는 지우지 말 것** — nginx 가 `Accept` 로 갈라 브라우저엔 WebP, 카카오톡·네이버 미리보기 크롤러엔 PNG(og:image)를 준다.
21. **운영 컨테이너의 환경변수는 `/proc/1/environ` 으로 확인할 것** — `docker compose exec` 는 **지금의 `--env-file` 을 새로 주입**하므로, `.env.production` 을 방금 고쳤다면 아직 재배포 안 했어도 "이미 반영됨"으로 보인다(거짓 양성). `docker inspect` 의 `Config.Env` 도 `LLM_API_KEY=` 처럼 **빈 값이 등재만 된 경우**를 구분하지 못하니 이름이 아니라 **값 길이**를 볼 것. 그리고 배포 전후 관계를 따질 땐 **서버의 단일 시계**로 비교하라 — `docker inspect` 의 시각과 GitHub Actions 의 시각을 섞으면 순서를 반대로 읽는다(2026-08-03 실제 오판).
22. 🚨 **`basic_price` 는 기초금액이 아니다 — `presmptPrce`(추정가격, 부가세 제외)가 들어 있다** (2026-08-03 발견). 실제 기초금액은 약 **1.1 배**. 정적 개찰 파일은 올바른 기준(기초금액)이라 **한 컬럼에 두 기준이 섞여 있다.** 증거: 개찰 DB 97건 중 93건이 `예정가격÷basic ≈ 1.10`(예정가격은 기초금액 ±3% 안이어야 하므로 불가능한 값). 피해 = 백테스트 무효율 50% 오독 · 자가보정 오염 · **실사용자 낙찰하한선이 9% 낮게 계산**. 집계 가드(`arm_backtest.base_is_consistent`)와 하한율 단일 소스는 조치했으나 **근본 수정은 미착수** — 절차·금지사항은 `docs/PRICE_BASE_DEFECT.md` §4. ⛔ **`× 1.1` 하드코딩 금지**(면세·단가계약에서 깨진다). API 필드를 실호출로 확인할 것. 지표가 상식을 벗어나면 모델보다 **데이터의 단위·기준**을 먼저 의심한다.
23. **저장된 전략 파라미터의 두 숫자는 리비전마다 뜻이 다르다** (2026-08-14 전환). `StrategyVersion.parametrization` 을 먼저 볼 것. `product_v1`(옛 2축) 의 `adjustment` 는 **사정률 예측이 아니다** — 목적함수가 `(adj, margin)` 을 곱으로만 봐서 식별되지 않고, margin 과 임의로 교환된 값이다(그 부산물이 §0.2 4차 지표 오염과 A값 가격 누수로 샜다). `ratio_pinned_v2` 부터가 진짜 사정률 중심이다. ⛔ **두 리비전의 `adjustment` 를 같은 축에서 비교하거나 평균 내지 말 것.** 파라미터화를 또 바꾼다면 승격 가드(`MAX_PARAM_JUMP=1.0`)가 막으므로 **가드를 고치지 말고** `scripts/migrate_strategy_parametrization.py` 처럼 루프 밖 1회 실행으로 옮긴다 — 가드에 우회 경로를 뚫으면 다음에 누군가 그 문으로 들어온다. 그리고 곱을 환산할 때 **반올림 방향이 곧 위험 방향이다**: 곱이 줄면 투찰가가 낙찰하한선에 가까워져 무효 위험이 커지므로 잔차는 항상 안전한 쪽으로 올린다. 상세 = `docs/MOCK_BIDDING_DESIGN.md` §9(2026-08-13·08-14).

24. **낙찰하한율 금액대 경계는 추정가격(부가세 제외) 기준이다 — 기초금액이 아니다** (2026-10-22 정정). 실제 공고의 적격심사 구간명이 전부 "추정가격 N억원 미만"이고, 기초금액 정확히 2억·추정가격 1.82억 공고가 "추정가격 2억원 미만"으로 분류됐다. 2026-08 의 "기초금액으로 판정" 결정(PRICE_BASE_DEFECT.md)은 반대였고, 그 결과 기초금액 10억~11억·50억~55억 공고에서 하한선을 1%p 낮게(무효 쪽으로) 보여줬다. 규칙: ① 공고 명시 하한율(`Notice.lower_limit_rate`)이 있으면 그것 ② 없으면 추정가격(`Notice.basic_price` — 함정 22 의 그 컬럼)으로 티어 ③ 기초금액만 알면 `lower_limit_from_basis` 가 경계 위 13% 구간(기초/추정 실측 비율 상한 1.1223 에 여유)에서 **높은 요율**을 쓴다. 웹 계산기의 공고 불러오기는 **확인된 기초금액만** 채우고(추정가격 프리필 금지) 공고 명시 하한율을 그대로 쓴다. 판정 진입점 = `lower_limits.resolve_lower_limit_rate`. 웹은 `BD_LOWER.fromBasis()`(기초금액 입력)만 쓰고 `construction()` 을 기초금액으로 부르지 말 것 — `test_lower_limits_sync.py` 가 막는다.

---

## 2. 기술 스택

- **백엔드**: FastAPI(async) + SQLAlchemy + Alembic. **PostgreSQL(prod) / SQLite(test·로컬)**. Celery + Redis(beat 스케줄). Jinja2(SSR).
- **AI**: **전부 OpenRouter 경유 — 단일 관문 `services/llm_gateway.py`**(2026-08-02 OpenAI 직결 폐지). 모델은 설정으로 교체: 요약·독소조항 `LLM_MODEL_ANALYSIS`(openai/gpt-4o-mini) · 심층분석 `LLM_MODEL_DEEP`(openai/gpt-5-nano) · 챗봇 `LLM_MODEL_SUPPORT` · 블로그 정본 `CONTENT_LLM_MODEL`(anthropic/claude-sonnet-5). **기본 "팁"은 규칙기반**(`tips_generator`, 비-LLM). LLM은 **공고 본문(content)이 있을 때만** 발동.
- **이미지**: **힉스필드**(`nano_banana_pro`) — LLM 과 별개 서비스·별개 CLI. 앱 코드는 이미지를 **생성하지 않는다**(엔진은 프롬프트만 만들고, 생성·눈검수·배치는 사람/세션). §5.1.
- **웹 프론트**: **vanilla HTML + nginx 정적** (프레임워크 없음). 공통 `assets/nav.js`·`api()`·`getToken()` 재사용. 공개 페이지는 SEO 위해 SPA 금지.
- **모바일 앱**: Flutter(Riverpod) — `frontend/`. *현재 주력은 익스텐션+웹. Flutter 앱은 부차.*
- **익스텐션**: TypeScript (별도 레포 `Bideasy-Extension/`).
- **인프라**: Docker Compose, nginx 리버스프록시, Let's Encrypt, AWS Lightsail.

---

상세(디렉토리·엔드포인트): `docs/claude/layout-and-api.md` — 폴더나 API 그룹을 찾을 때 읽는다.


상세(서비스·Celery 스케줄): `docs/claude/services-and-schedule.md` — 배치·주기 작업을 확인할 때 읽는다.

## 6. 결제 시스템 (PG 다중화) ★

**핵심 결정**: 토스 MID 심사가 길어져, 정기결제 PG를 **토스/페이플 둘 다** 지원하도록 pluggable 구조로 만듦. `User.billing_provider`("toss"|"payple") 컬럼으로 자동갱신 시 어느 PG로 청구할지 결정.

- **활성 PG 전환**: `settings.PAYMENT_PROVIDER` (기본 `"toss"`). 프론트는 `GET /payments/provider`로 확인 후 분기.
- **토스 흐름**: `/billing/prepare` → `requestBillingAuth`(카드등록 리다이렉트) → `/billing/success`(빌링키발급+첫청구+티어적용).
- **페이플 흐름**: `/payple/prepare` → 프론트가 `payment.js`(v1)+jQuery 로드 → `PaypleCpayAuthCheck({PCD_PAY_WORK:'CERT', PCD_CARD_VER:'01', ...})`(오버레이) → 결과를 `PCD_RST_URL`(=`/payple/callback`)로 POST → 빌링키 저장+첫청구+티어적용 → `/account` 리다이렉트.
  - 서버청구: `payple.partner_auth('PAYM')` → `SimplePayCardAct.php?ACT_=PAYM`에 `PCD_PAYER_ID`(빌링키)+금액.
  - **검증됨**: 실 샌드박스(democpay) 파트너인증 성공 확인.
- **자동갱신** (`tasks/billing_tasks.py`): 만료 임박(D-1) 사용자 → provider 분기 청구 → 만료일 연장. 주문 prefix `BILLR_`(토스)/`PYPR_`(페이플). 실패 시 grace 3일 후 해지+Free 강등.
- **주문 ID 규칙**: `{PREFIX}_{uid}_{P|PP}_{m|a}_{ts}_{rand}`. 결제내역 분류는 prefix(`SUB_/BILL_/BILLR_/PYP_/PYPR_`)로.
- **주의**: 페이플 콜백에서 `payment_key`는 빌링키가 아니라 **고유 OID** 저장(빌링키는 재등록 시 재사용 → UNIQUE 충돌 방지).
- **페이플 운영 전환 절차** (가맹 승인 후): `.env.production`에 `PAYMENT_PROVIDER=payple`, `PAYPLE_IS_TEST=false`, 운영 `PAYPLE_CST_ID/CUST_KEY/CLIENT_KEY`, `PAYPLE_REFERER=https://bideasy.kr` → `./deploy.sh deploy`.

---

상세(새 컴퓨터 세팅): `docs/claude/dev-setup.md` — 개발 환경을 처음 재구성할 때 읽는다.

## 7. 배포

### 기본 경로 — GitHub Actions 버튼 (SSH 불필요) ★
GitHub → **Actions → Deploy to production → Run workflow**. 또는 세션에서 "배포해줘"라고 하면 대신 눌러준다.
- master 의 `test`+`build` check-run 이 **green 이어야만** 진행(우회 플래그 없음).
- 배포 후 `/health`·`bideasy.kr`·`sitemap.xml` 을 워크플로가 직접 검증 → 실패 시 job red.
- 서버는 `~/deploy-agent.sh` forced command 로 `deploy|indexnow-backfill|status|health` 만 허용. 상세·시크릿·실패 대응표: `docs/DEPLOY_CD.md`.


상세(수동 배포 명령·LLM 실호출 검증): `docs/claude/deploy-manual-and-llm-test.md` — 서버에 직접 접속하거나 LLM 실호출을 검증할 때 읽는다.

---

## 8. 테스트 — 검증 명령 (코드 변경 후 반드시 실행)

```bash
cd backend && pytest          # 847건 통과 기준 (2026-08-10 PR #98 리뷰 보완 실측. SQLite 파일)
python -m ruff check backend/ # CI lint 와 동일 — 미사용 import 하나로 CI 가 red 가 된다
```
- **모든 코드 변경 후 위 명령을 실행하고, 완료 보고(Gate Check)에 결과와 신뢰도(🟢🟡🔴)를 기재한다.** 실패 상태로 커밋·배포 금지. 실패 수정은 2회까지, 이후 에스컬레이션.
- 결제: `tests/test_billing.py`(토스), `tests/test_payple.py`(페이플 9건 — provider/prepare/callback/서비스청구/Celery갱신, HTTP 모킹).
- 아웃바운드: `tests/test_consent.py`(20건 — 증적 기록·구버전 경로·2년 만료·SQL필터↔단건판정 일치·**화면↔서버 문구 드리프트 가드**), `tests/test_optin.py`(10건 — 가입 확인 전 광고 차단·GET 프리페치 무확인·**토큰 용도 분리**), `tests/test_trial_sequence.py`(13건 — 만료 고지는 전원·할인은 확인자만·**메일 실패가 인앱 알림을 지우지 않음**·유료 전환자 제외), `tests/test_nurture.py`(32건 — 게이트 차단 시 실제 미발송·"(광고)" 표기·원클릭 헤더·멱등·실패 시 키 해제·토큰 위조/용도 전용·**수신거부 결과 통지**[광고 아님·재동의 유도 없음·통지 실패해도 해지 성공]), `tests/test_lead_nurture.py`(21건 — **제3자 주소 광고 차단**·GET 프리페치 무확인·철회자 부활 방지·개행 리드가 배치를 안 죽임·같은 사람 재진단 시 1통).
- 그 외 feed/calculator/qualification/favorites/deadline/ai 등.

---

## 9. 🔒 보안 규칙 (반드시 준수)

1. **비밀키는 코드/git에 절대 없음.** 실값은 **서버 `infra/.env.production`에만** (git 제외). 토스/페이플/PUBLIC_DATA/**LLM(OpenRouter)**/JWT 키 전부. 로컬 개발용은 `backend/.env`(`.gitignore` 등재됨).
   - 단, `config.py`의 페이플 값은 **공개 테스트 샌드박스 기본값**(실 운영키 아님).
   - `JWT_SECRET_KEY`는 `.env.production`에 **고정**해야 함(미설정 시 배포마다 전원 로그아웃).
2. **`PATENT.md` 절대 커밋·푸시 금지** (내부 IP). `.gitignore`에 `**/PATENT.md` 등록됨. `MORNING_CHECKLIST.md`·`OVERNIGHT_REPORT.md`도 동일.
3. **git push는 매번 사용자 명시 승인 후** 실행.
4. 관리자 계정: `hosicompany@gmail.com` (비번은 별도 보관).
4-1. **AWS 자격증명 분리**: 서버(`.env.production`)에는 **발송 전용** `bideasy-ses-sender` 키만 두어야 한다(`ses:SendRawEmail`·`SendEmail`, 서울 리전 한정). 콘솔 관리용 `bideasy-ses-admin`(`ses:*`)을 서버에 두지 말 것. ✅ **2026-08-09 재실측 — 이 규칙은 지켜지고 있다**(컨테이너 키 끝 4자 `VHTO` = `bideasy-ses-sender`). 08-08 의 "루트 키" 판정은 같은 계정 키의 공통 접두사(`AKIAY5OAWO54`) 14자만 보고 내린 **오경보**였다 — 접두사는 계정을 식별할 뿐 키를 식별하지 못한다.
   - 확인 명령(값은 절대 출력하지 말 것 — **끝 4자**로 대조한다. 앞자리는 같은 계정 키끼리 겹친다):
     `docker exec bideasy_app sh -c 'tr "\0" "\n" < /proc/1/environ | grep ^AWS_ACCESS_KEY_ID= | tail -c 5'`
4-2. **서버 SSH**: Lightsail 기본 키페어 개인키를 `~/.ssh/lightsail_bideasy.pem`(600)에 보관(2026-07-30, `aws lightsail download-default-key-pair` 로 취득). 배포는 이 키가 아니라 **GitHub Actions 버튼**(forced command)을 기본 경로로 쓴다 — 이 키는 `.env.production` 편집처럼 자동화가 못 하는 작업용.
5. 개인정보/자격결과 캐시 누수 주의 — `AIAnalysisLog` 캐시에 사용자별 자격 포함 금지(분리 처리됨).

---

상세(도메인 로직·디자인 토큰): `docs/claude/domain-and-design.md` — 가격 계산·화면 톤을 손볼 때 읽는다.

---

## 12. 가격 / 체험 (3-Tier SaaS)

| | Free | Pro | Pro+ |
|---|---|---|---|
| 월 | 무료 | 19,900원 | 39,900원 |
| 연 | — | 191,000원 | 383,000원 |
| AI 분석 | 일 1회 | 일 50회 | 무제한 |
| Deep분석·투찰검증 | ❌ | ✅ | ✅ |
| 안전 투찰 가이드(공사 입찰) | ❌ | ❌ | ✅ |

- 상수: `backend/app/schemas/subscription.py` (`MONTHLY_PRICES`/`ANNUAL_PRICES`/`TIER_*`).
- **2026-07 런칭 기념가 개편**: Pro 24,900→19,900(2만원 벽 돌파), Pro+ 49,900→39,900(1:2 사다리). 경쟁사(디마툴즈 무제한 33,000원) 대비 Pro 40% 저렴. 랜딩에 런칭 기념가 뱃지(구가 취소선) 표기. 윈백 첫 달 50% = Pro 9,950 / Pro+ 19,950. (6/17 실결제 24,900 기록은 개편 이전 값 — 위 §1.1 라이브 기록은 그대로 사실.)
- **14일 Pro 체험**: 가입 시 자동(카드 불요) → 만료 시 자동 Free. 재체험 불가(`trial_started_at` 영구). 결제 시 체험 종료. 통합판정 `get_effective_tier(user)`.
- **win-back**: 체험 후 미결제자 첫 달 50% 할인(`TRIAL_WINBACK_50`), 갱신엔 미적용.

---

## 13. AI 전략

- **Do**: 공고 요약(3줄), 독소조항 탐지, 과거데이터 팩트분석. **Don't**: 낙찰가 예측.
- 출력은 JSON 스키마(`summary_3_lines`, `risk_factors[type/content/severity]`, `overall_sentiment: SAFE|CAUTION|DANGER`).
- `temperature=0`(일관성). 결과는 `AIAnalysisLog` 캐싱(LLM 비용 절감, 단 자격블록 제외).
- **전제**: LLM 키(`LLM_API_KEY` 또는 구 `CONTENT_LLM_API_KEY`) 미설정 시 LLM 전부 실패 → 사실상 규칙기반만 동작. **`OPENAI_API_KEY` 는 더 이상 읽지 않는다**(2026-08-02 폐지).
```
