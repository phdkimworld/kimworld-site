#!/usr/bin/env python3
"""김박사 건강몰 빌드 검사(쿠팡 API 없이 가짜 데이터로)."""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import health_build as hb  # noqa: E402


def main() -> int:
    test_threads_post()
    test_research_pages()
    test_unit_price_and_dedupe()
    test_compare_box()
    test_og_image()
    test_app_install()
    test_go_short_links()
    test_shorten_links()
    test_fb_stats()
    test_fb_daily()
    test_reel_caption()
    test_liver_note()
    test_landing_first_screen_and_badges()
    c = hb.cfg()
    assert hb.check(c) == [], hb.check(c)
    # 금지 낱말 검사가 실제로 잡는지
    bad = json.loads(json.dumps(c))
    bad["guides"][0]["intro"] += " 이 제품은 치료 효과가 있다"
    assert any("치료" in e for e in hb.check(bad))
    # 질병·의약품 낱말이 든 상품 이름은 빠진다
    items = [{"name": "오메가3 1000 고혈압 예방", "url": "https://link.coupang.com/a/x"},
             {"name": "오메가3 180캡슐", "url": "https://link.coupang.com/a/y", "price": 19900},
             {"name": "오메가3 180캡슐", "url": "https://link.coupang.com/a/z"}]
    kept = hb.clean(items, c["drop_words"], c["guides"][0]["match"])
    assert hb.clean([{"name": "코카콜라 제로", "url": "https://link.coupang.com/a/q"}], c["drop_words"], c["guides"][0]["match"]) == []
    assert [p["url"] for p in kept] == ["https://link.coupang.com/a/y"], kept
    # 검색 순서: 한 번도 안 받은 것 → 오래된 것
    cat = {"at": {f"{g['slug']}|{k}": "2026-11-19 10:00" for g, k in hb.pairs(c)}}
    cat["at"]["lutein|루테인"] = "2026-11-01 00:00"
    del cat["at"]["coq10|코큐텐"]
    assert [(g["slug"], k) for g, k in hb.plan(c, cat)][:2] == [("coq10", "코큐텐"), ("lutein", "루테인")]
    # 한 번에 같은 성분 두 번 안 함
    cat2 = {"at": {f"{g['slug']}|{k}": "2026-11-19 10:00" for g, k in hb.pairs(c)}}
    cat2["at"]["omega3|오메가3"] = cat2["at"]["omega3|rTG 오메가3"] = "2026-11-01 00:00"
    assert [g["slug"] for g, _ in hb.plan(c, cat2)][0] == "omega3" and len({g["slug"] for g, _ in hb.plan(c, cat2)}) == len(hb.plan(c, cat2))
    # 누적: 새 것이 앞, 14일 지난 것은 빠짐, 중복 이름 하나
    old = [{"name": "A", "url": "u", "seen": "2026-11-01"}, {"name": "B", "url": "u", "seen": "2026-11-18"}]
    m = hb.merge([{"name": "C", "url": "u"}, {"name": "B", "url": "u"}], old, "2026-11-20", 24, 14)
    assert [x["name"] for x in m] == ["C", "B"] and m[1]["seen"] == "2026-11-20"
    # 빌드: 상품 링크는 sponsored, 대가성 문구, noindex는 best만, sitemap에 best 없음
    cat = {"updated": "2026-11-19 12:00", "best": [{"name": "홍삼정", "url": "https://link.coupang.com/a/b", "price": 30000}],
           "products": {"omega3": kept}, "at": {"omega3": "2026-11-19 12:00"}}
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        assert hb.build(c, cat, out) == 0
        g = (out / "guide/omega3/index.html").read_text(encoding="utf-8")
        assert 'rel="sponsored nofollow noopener"' in g and hb.DISCLOSURE in g
        assert '<link rel="canonical" href="https://health.drkimworld.com/guide/omega3/">' in g
        assert "noindex" not in g and '"@type": "Article"' in g
        assert "noindex" in (out / "best/index.html").read_text(encoding="utf-8")
        # 애드센스: 색인 페이지에만 계정 코드, noindex 페이지에는 없음, ads.txt
        # 12-01: 구매 페이지(홈·가이드)는 광고 끔, 성분 가이드 목록 같은 정보 페이지에는 계정 코드
        assert "pagead2.googlesyndication.com" not in g and "pagead2.googlesyndication.com" not in (out / "index.html").read_text(encoding="utf-8")
        assert "pagead2.googlesyndication.com" in (out / "guide/index.html").read_text(encoding="utf-8")
        assert "pagead2.googlesyndication.com" not in (out / "best/index.html").read_text(encoding="utf-8")
        assert (out / "ads.txt").read_text().startswith("google.com, pub-")
        # 몰 유입 추적: 모든 페이지에 건강몰 추적(site='health'), 진열 줄에 자리 이름(data-sub)
        for f in out.rglob("*.html"):
            if 'http-equiv="refresh"' in f.read_text(encoding="utf-8"):
                continue  # 12-08 쇼츠 짧은 주소(/<번호>/) — 바로 맞춤 페이지로 넘어감, 추적은 도착 페이지(utm_medium=typed)
            assert "api.drkimworld.com/v1/mhit" in f.read_text(encoding="utf-8") and "SITE='health'" in f.read_text(encoding="utf-8"), f
            assert "mk_cu" in f.read_text(encoding="utf-8") and "u:U" in f.read_text(encoding="utf-8"), f"{f}: 사람(세션) 단위 쿠팡 클릭(u) 없음 — 12-08"
        assert 'data-sub="g-omega3"' in g
        sm = (out / "sitemap.xml").read_text(encoding="utf-8")
        # 12-02 RSS(네이버 RSS 제출): 올바른 XML, 가이드마다 항목, 모든 페이지에 alternate 링크
        import xml.etree.ElementTree as ET
        rs = ET.fromstring((out / "rss.xml").read_text(encoding="utf-8"))
        its = rs.findall("./channel/item")
        assert len(its) >= len(c["guides"]) and all(i.find("pubDate").text and i.find("link").text.startswith("http") for i in its)
        assert 'type="application/rss+xml"' in g
        # 12-15 카톡으로 보내기: 가이드·글 페이지 공유 줄 맨 앞에 카카오 버튼(키는 health.yaml)
        assert 'class="s6" data-k="' + c["kakao_js_key"] + '"' in g and ".Share.sendScrap({requestUrl:ku})" in g
        enc = "{http://purl.org/rss/1.0/modules/content/}encoded"
        assert all("<img " in (i.find(enc).text or "") and i.find("enclosure") is not None for i in its)
        nres = len(hb.load_research()); assert "/best/" not in sm and sm.count("<url>") == 3 + len(c["guides"]) + (1 + nres if nres else 0) + ((1 + len(hb.load_shop()["groups"])) if hb.load_shop().get("groups") else 0) + sm.count("/p/</loc>") + sm.count("/blog/</loc>") + len(list((out / "blog").glob("*/index.html"))) + sm.count("/blog/c/")  # 12-02 전체 제품(/shop/), 12-11 블로그 글(색인)
        # 12-11 운영자 "검색으로 들어오는 페이지는 네이버 블로그처럼 분리": /p/ 랜딩은 noindex, /blog/<글>/ 이 색인·사이트맵·RSS
        assert not [f for f in (out / "p").glob("*/index.html") if 'content="index' in f.read_text(encoding="utf-8")] and "/p/" not in sm.replace("/p/</loc>", "")
        _bl = list((out / "blog").glob("*/index.html"))
        if hb.blog_posts():
            assert _bl and (out / "blog/index.html").exists()
            for f in _bl:
                s_ = f.read_text(encoding="utf-8")
                assert 'content="index' in s_ and '"BlogPosting"' in s_ and f"/blog/{f.parent.name}/</loc>" in sm, f
                assert s_.index('class="btx"') < s_.index('class="grid"') and "광고" in s_ and 'rel="sponsored nofollow noopener"' in s_, f  # 글 먼저, 제품은 끝에
                m_ = re.search(r'data-sub="([^"]+)"', s_); assert m_ and re.fullmatch(r"[a-z0-9_-]{1,60}", m_.group(1)), f  # 워커 자리 이름 규칙
            assert any("/blog/" in i.find("link").text for i in its)  # RSS(네이버)에도 블로그 글
        _pi = [f for f in (out / "p").glob("*/index.html") if 'content="index' in f.read_text(encoding="utf-8")]
        assert all('<article class="ptxt">' in f.read_text(encoding="utf-8") or 'id="sbox"' in f.read_text(encoding="utf-8") for f in _pi) and all(f"/p/{f.parent.name}/</loc>" in sm for f in _pi)  # 12-05 색인 페이지 = 글 전문·요지 있고 사이트맵에 있음
        for f in out.rglob("*.html"):
            s = f.read_text(encoding="utf-8")
            if 'http-equiv="refresh"' in s:
                continue
            assert hb.DISCLOSURE in s, f
            for w in ("완치", "특효", "효과 보장"):
                assert w not in s, (f, w)
    # 퍼널 자리: 켜면 그 가이드에 상자가 나온다
    c2 = json.loads(json.dumps(c))
    c2["funnels"] = {"guide-omega3": {"title": "t", "text": "x", "url": "https://example.com/f"}}
    with tempfile.TemporaryDirectory() as d:
        hb.build(c2, cat, Path(d))
        # 12-01: 가이드는 구매 집중 — 영상 상자(퍼널)는 가이드에 안 넣는다
        assert 'data-slot' not in (Path(d) / "guide/omega3/index.html").read_text(encoding="utf-8")
        assert 'data-slot' not in (Path(d) / "guide/lutein/index.html").read_text(encoding="utf-8")
    # 시청자 프로필(2026-11-24): 가이드마다 기본 프로필 상자는 보이고 나머지는 숨김, 진열 정렬 버튼, 추적에 프로필 표(aud·profile_map), 쿠팡 하위 ID에 p<코드>
    with tempfile.TemporaryDirectory() as d:
        hb.build(c, cat, Path(d))
        g = (Path(d) / "guide/omega3/index.html").read_text(encoding="utf-8")
        assert '<section class="pf" data-pf="blood" data-def="1">' in g and '<section class="pf" data-pf="eye" hidden>' in g
        assert 'class="pm"' in g and "이런 조건의 제품" in g
        assert 'class="sortbar"' in g and 'data-per=' in g and 'id="cautions"' in g and 'id="fn"' in g
        assert '"dryeye-omega3":"eye"' in g and "'p'+PFX" in g and "hmEv" in g
        # 12-01 구매 전환: 기준 상자 → 제품이 맨 위, 프로필·기능성·주의사항은 접힌 '자세히' 안(상품과 떨어진 아래, 질병 문장 상품 옆에 없음)
        assert g.index('class="kbox"') < g.index('id="items"') < g.index('id="more"') < g.index('class="pf"') < g.index('id="cautions"')
    bad = json.loads(json.dumps(c))
    bad["profile_map"] = {"x-long": "nope"}
    bad["profiles"][0]["steps"] = ["치료에 좋습니다"]
    errs = hb.check(bad)
    assert any("profile_map" in e for e in errs) and any("금지 낱말" in e for e in errs), errs
    # 영양제가 아닌 상품은 진열에서 빠진다(2026-11-24)
    gp = next(x for x in c["guides"] if x["slug"] == "probiotics")
    junk = [{"name": "궁 반려동물 유산균 동결건조간식", "url": "https://link.coupang.com/a", "price": 1000}, {"name": "서울우유 요거트 프로바이오틱스", "url": "https://link.coupang.com/b", "price": 1000},
            {"name": "락토핏 생유산균 프로바이오틱스 60포", "url": "https://link.coupang.com/c", "price": 1000}]
    kept = [p["name"] for p in hb.gclean(c, gp, junk)]
    assert kept == ["락토핏 생유산균 프로바이오틱스 60포"], kept
    # 12-02 전체 제품(/shop/): 운영자 목록 진열 — 분류 페이지·쿠팡 대가성 링크
    with tempfile.TemporaryDirectory() as _d:
        _o = Path(_d); hb.build(hb.cfg(), hb.load_cat(), _o)
        if hb.load_shop().get("groups"):
            _si = (_o / "shop/index.html").read_text(encoding="utf-8")
            _sp = (_o / f"shop/{hb.load_shop()['groups'][0]['slug']}/index.html").read_text(encoding="utf-8")
            assert "전체 제품" in _si and 'rel="sponsored nofollow noopener"' in _sp and "추천·보증이 아닙니다" in _sp
        # 12-02 통합 검색: 색인·검색 페이지·머리말 검색창
        _ix = json.loads((_o / "search.json").read_text(encoding="utf-8"))
        assert {"g", "x"} <= {e["t"] for e in _ix} and all(e.get("n") and e.get("u") for e in _ix)
        assert 'id="sq"' in (_o / "search/index.html").read_text(encoding="utf-8") and 'class="hs"' in (_o / "index.html").read_text(encoding="utf-8")
    print("health ok")
    return 0


