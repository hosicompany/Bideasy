# 새 컴퓨터 세팅

이 문서는 2026-12-07에 CLAUDE.md를 200줄 미만으로 줄이면서, 원문 줄을 지우지 않고 그대로 옮긴 것이다. 규칙의 정본은 저장소 루트 `CLAUDE.md`다. 금지·승인·보안 규칙은 루트 `CLAUDE.md`에 남아 있다.

## 6-1. 새 컴퓨터 세팅 (개발 환경 재구성)

레포만 clone 하면 **코드·문서·배포 권한 전부** 따라온다. 다음 3개만 추가로 필요:

```bash
git clone https://github.com/hosicompany/Bideasy.git && cd Bideasy
gh auth login                                    # PR·머지·배포 버튼용 (scope: repo, workflow)
pip install -r backend/requirements.txt          # Python 3.12
cd backend && pytest                             # 통과 확인 (기준 §8)
```

- **서버 SSH 키는 필요 없다** — 배포는 GitHub Actions 버튼(§7). 로컬에서 서버에 붙지 않는다.
- **AWS 키**(`~/.aws/credentials` 프로필 `bideasy`)는 SES 관리 작업에만 필요. 새 PC 로 옮기지 말고, 필요할 때 IAM 콘솔에서 새로 발급하는 게 안전하다(구 키는 폐기).
- `backend/bideasy.db`(로컬 SQLite)·`.env` 는 git 에 없다 — 테스트는 in-memory 라 없어도 통과한다.
- ⚠️ 옮기지 말 것: `infra/.env.production`(서버에만), `PATENT.md`·`MORNING_CHECKLIST.md`·`OVERNIGHT_REPORT.md`(§9).

---
