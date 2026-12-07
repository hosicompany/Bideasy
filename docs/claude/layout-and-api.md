# 디렉토리 구조와 백엔드 엔드포인트

이 문서는 2026-12-07에 CLAUDE.md를 200줄 미만으로 줄이면서, 원문 줄을 지우지 않고 그대로 옮긴 것이다. 규칙의 정본은 저장소 루트 `CLAUDE.md`다. 금지·승인·보안 규칙은 루트 `CLAUDE.md`에 남아 있다.

## 3. 디렉토리 구조 (실제)

```
Bideasy/
├── backend/
│   ├── app/
│   │   ├── api/v1/endpoints/   # 라우터 (아래 §4)
│   │   │   └── admin/          # accuracy/autocalibrate/dashboard/payments/simulation/system/users
│   │   ├── core/              # config.py, security.py, celery_app.py, analytics.py, logging.py
│   │   ├── db/                # models.py(ORM), session.py, base.py
│   │   ├── schemas/           # subscription.py(가격·티어·체험), bid.py, payment.py ...
│   │   ├── services/          # 도메인 로직 (아래 §5)
│   │   └── tasks/             # Celery 태스크 (아래 §5)
│   ├── alembic/versions/      # 마이그레이션 (head: d9f3a1b7c204 — leads 테이블)
│   ├── templates/             # bid_detail.html (SSR)
│   ├── tests/                 # pytest (359건)
│   └── main.py                # 앱 진입점 (+ /bid/{no}, /sitemap.xml 마운트)
├── infra/
│   ├── docker-compose.prod.yml
│   ├── deploy.sh              # ★ 배포 진입점 (§7)
│   ├── .env.production        # ★ 비밀키 (git 제외, 서버에만)
│   └── nginx/
│       ├── conf.d/            # default.conf(웹), api.bideasy.kr.conf
│       └── html/              # 웹 페이지 (account/admin/calculator/compare/dashboard/
│                              #   favorites/guide/index/login/pricing/search/signup/terms)
├── frontend/                  # Flutter 앱 (부차)
├── docs/                      # design/ product/ technical/ TROUBLESHOOTING.md
└── claude.md                  # ← 이 문서
```
> **크롬 익스텐션은 이 폴더에 없음** — 사이드 레포 `Bideasy-Extension/`.
>
> 💡 **레포 4개를 한 창에서 보려면** `bideasy.code-workspace` 를 여세요 (VS Code/Cursor). 4개가 `C:\dev\bideasy-suite\` 아래 **형제 폴더**로 있는 것을 전제로 상대경로 참조합니다 — 폴더를 옮기면 이 파일의 `path` 도 함께 고치세요.
>
> 📂 **작업 루트 = `C:\dev\`** (2026-08-01 통합). BidEasy 4종은 `C:\dev\bideasy-suite\`, 다른 개발 프로젝트는 `C:\dev\` 직하. Claude Code 는 반드시 **`C:\dev\bideasy-suite\Bideasy`** 에서 실행해야 메모리가 붙습니다(프로젝트 키 `C--dev-bideasy-suite-Bideasy`).

---

## 4. 백엔드 — 엔드포인트 그룹

`backend/app/api/v1/endpoints/` (전부 `/api/v1/*` 마운트):

| 파일 | 핵심 책임 |
|---|---|
| `auth.py` | 회원가입/로그인(JWT), 소셜(kakao/naver) |
| `users.py` | 프로필(면허·지역·시공능력·실적), `/users/me`, `/users/me/trial` |
| `bids.py` | **피드/검색(`get_feed`, DB-merge)**, 계산, 관심(favorite), 추적(track), 자격(qualification), A값(`PUT /{no}/a_value`, scrape-avalue), context/batch-context |
| `ai.py` | AI 분석(요약·독소조항). 자격블록은 캐시분리(누수수정). 레이트리밋(Free 1회/일) |
| `analysis.py` | 첨부 심층분석(Deep, Pro+) |
| `payments.py` | **결제·구독** — 토스 billing + **페이플** prepare/callback + `/provider`. §6 |
| `points.py` | 포인트 |
| `agency.py`·`smart_bid.py`·`prediction.py` | 기관 프로파일·ML(경쟁예측·사정률·추천) — Pro/Pro+ |
| `pages.py` | **SSR** 공고상세 `/bid/{no}` + `/sitemap.xml` (SEO 핵심) |
| `notifications.py` | 인앱 알림 |
| `leads.py` | 무료 자격 진단 리드(`/leads/diagnose`·`/capture`·`/consent-texts`) — 공개·IP 레이트리밋, 캡처 시 **동의 증적 기록** |
| `unsubscribe.py` | **수신거부**(공개·무인증) — `GET /unsubscribe/status`(조회) · `POST /unsubscribe`(처리·RFC 8058 원클릭). 서명 토큰 |
| `optin.py` | **더블 옵트인 확인**(공개·무인증, 리드·회원 공용) — `GET /optin/status`(조회) · `POST /optin`(확정). 확인 전에는 `sendable_filter` 가 광고를 막는다 |
| `health.py` | `/health` |
| `admin/*` | 관리자 전용 (`require_admin` 가드). 아웃바운드 관련: `consents.py`(증적 검색·발송가능 규모)·`outbound.py`(발송 원장·미리보기·테스트 발송) |

---