def test_shorten_links():
    """검색이 준 긴 쿠팡 주소는 단축 링크로, 한 번 만든 것은 다시 묻지 않음, 못 만든 것은 그대로."""
    L = "https://link.coupang.com/re/AFFSDP?lptag=AF1&subid=hmx&pageKey=%d&itemId=2&vendorItemId=3"
    calls = []

    def maker(us, sid, a, s):
        calls.append((len(us), sid))
        return {u: "https://link.coupang.com/a/x1" for u in us if "/products/1?" in u}
    cat = {"products": {"omega3": [{"name": "가", "url": L % 1}, {"name": "나", "url": L % 9}]}}
    assert hb.shorten(cat, {"omega3": "hmomega"}, "", "", maker) == 1 and calls == [(2, "hmomega")]
    a, b = cat["products"]["omega3"]
    assert a["url"] == "https://link.coupang.com/a/x1" and "/re/" in b["url"]
    cat["products"]["omega3"] = [{"name": "가", "url": L % 1}]
    assert hb.shorten(cat, {}, "", "", maker) == 1 and len(calls) == 1
    cat = {"products": {"omega3": [{"name": "가", "url": L % 1, "seen": "2027-01-01"}, {"name": "나", "url": L % 9, "seen": "2027-01-01"}, {"name": "다", "url": L % 8, "seen": "2027-01-02"}]}}
    hb.shorten(cat, {}, "", "", maker, today="2027-01-02")
    assert [p["name"] for p in cat["products"]["omega3"]] == ["가", "다"]
    # 묶음에 판매 끝난 것만 남아도 전에 된 상품이 같이 되면 빼고, 쿠팡이 통째로 실패하면 그대로 둔다
    for mk, left in ((maker, []), (lambda *a: {}, ["나"])):
        cat = {"short": {"omega3|https://www.coupang.com/vp/products/1?itemId=2&vendorItemId=3": "https://link.coupang.com/a/x1"}, "products": {"omega3": [{"name": "나", "url": L % 9, "seen": "2027-01-01"}]}}
        hb.shorten(cat, {}, "", "", mk, today="2027-01-02")
        assert [p["name"] for p in cat["products"]["omega3"]] == left


