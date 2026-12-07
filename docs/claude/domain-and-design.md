# 핵심 도메인 로직과 디자인 시스템

이 문서는 2026-12-07에 CLAUDE.md를 200줄 미만으로 줄이면서, 원문 줄을 지우지 않고 그대로 옮긴 것이다. 규칙의 정본은 저장소 루트 `CLAUDE.md`다. 금지·승인·보안 규칙은 루트 `CLAUDE.md`에 남아 있다.

## 10. 핵심 도메인 로직

- **투찰가 안전성**: 낙찰하한율 미만 → 무조건 `DANGER`. 1원단위 절사 `math.floor(price/10)*10`.
- **A값**(사후정산 비목 10종 합 — 국민연금·건보·노인장기요양·퇴직공제부금·산업안전보건관리비 등. **산재·고용보험은 포함 안 됨**, #137): **기초금액 API 응답의 구성요소 10종 합계(tier0)로 수집**(2026-08-08 #78 — 종전 "어떤 조달청 OpenAPI에도 없음"은 오판이었고 현재 보유분 전부 tier0). 폴백 = 익스텐션 보고·첨부파싱. `Notice.a_value` 캐시. 공사만 영향, 물품은 A값칸 숨김.
- **검색**: OpenAPI `bidNtceNm` 필터 불안정 → 키워드 관련도 post-filter + DB-merge(정적 `opening_results_*.json` + 누적 `OpeningResult` 테이블).
- **자가보정**: `load_records(db=)`가 정적+누적 병합 → 백테스트·전략 재보정.

---

## 11. 디자인 시스템 (웹/앱 공통 토큰)

```
primaryBlue  #3182F6   배경 #F2F4F6   surface #FFFFFF
textMain #191F28   textSub #8B95A1   safe #34C759   danger #FF3B30
```
- 폰트: Web/Android = Pretendard, iOS = System. 카드 Radius 20px / Border 1px #E5E8EB.
- 톤앤매너: **해요체·친근** ("사장님, 이 부분 조심하셔야 해요!"). 건조한 명사형 금지.

