# 수동 배포와 LLM 실호출 검증

이 문서는 2026-12-07에 CLAUDE.md를 200줄 미만으로 줄이면서, 원문 줄을 지우지 않고 그대로 옮긴 것이다. 규칙의 정본은 저장소 루트 `CLAUDE.md`다. 금지·승인·보안 규칙은 루트 `CLAUDE.md`에 남아 있다.

### 수동 경로 (서버 직접 접속 시)
서버(Lightsail)에서 **백엔드는 Docker 컨테이너**로 구동 → `alembic`은 호스트 PATH에 없음(컨테이너 내부에만).

```bash
# 표준 배포 (코드 pull + 이미지 재빌드 + 롤링 재시작 + 마이그레이션)
cd ~/Bideasy/infra && ./deploy.sh deploy
```
`deploy.sh`가 자동 수행: `git pull origin master` → `dc build app celery_worker celery_beat` → **`dc run --rm --no-deps app alembic upgrade head`** → 롤링 재시작(app → celery_worker → nginx reload → celery_beat) → 헬스체크.
- ⚠️ **마이그레이션이 재시작보다 먼저다**(2026-08-13 순서 교정, §함정 19). 새 코드가 새 테이블을 즉시 쓰므로 스키마가 먼저 준비돼야 하고, `run --rm` 이라 마이그레이션이 도는 동안 구 app 이 계속 서비스한다.
- 기타: `./deploy.sh {status|logs|backup|rollback|ssl-init}`. 프로젝트명 `-p infra` 고정.
- 마이그레이션만 수동: `docker compose -f docker-compose.prod.yml --env-file .env.production -p infra exec app alembic upgrade head`
- **현재 마이그레이션 head**: `f7c4a2e18b53` (opening_stats — 누적 개찰 통계). ✅ **운영 적용됨**(#90 이 2026-08-08 15:35 KST Actions 배포로 나가며 `alembic upgrade head` 수행 — 08-09 확인). 거슬러 `b6f1d3a48c27`(notice a_value·net_cost BigInteger) → `a3e9c7b25f14`(기초금액·A값 tier0 컬럼) → `c2f7a5e91d80` → `d4e8b2c96f31`(opening_participants — 모의투찰 참가자) → `b9d2f4a71c60`(mock_bid price BigInteger) → `a7e3f9c25b18`(모의투찰 테이블) → `d4a8c1b6e293`(notice 입찰방식 필드) → `e6b3d0c5a419`(블로그 검수 게이트) → `c8e5b1f37d94`(email_suppressions) → `a9d3f5c17e42`(발송 원장) → `f4c1e8a92b37`(수신동의 증적) → `b7e2c4f9a801`(blog blocks) → `d9f3a1b7c204`(leads).

### 8-1. LLM 실호출 검증 (pytest 로는 못 잡는다)

모킹은 "우리 코드가 부르더라"까지만 증명한다. 키·모델명·토큰 예산이 맞는지는 **진짜 부를 때만**
드러난다 — 2026-08-02 에 테스트가 전부 green 인 상태로 정본 모델이 한 번도 성공한 적이 없었고
Deep 이 폴백으로만 돌던 게 그래서였다(§함정 18). `llm_gateway` 나 모델 설정을 건드리면 배포 후
아래를 돌린다:

```bash
# 로컬에서 프로덕션 컨테이너로 스크립트를 흘려보낸다 (서버에 파일을 남기지 않는다)
ssh -i ~/.ssh/lightsail_bideasy.pem ubuntu@api.bideasy.kr \
    'docker exec -i bideasy_app python -' < probe.py
```

`docker exec` 여야 한다 — `docker compose exec` 는 지금의 `--env-file` 을 새로 주입해서
재배포 전에도 "반영됨"으로 보인다(§함정 21).

probe 가 지켜야 할 것 둘:
- **폴백을 끄고 primary 만 부른다.** 폴백을 켜면 "돌긴 도네"로 보여서 정본 모델의 실패가 그대로 숨는다.
- **`resp.model` 을 찍어 요청 모델과 실응답 모델을 대조한다.** OpenRouter 는 라우팅을 바꿀 수 있다.

대상은 4개 용도 전부: `LLM_MODEL_ANALYSIS` · `LLM_MODEL_DEEP` · `LLM_MODEL_SUPPORT` ·
`CONTENT_LLM_MODEL` (`cheap_model()` 은 보통 `LLM_MODEL_ANALYSIS` 와 같은 모델이라 함께 커버된다).

**2026-08-03 실측 = 4/4 성공**, 전부 요청 모델과 실응답 모델 일치:
`gpt-4o-mini`(2.8s) · `gpt-5-nano`(3.2s, **폴백 아님**) · `gpt-4o-mini`(0.7s) · `claude-sonnet-5`(2.7s).
⚠️ `gpt-5-nano` 는 **출력 265토큰 중 192토큰(72%)을 추론에 썼다.** 추론형 모델을 짧은 예산으로
부르면 본문이 빈 채로 온다 — Deep 은 `LLM_MAX_TOKENS_DEEP=16000` 이라 안전하지만, 새 호출부를
만들 때 `max_tokens` 를 아끼면 그 자리에서 재현된다.