def test_threads_post():
    """Threads @drkimworld 하루 글(scripts/health_threads.py): 500자 이내, 쿠팡 링크 없음, 금지어 없음, 가이드 링크 UTM."""
    import datetime as dt
    import yaml
    import health_threads as ht
    c = yaml.safe_load((ROOT / "health" / "health.yaml").read_text(encoding="utf-8"))
    seen = set()
    for i in range(60):
        t = ht.compose(c, dt.date(2026, 11, 26) + dt.timedelta(days=i))
        assert len(t) <= 500 and "coupang" not in t.lower()
        assert not any(w in t for w in c["banned"])
        assert "utm_source=threads" in t and "식약처 인정 기능성" in t
        seen.add(t.split(",")[0])
    assert len(seen) >= 8, seen


def test_research_pages():
    """논문 정리(/research/): 쿠팡 링크 없음·금지어 없음, 가이드는 중립 상자로만 연결, 공개일 전 편 숨김, 다크 모드 없음(2026-11-26)."""
    import re as _re
    c = hb.cfg()
    assert "prefers-color-scheme" not in hb.CSS and "color-scheme:light" in hb.CSS
    res = hb.load_research(today="2026-11-26")
    assert res and all(e["date"] <= "2026-11-26" for v in res.values() for e in v)
    assert not any(e["slug"] == "coq10-statin" for v in res.values() for e in v)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        assert hb.build(c, {"products": {}}, out) == 0
        for f in (out / "research").rglob("index.html"):
            h = f.read_text(encoding="utf-8")
            assert "link.coupang" not in h, f
            t = _re.sub("<[^>]+>", " ", h)
            assert not [w for w in c["banned"] if w in t], (f, [w for w in c["banned"] if w in t])
        g = (out / "guide" / "omega3" / "index.html").read_text(encoding="utf-8")
        assert 'class="rbox" href="../../research/omega3/"' not in g  # 12-01: 가이드에서 논문 상자 뺌(상단 메뉴 '논문 정리'로)
        assert "코엔자임Q10을 찾는 분" not in g  # 다른 성분 줄은 그 가이드에서만
        assert "research/omega3/" in (out / "sitemap.xml").read_text(encoding="utf-8")


