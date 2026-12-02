"""SSR 공개 페이지(SEO) 회귀 — /search 초기 목록과 /bid 상태코드.

배경: 정적 /search 셸에는 공고 링크가 하나도 없어 크롤러가 /bid/* 로 갈 내부
경로가 없었고, 없는 공고는 200+noindex(soft-404)로 응답했다.
"""
from datetime import datetime, timedelta

import pytest

from app.api.v1.endpoints import pages
from app.db import models


NOW_KST = datetime(2026, 7, 16, 9, 0)


@pytest.fixture
def frozen_now(monkeypatch):
    monkeypatch.setattr(pages, "_current_naive_kst", lambda: NOW_KST)
    return NOW_KST


@pytest.fixture
def no_remote_fetch(monkeypatch):
    """`_resolve_notice` 의 OpenAPI 폴백을 막는다(테스트가 외부망을 타지 않도록)."""
    def _boom(bid_no, db):
        raise RuntimeError("remote fetch disabled in tests")

    monkeypatch.setattr(pages, "get_bid_context", _boom)


def _notice(bid_no, *, days_left, title="테스트 공고", **kw):
    return models.Notice(
        bid_no=bid_no,
        title=title,
        basic_price=kw.pop("basic_price", 1_000_000),
        start_date=NOW_KST - timedelta(days=1),
        end_date=NOW_KST + timedelta(days=days_left),
        **kw,
    )


def test_search_page_renders_bid_links_in_deadline_order(client, db_session, frozen_now):
    db_session.query(models.Notice).delete()
    db_session.add_all(
        [
            _notice("SSR-LATE-001", days_left=9, title="늦게 마감"),
            _notice("SSR-SOON-002", days_left=1, title="곧 마감"),
            # 마감된 공고는 노출 대상이 아니다.
            _notice("SSR-CLOSED-003", days_left=-1, title="이미 마감"),
        ]
    )
    db_session.flush()

    response = client.get("/search")

    assert response.status_code == 200
    body = response.text
    assert '/bid/SSR-SOON-002' in body
    assert '/bid/SSR-LATE-001' in body
    assert 'SSR-CLOSED-003' not in body
    # 마감 임박순 — 곧 마감이 먼저.
    assert body.index("SSR-SOON-002") < body.index("SSR-LATE-001")


def test_search_page_caps_initial_list(client, db_session, frozen_now, monkeypatch):
    monkeypatch.setattr(pages, "SEARCH_SSR_LIMIT", 2)
    db_session.query(models.Notice).delete()
    db_session.add_all([_notice(f"SSR-CAP-{i:03d}", days_left=i + 1) for i in range(5)])
    db_session.flush()

    response = client.get("/search")

    assert response.text.count('href="/bid/') == 2


def test_search_page_survives_empty_notice_table(client, db_session, frozen_now):
    db_session.query(models.Notice).delete()
    db_session.flush()

    response = client.get("/search")

    assert response.status_code == 200
    assert 'href="/bid/' not in response.text


def test_bid_page_returns_404_for_unknown_notice(client, db_session, no_remote_fetch):
    db_session.query(models.Notice).delete()
    db_session.flush()

    response = client.get("/bid/NO-SUCH-NOTICE-001")

    # soft-404(200+noindex) 대신 실제 404 — purge 로 사라진 URL 을 색인에서 빼기 위함.
    assert response.status_code == 404
    assert '<meta name="googlebot" content="noindex, follow">' in response.text
    assert 'name="robots" content="noindex"' not in response.text.lower()
    assert response.headers.get("x-robots-tag") == "googlebot: noindex, follow"


def test_bid_page_google_noindex_only_closed_notice_still_indexable_by_others(
    client, db_session, frozen_now, no_remote_fetch
):
    db_session.query(models.Notice).delete()
    db_session.add(_notice("SSR-CLOSED-200", days_left=-3, title="마감된 공고입니다"))
    db_session.flush()

    response = client.get("/bid/SSR-CLOSED-200")

    assert response.status_code == 200
    assert "마감된 공고" in response.text
    assert '<meta name="googlebot" content="noindex, follow">' in response.text
    assert 'name="robots" content="noindex"' not in response.text.lower()
    assert response.headers.get("x-robots-tag") == "googlebot: noindex, follow"


