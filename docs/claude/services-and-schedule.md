# 서비스와 Celery 스케줄

이 문서는 2026-12-07에 CLAUDE.md를 200줄 미만으로 줄이면서, 원문 줄을 지우지 않고 그대로 옮긴 것이다. 규칙의 정본은 저장소 루트 `CLAUDE.md`다. 금지·승인·보안 규칙은 루트 `CLAUDE.md`에 남아 있다.

## 5. 서비스 & Celery 스케줄

**핵심 서비스** (`backend/app/services/`):
- `calculator.py` — 투찰가 계산(핵심). `crawler.py` — 멀티카테고리(공사/용역/물품) fan-out 수집.
- `billing.py`(토스) / **`payple.py`(페이플)** — 빌링키 발급·청구. `payments_refund.py` — 환불.
- `qualification_checker.py` — 자격 판정(PASS/FAIL + 뱃지). `attachment_avalue.py` — A값 Tier2(첨부 HWP/PDF 파싱).
- `bid_detail.py` — 단건조회(inqryDiv=2 + 멀티카테고리). `opening_result*.py` — 개찰결과 누적.
- **아웃바운드**: `consent.py`(동의 문구 정본·증적·**발송 판정 단일 소스**) → `nurture.py`(**유일 발송 진입점**: 게이트→멱등→렌더→전송→원장) → `email_templates.py`(법정 표기 강제) → `mailer.py`(SES raw). 상세 런북 `docs/OUTBOUND_EMAIL.md`.
- `llm_agent.py`·`ai_analyzer.py`·`document_parser.py`·`tips_generator.py` — AI 파이프라인.
- ML: `prediction_service.py`·`bidrate_prediction_service.py`·`participant_prediction_service.py`·`agency_profiler.py`·`simulation_service.py`·`winning_rate.py`.

**Celery beat 스케줄** (`core/celery_app.py`, 시각=KST):
| 시각 | 태스크 | 내용 |
|---|---|---|
| 03:00 | `billing.charge_due_subscriptions` | 자동결제 갱신 (토스/페이플 분기) |
| 06:00 | `notices.crawl_daily` | 일일 공고 수집 |
| 06:30 | `notices.backfill_avalue` | A값 Tier2 백필 |
| 06:40 | `notices.crawl_basis_amount` | 공사 기초금액·A값 tier0 수집 |
| 07:00 | `recommend.send_matches` | 자격 맞춤 추천 발송 |
| 09:00 | `admin_report.send_daily` | 관리자 일일 리포트 |
| 10:00 | `trial.send_expiry_reminders` | 체험 만료 리마인드 |
| 10:30 | `deadline.send_reminders` | 마감 리마인더(D-3/1/day) |
| 19:00 | `verification.daily_crawl_opening_results` | 개찰결과 누적 |
| 19:30 | `opening_stats.rebuild` | 누적 개찰 통계 재집계 |
| 20:00 | `verification.daily_verify_predictions` | 예측 검증 |
| 20:30 | `mock_bid.score` | 모의투찰 채점·등수 백필 |
| 月 04:00 | `autocalibrate.recalibrate_strategy` | 전략 재보정 |
| 月 08:00 | `content.weekly_data_story` | 데이터스토리 주간 초안(유예 `publish_at` 부여) |
| 月 21:00 | `mock_bid.weekly_report` | 모의투찰 게이트·표본품질·오답노트 성적표 |
| 10:10 | `trial.send_onboarding_sequence` | 체험 온보딩 광고 3종(D1·D3·D7, 확인자만) |
| 火 08:00 | `nurture.send_lead_matches` | 리드 주간 신규 매칭(광고, 확인자만) |
| 매시 05분 | `content.publish_scheduled` | 예약·유예 도래 draft 자동 발행 |
| 매시 15분 | `mock_bid.register` | 마감 2시간 이내 모의투찰 사전 등록 |
| 1일 05:00 | `notices.purge_old` | 오래된 공고 정리 |

---