def test_unit_price_and_dedupe():
    """11-29 외부 점검·11-30 제미나이 점검 회귀: 함량을 개수로 오인, 묶음 곱셈, 끼워팔기·고가 묶음, 중복 열쇠."""
    up = lambda n, pr: hb.unit_price({"name": n, "price": pr})
    assert up("유니마트 DHA & EPA 오메가3 1000 소프트젤", 21070) is None  # 함량 1000 ≠ 1,000알
    assert up("루테인 30캡슐 2박스", 20000) == 333
    assert up("비타민D 60정 x 2개", 24000) == 200
    assert up("마그네슘 180정, 3개", 54000) == 100
    assert up("오메가3 500정", 50000) is None  # 400 넘으면 개수로 보지 않음
    assert up("홍삼 30포 2개월분", 30000) is None
    c = {"bundle_max": 80000}
    j = hb.junk(c, [{"name": "커클랜드 오메가3 + 물티슈", "price": 36900}, {"name": "건기남 오메가3 12박스", "price": 262600},
                    {"name": "커클랜드 오메가3 180정", "price": 24570}])
    assert [p["name"] for p in j] == ["커클랜드 오메가3 180정"]
    assert hb.dkey("1+1 쏘팔메토 맥스 320mg") != hb.dkey("2+2 닥터스베스트 마그네슘 100mg")
    assert hb.dkey("[국내배송] 나우푸드 비타민D3 1000IU") != hb.dkey("나우푸드 비타민D3 5000IU")
    assert hb.dkey("건기남의 알래스카 rTG 오메가3") == hb.dkey("건기남 오메가3 알래스카")
    d = hb.dedupe([{"name": "나우푸드 울트라 오메가3 30정", "price": 15000}, {"name": "나우푸드 울트라 오메가3 180정, 1개", "price": 35000}])
    assert [p["price"] for p in d] == [35000]  # 1알당 값이 낮은 쪽