def test_bid_page_renders_active_notice_without_closed_notice(
    client, db_session, frozen_now, no_remote_fetch
):
    db_session.query(models.Notice).delete()
    db_session.add(_notice("SSR-OPEN-200", days_left=5, title="진행중 공고"))
    db_session.flush()

    response = client.get("/bid/SSR-OPEN-200")

    assert response.status_code == 200
    assert "진행중 공고" in response.text
    assert "마감된 공고" not in response.text


def test_bid_page_is_noindex_for_google_only_and_hides_login_wall(
    client, db_session, frozen_now, no_remote_fetch
):
    """공고 상세는 구글만 색인 제외 — 네이버(Yeti) 등 다른 로봇은 색인 가능."""
    db_session.query(models.Notice).delete()
    db_session.add(_notice("SSR-GBOT-200", days_left=5, title="구글 제외 공고"))
    db_session.flush()

    response = client.get("/bid/SSR-GBOT-200")
    html = response.text

    assert '<meta name="googlebot" content="noindex, follow">' in html
    assert 'name="robots" content="noindex"' not in html.lower()
    assert response.headers.get("x-robots-tag") == "googlebot: noindex, follow"
    assert "로그인하고 AI 분석" not in html
    assert 'id="ai-card" style="display:none;"' in html


def test_search_tool_page_has_no_noindex(client, db_session, frozen_now):
    db_session.query(models.Notice).delete()
    db_session.flush()
    response = client.get("/search")
    assert response.status_code == 200
    assert 'name="robots" content="noindex"' not in response.text.lower()


def test_homepage_static_html_has_no_noindex():
    from pathlib import Path

    index = (Path(__file__).resolve().parents[2] / "infra" / "nginx" / "html" / "index.html").read_text(
        encoding="utf-8"
    )
    assert "noindex" not in index.lower()


def test_blog_published_page_has_no_noindex(client):
    response = client.get("/blog/a-value-guide")
    assert response.status_code == 200
    assert "noindex" not in response.text.lower()


def test_static_unknown_paths_return_404_not_home():
    """없는 주소가 홈을 200 으로 돌려주면 중복 페이지가 무한히 생긴다(soft-404)."""
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "infra" / "nginx"
    conf = (root / "conf.d" / "default.conf").read_text(encoding="utf-8")
    assert "try_files $uri $uri.html $uri/ /index.html;" not in conf
    assert "try_files $uri $uri.html $uri/ =404;" in conf
    assert "error_page 404 /404.html;" in conf
    page = (root / "html" / "404.html").read_text(encoding="utf-8")
    assert '<meta name="robots" content="noindex">' in page



# ── 하한율 금액대는 추정가격 기준 (2026-10-22) ──
def _llp(html):
    import re as _re
    m = _re.search(r'낙찰하한율</span><span class="v">([\d.]+)%', html)
    return float(m.group(1)) if m else None


def test_bid_page_lower_limit_uses_estimated_price_band(client, db_session, frozen_now, no_remote_fetch):
    """추정가격 9.5억·기초금액 10.45억·공고 명시값 없음 → 10억 미만 티어 89.745 (기초금액으로 찾으면 틀린 88.745)."""
    db_session.query(models.Notice).delete()
    db_session.add(_notice("SSR-LL-EST", days_left=5, basic_price=950_000_000,
                           basis_amount=1_045_000_000, contract_type="CONSTRUCTION"))
    db_session.flush()
    assert _llp(client.get("/bid/SSR-LL-EST").text) == 89.745


def test_bid_page_lower_limit_prefers_notice_rate(client, db_session, frozen_now, no_remote_fetch):
    db_session.query(models.Notice).delete()
    db_session.add(_notice("SSR-LL-NOTICE", days_left=5, basic_price=2_000_000_000,
                           basis_amount=2_200_000_000, contract_type="CONSTRUCTION",
                           lower_limit_rate=87.995))
    db_session.flush()
    html = client.get("/bid/SSR-LL-NOTICE").text
    assert _llp(html) == 87.995
    assert "lower_limit_rate: 87.995" in html  # 아래 계산기도 같은 요율로 계산한다