def test_compare_box():
    """11-30 라벨 비교표: 비어 있으면 안 그림, 있으면 sponsored·추천 아님·기준일."""
    g = {"slug": "magnesium"}
    assert hb.compare_box({}, g) == ""
    g["compare"] = {"date": "2026-12-01", "rows": [{"name": "A 마그네슘", "kind": "국내 건기식", "form": "산화마그네슘", "meets": "충족",
                                                    "daily": "약 120원", "memo": "2정 기준", "url": "https://link.coupang.com/a/x"}]}
    h = hb.compare_box({}, g)
    assert 'rel="sponsored nofollow noopener"' in h and "추천·보증이 아닙니다" in h and "2026-12-01" in h


def test_og_image():
    """11-30 링크 미리보기: 모든 페이지에 og:image(1200x630), 성분 가이드는 짧은 og:title·성분별 그림."""
    h = hb.page({"name": "김박사 건강몰", "url": "https://h.example/", "tagline": "t"}, {}, "긴 제목", "", "guide/milk-thistle/", "d",
                og_title="밀크씨슬 뒷면·1알당 값 비교 (실리마린 130mg)", og_img="milk-thistle")
    assert 'og:image" content="https://h.example/og/milk-thistle.png?v=2"' in h and 'og:title" content="밀크씨슬 뒷면' in h and "<title>긴 제목</title>" in h
    import yaml
    c = yaml.safe_load((ROOT / "health/health.yaml").read_text(encoding="utf-8"))
    for g in c["guides"]:
        assert g.get("og_key") and (ROOT / f"health/og/{g['slug']}.png").exists(), g["slug"]
    assert (ROOT / "health/og/home.png").exists()


def test_app_install():
    """11-30 앱 설치: 모든 페이지에 manifest 링크·설치 안내, 빌드에 manifest·sw·아이콘."""
    h = hb.page({"name": "김박사 건강몰", "url": "https://h.example/", "tagline": "t"}, {}, "t", "", "", "d")
    assert 'rel="manifest"' in h and 'id="hmapp"' in h and "serviceWorker" in h
    for n in ("icon-192.png", "icon-512.png", "icon-maskable-512.png"):
        assert (ROOT / "health/og" / n).exists(), n
    assert "navigate" in hb.SW_JS and "offline" in hb.SW_JS



def test_go_short_links():
    """12-08 쇼츠 화면 짧은 주소: health/go.json 숫자 → 맞춤 페이지로 바로 이동(utm_medium=typed)."""
    g = hb.go_links()
    assert g and all(k.isdigit() for k in g)
    for k, to in g.items():
        assert to.startswith("/p/") and "utm_medium=typed" in to, (k, to)
    h = hb.GO_HTML.format(to="/p/x/?a=1&amp;b=2", js='"/p/x/?a=1&b=2"')
    assert 'http-equiv="refresh"' in h and "location.replace" in h and "noindex" in h


def test_fb_stats():
    """12-19 페이스북 페이지 추적: 최근 30일 글 중 오래 안 센 것부터, 관리 화면에 '페이스북 페이지' 칸과 플랫폼 버튼."""
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import fb_health as fbh
    from datetime import datetime, timezone
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    done = {"a": {"fb_id": "1", "at": "2026-12-18T01:00"}, "b": {"fb_id": "2", "at": "2026-12-19T01:00"},
            "old": {"fb_id": "3", "at": "2026-10-01T01:00"}, "noid": {"fb_id": None, "at": "2026-12-19T01:00"}}
    assert fbh.pick_stats(done, {"a": {"upd": "2026-12-19T11:00"}}, now) == ["b", "a"]
    assert fbh.pick_stats(done, {}, now, n=1) == ["a"]
    # 12-20 운영자 "다른 소스랑 동일하게": 페이스북 전용 칸 없음, 키워드 성적 플랫폼 버튼만
    assert "fb_stats.json" not in hb.ADMIN_HTML and "페이스북 페이지" not in hb.ADMIN_HTML and "'페이스북'];" in hb.ADMIN_HTML


def test_reel_caption():
    """12-23 릴스 캡션: 첫 줄 대가성 표시, 정리표 영상은 표 내용을 글로."""
    import re as _re
    src = (Path(__file__).resolve().parent.parent / "scripts" / "ig_reels.py").read_text()
    ns = {"re": _re}
    exec(src[src.index("def caption(m"):src.index("def main():")], ns)
    a = ns["caption"]({"title": "제목 #Shorts", "reel_lines": ["가: 하루 3g"], "tags": ["영양제", "Shorts"]})
    b = ns["caption"]({"title": "제목 #Shorts", "find": "마그네슘"})
    assert a.startswith("[광고·쿠팡 파트너스] ") and "저장해 두세요" in a and "· 가: 하루 3g" in a and a.split("\n")[0].endswith("] 제목") and "#영양제" in a and "horts" not in a and "일정액의 수수료를 제공받습니다" in a
    c = ns["caption"]({"title": "제목", "find": "마그네슘", "find_note": "양은 통 뒷면에서 확인하세요."})
    assert "기준에 맞는 제품만" not in c and "'마그네슘' 검색" in c and "양은 통 뒷면에서 확인하세요." in c
    assert b.startswith("[광고·쿠팡 파트너스] ") and "저장해 두세요" not in b and "'마그네슘' 검색" in b


def test_search_next_step():
    """12-29 검색 조사: 페이스북 캡션은 '프로필 링크'라 하지 않음, 논문 정리에서 같은 성분 글로 이어짐(모음 글 제외, 4편까지)."""
    import re as _re
    src = (Path(__file__).resolve().parent.parent / "scripts" / "ig_reels.py").read_text()
    ns = {"re": _re}
    exec(src[src.index("def caption(m"):src.index("def main():")], ns)
    m = {"title": "제목", "find": "타우린", "reel_lines": ["가"], "reel_save": "저장해 두고 걷기부터 해 보세요."}
    assert "프로필 링크" in ns["caption"](m) and "프로필" not in ns["caption"](m, fb=True) and "걷기부터" in ns["caption"](m)
    ps = [{"slug": f"s{i}", "kick": "혈압 · 비타민 D", "title": "t", "hl": f"글{i}", "note": None} for i in range(6)] + [{"slug": "hub", "kick": "비타민D", "title": "t", "hl": "모음", "note": {"links": []}}]
    h = hb.research_more("비타민D", ps)
    assert h.count("<li>") == 4 and "../../blog/s0/" in h and "모음" not in h and hb.research_more("루테인", ps) == ""


def test_fb_daily():
    """12-23 페이스북 하루 1편: 20~72시간 된 글 중 조회 많은 것, 링크 없는 짧은 글, 같은 한국 날짜엔 한 번."""
    import fb_health as fbh
    from datetime import datetime, timezone
    now = datetime(2026, 12, 24, 3, 0, tzinfo=timezone.utc)
    b = ["원글", "원리", "연구", "한계\n통 뒷면에서 보세요.\n상의하세요.\n\n이 글의 기준을 정리하면 이렇습니다.\n· 원재료: 가", "제품 목록: https://health.drkimworld.com/p/a/"]
    th = [{"slug": s, "at": at, "body": b} for s, at in (("a", "2026-12-23T01:00+00:00"), ("b", "2026-12-23T03:00+00:00"), ("new", "2026-12-24T02:00+00:00"), ("old", "2026-12-20T01:00+00:00"))]
    v = {"a": 10, "b": 500, "new": 9999, "old": 9999}
    assert fbh.pick_daily(th, {}, v, now)["slug"] == "b"
    assert fbh.pick_daily(th, {"b": {"day": "2026-12-23"}}, v, now)["slug"] == "a"
    assert fbh.pick_daily(th, {"b": {"day": "2026-12-24"}}, v, now) is None
    t = fbh.fb_short(th[0])
    assert "http" not in t and "이 글의 기준" not in t and "통 뒷면" not in t and "쿠팡 파트너스" in t and t.startswith("[광고] ") and "\n\n원글\n\n연구\n\n한계\n상의하세요." in t



def test_liver_note():  # 12-23 강황·커큐민 제품이 있으면 간·담석 주의가 제품보다 위에
    import health_build as hb
    n = hb.liver_note([{"name": "재로우 커큐민 95 500mg"}])
    assert "간 질환이나 담석" in n and "진료" in n and hb.liver_note([{"name": "나우푸드 오메가3"}]) == ""
    src = open(hb.__file__, encoding="utf-8").read()
    assert src.index('liver_note(d["items"])') < src.index('id="picks">기준을 표시해 둔') and "liver_note(its)" in src


def test_blog_looks_like_blog():
    """2027-01-02 운영자 "건강노트를 좀더 네이버 블로그와 유사하게": 소제목·인용구·기준 상자, 글자는 빠지지 않고, 그림은 맞는 부분에."""
    ps = ["연구진이 64명에게 먹게 했습니다.", "콜라겐을 고를 때, 저는 하루 몇 mg인지부터 봅니다.", "피부 속 그물이 성글어집니다.",
          "한국 연구진이 2018년에 발표한 논문입니다. 64명이 12주 먹었습니다.", "물기가 2.9배 늘었습니다.", "그래서 이렇게 하시면 됩니다.", "세수는 짧게 하세요.",
          "제가 하루 몇 mg인지부터 보는 이유는 양이 다르기 때문입니다.", "통 뒷면에서 1000mg인지 확인하세요.", "이 글의 기준을 정리하면 이렇습니다.", "· 형태: 가루", "김박사가 직접 기준을 확인한 제품 목록"]
    old = hb._NV_PICS
    hb._NV_PICS = {"x": [("https://drkimworld.com/a-1.png", "대문"), ("https://drkimworld.com/a-2.png", "물기가 늘어난 결과"), ("https://drkimworld.com/a-3.png", "통 뒷면에서 볼 양")]}
    try:
        b = hb.blog_body({"paras": ps, "story": {}, "pick": "x"}, None)
    finally:
        hb._NV_PICS = old
    for h in ("연구에서는 이랬습니다", "이렇게 하시면 됩니다", "고를 때 볼 것", "이 글의 기준"):
        assert b.count(f">{h}</h2>") == 1, h
    assert '<blockquote class="bq">' in b and "<li>형태: 가루</li>" in b and "제품 목록" not in b
    for x in ps[:5] + ps[6:9]:
        assert all(y in b for y in x.split(". ")), x
    assert b.index("2.9배") < b.index("a-2.png") < b.index("세수는") and b.index("확인하세요") < b.index("a-3.png")
    assert hb.blog_cat("heart", "당뇨약을 먹어도 그대로") == "sugar" and hb.blog_cat("", "무릎이 아픈 분") == "joint" and hb.blog_cat("eye", "눈") == "eye"


def test_naver_blog_source():
    """12-23 네이버 블로그 링크(utm_source=naver-blog)는 건강몰·본 사이트 모두 '커뮤니티·블로그'로, 네이버 검색과 안 섞이게."""
    import shutil
    import subprocess
    import health_build as hb
    assert "'naver-blog':'네이버 블로그'" in hb.ADMIN_HTML
    if shutil.which("node"):
        r = subprocess.run(["node", "tests/track_sources.js"], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stdout + r.stderr


def test_landing_first_screen_and_badges():
    """12-24 제품 페이지 조사 반영: 아무 숫자나 받는 기준에는 ✓를 달지 않고, 먹으면 안 되는 사람 문장은 첫 화면에 남긴다."""
    import health_build as hb
    assert all(hb.loose_rx(x) for x in ("[0-9.,]+ ?(mg|g)", r"\d+ ?mg", "[0-9]{3,4} ?mg", "IU"))
    assert not any(hb.loose_rx(x) for x in ("차전자|실리엄", "500 ?mg", "D3|D-3", r"1,?000 ?IU|25 ?mcg", "100%"))
    note = "제품명으로만 골랐으니 판매 페이지에서 다시 확인하세요. 단단하면 말랑해질 때까지 익혀 드세요. 키위 알레르기가 있는 분은 드시지 마세요. 와파린을 드시면 의사와 먼저 상의하세요."
    top, cut = hb.note_top(note)
    assert cut and "드시지 마세요" in top and "상의하세요" in top and "익혀" not in top
    assert hb.note_top("신장병이 있으면 상의하세요.") == ("신장병이 있으면 상의하세요.", False)


if __name__ == "__main__":
    sys.exit(main())
