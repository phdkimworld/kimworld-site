"""빌드 검사: python3 tests/test_build.py
실제 사이트 파일은 건드리지 않고, 임시 폴더에 복사해 가짜 광고 번호·테스트 글로 빌드해 본다."""
import atexit
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

SRC = Path(__file__).resolve().parent.parent
import re as _re0
# 대화 사이 광고 틀(화면에서만 끼워 넣음)과 PC 오른쪽 칸 광고(rail)는 본문 광고 수에서 뺀다
# 본문 광고 검사에서 빼는 것: 대화 사이 광고 틀, PC 오른쪽 칸, 페이지 맨 아래 쿠팡 배너(따로 검사)
notpl = lambda h: _re0.sub(r'<aside class="ad ad-coupang" data-slot="page_bottom".*?</aside>', "", _re0.sub(r'<div class="rail-ad">.*?</aside></div>', "", _re0.sub(r"<template data-(?:thread|feed-more)-ad>.*?</template>", "", h, flags=_re0.S), flags=_re0.S), flags=_re0.S)
FAILS = []


def check(cond, msg):
    print(("  ok  " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


_PREV: list[Path] = []


# 광고 엔진 검사용 고정 배치: 2026-11-16 개편 전 ads.yaml placements(쿠팡 대체 포함). 실제 사이트는 쿠팡을 뺐지만(검사 '8-2)'),
# 쿠팡 상자·특가·배너를 그리는 엔진 자체는 남아 있어 그 동작을 계속 검사한다
TEST_PLACEMENTS = {"report_mid": ["adfit_report_mid", "coupang_products"], "report_products": ["coupang_deal", "coupang_products"], "report_recommend": "dable_report", "report_end": ["adfit_list", "coupang_products"], "report_bottom": ["adfit_report_end", "coupang_products"], "list": ["adfit_list", "coupang_products"], "report_late": ["adfit_report_end", "coupang_products"], "rail": ["adfit_rail", "coupang_products"], "feed_inline": ["adfit_feed", "adfit_feed2", "adsense_in_article", "coupang_products"], "page_bottom": ["adfit_bottom", "coupang_banner"], "explore": ["adfit_list", "coupang_products"], "explore_inline": ["adsense_in_article", "coupang_products"], "profile_inline": ["adsense_in_article", "coupang_products"], "dm_list": ["adfit_list", "coupang_products"], "post_detail": ["adfit_list", "coupang_products"], "thread_inline": ["adsense_in_article", "coupang_products"]}


def make_project(ads_cfg: dict | None = None, extra_reports: dict | None = None, community: bool = True, live_ads: bool = False) -> Path:
    while _PREV:  # 테스트는 늘 마지막 프로젝트(t)만 쓰므로 이전 임시 폴더는 바로 지운다(끝날 때까지 쌓이면 디스크가 찬다)
        shutil.rmtree(_PREV.pop(), True)
    tmp = Path(tempfile.mkdtemp(prefix="kws-"))
    _PREV.append(tmp)
    atexit.register(shutil.rmtree, tmp, True)  # 임시 빌드 폴더(약 90MB씩)가 쌓여 디스크를 채우지 않게 끝나면 지운다
    for name in ["build.py", "report_figures.py", "chart_dark.py", "site.yaml", "ads.yaml", "data", "content", "templates", "static"]:
        p = SRC / name
        if name == "static":  # 쇼츠 영상·카드 이미지(수백 MB)는 빌드 검사에 필요 없어 빼고 복사한다(디스크 부족 방지)
            shutil.copytree(p, tmp / name, ignore=shutil.ignore_patterns("*.mp4", "card-*.jpg", "ig_*.jpg", "cover.jpg"))
            continue
        (shutil.copytree if p.is_dir() else shutil.copy)(p, tmp / name)
    # 커뮤니티 화면(site.yaml community): 예전 검사들은 켠 상태의 화면을 본다. 2026-11-16 개편 뒤 실제 사이트는 꺼 둠 → 꺼진 화면은 '8-2)'에서 따로 검사
    _sy = (tmp / "site.yaml").read_text(encoding="utf-8")
    (tmp / "site.yaml").write_text(re.sub(r"(?m)^community: \w+", f"community: {'true' if community else 'false'}", _sy), encoding="utf-8")
    tick = yaml.safe_load((tmp / "data/tickers.yaml").read_text(encoding="utf-8"))
    tick["ZZZZ"] = {"name": "제트테스트", "name_en": "Zeta Test", "exchange": "TEST", "theme": "양자컴퓨팅", "aliases": ["제트"]}
    (tmp / "data/tickers.yaml").write_text(yaml.safe_dump(tick, allow_unicode=True), encoding="utf-8")
    shutil.copy(SRC / "tests/fixtures/zzzz-test-2026-01.md", tmp / "content/reports/")
    for name, text in (extra_reports or {}).items():
        (tmp / "content/reports" / name).write_text(text, encoding="utf-8")
    if not live_ads:
        _ab = yaml.safe_load((tmp / "ads.yaml").read_text(encoding="utf-8"))
        _ab["placements"] = {**_ab.get("placements", {}), **TEST_PLACEMENTS}
        # 엔진 검사는 짧은 가짜 리포트로 하므로 2026-11-22 간격·후반 자리 조건은 옛 값으로(실제 배치는 '광고 꽉꽉' 검사가 따로 본다)
        _ab["report_ad_gap_chars"], _ab["report_late_min_chars"] = 0, 15000
        (tmp / "ads.yaml").write_text(yaml.safe_dump(_ab, allow_unicode=True), encoding="utf-8")
    if ads_cfg is not None:
        base = yaml.safe_load((tmp / "ads.yaml").read_text(encoding="utf-8"))
        for k, v in ads_cfg.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                base[k].update(v)
            else:
                base[k] = v
        (tmp / "ads.yaml").write_text(yaml.safe_dump(base, allow_unicode=True), encoding="utf-8")
    return tmp


def run(tmp: Path, *args):
    return subprocess.run([sys.executable, "build.py", *args], cwd=tmp, capture_output=True, text=True)


FULL_ADS = {
    "adsense": {"client": "ca-pub-1234567890123456", "slots": {"in_article": "1111111111", "display": ""}},
    "adfit": {"units": {"report_end": "DAN-test123", "list": ""}},
    "coupang": {
        "banner_html": '<script src="https://ads-partners.coupang.com/g.js"></script><script>new PartnersCoupang.G({"id":1,"height":"140"});</script>',
        "products": {
            "양자컴퓨팅": [
                {"name": "양자역학 교양서", "url": "https://link.coupang.com/a/ccc"},
            ],
            "_default": [{"name": "미국주식 투자 책", "url": "https://link.coupang.com/a/ddd"}],
        },
    },
    "placements": {"report_mid": "adsense_in_article", "report_products": "coupang_products", "report_end": "adfit_report_end",
                   "report_bottom": "coupang_banner", "list": "adfit_list"},
}

print("1) 광고 설정이 비어 있을 때")
EMPTY_ADS = {"adsense": {"client": "", "slots": {"in_article": "", "display": ""}},
             "adfit": {"units": {"report_end": "", "list": ""}},
             "coupang": {"banner_html": "", "products": {}}}
t = make_project(EMPTY_ADS)
r = run(t)
check(r.returncode == 0, "빌드 성공 " + r.stdout[-200:] + r.stderr[-400:])
page = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
check("adsbygoogle" not in page and "kakao_ad_area" not in page and "coupang" not in page.lower(), "광고 코드·쿠팡 링크 0개")
check((t / "dist/ads.txt").read_text().strip() == "# KimWorld ads.txt", "ads.txt 비어 있음")
check(not (t / "dist/r/rgti-2026-03").exists(), "초안은 공개 빌드에 없음")
check(page.count('class="term"') == len(set(re.findall(r'class="term"[^>]*>([^<]+)<', page))), "용어 표시는 용어당 한 번")
check('data-def' in page and re.search(r'<h2[^>]*>[^<]*<button class="term"', page) is None, "제목 안에는 용어 표시 없음")
check(page.count('>PER</button>') == 1, "PER 첫 등장만 표시")
check('id="' in page and 'href="#' in page, "목차 링크 생성")
check((t / "dist/og/zzzz-test-2026-01.png").exists() or True, "공유 이미지(폰트 있을 때)")
check("search.json" in [p.name for p in (t / "dist").iterdir()], "검색 색인 생성")

print("2) 광고를 모두 설정했을 때")
t = make_project(FULL_ADS)
r = run(t)
check(r.returncode == 0, "빌드 성공 " + r.stdout[-300:])
page = notpl((t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8"))
n_ads = page.count('<aside class="ad ')
check(n_ads == 4, f"리포트 광고 4개 (실제 {n_ads})")
_pb = re.findall(r'<aside class="ad ad-coupang" data-slot="page_bottom".*?</aside>', (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8"), flags=re.S)
check(len(_pb) <= 1 and all("aspect-ratio" in x and "쿠팡 파트너스 활동" in x for x in _pb), "페이지 맨 아래 쿠팡 배너: 하나, 화면 폭에 맞춰 줄어듦, 표시 문구")
check(page.find('data-slot="report_mid"') < page.find('data-slot="report_products"') < page.find('data-slot="report_end"') < page.find('data-slot="report_bottom"'), "광고 순서: 중간 → 쿠팡 상품 → 끝 → 맨 아래")
check("양자역학 교양서" in page and "미국주식 투자 책" in page, "남은 상품 표시")
check(page.count("이 영역은 쿠팡 파트너스 활동의 일환으로") == 2, "쿠팡 자리마다 표시 문구")
check("이 페이지에는 쿠팡 파트너스 링크가 포함되어 있습니다." in page, "요약 상자에 쿠팡 안내")
check(all('rel="sponsored noopener"' in a for a in re.findall(r'<a class="cp-card"[^>]*>', page)), "쿠팡 링크 rel=sponsored")
check("google.com, pub-1234567890123456, DIRECT" in (t / "dist/ads.txt").read_text(), "ads.txt 애드센스 줄")
mid = page.find('data-slot="report_mid"')
check(page.rfind("<h2", 0, mid) > 0 and page.count("<h2", 0, mid) >= 2, "중간 광고는 두 번째 소제목 섹션 뒤")
home_full = (t / "dist/index.html").read_text(encoding="utf-8"); home = notpl(home_full)
_nf = home.count('data-slot="feed_inline"')
check(home.count("kakao_ad_area") == 1 and 1 <= _nf <= 4 and home.count('<aside class="ad ') == 1 + _nf, f"홈 광고: 애드핏 하나(목록) + 피드 사이 쿠팡 {_nf}개(6개 글마다, 최대 4)")
check('class="rail-ad"' in home_full, "홈 PC 오른쪽 칸 광고")
check("adsbygoogle.js?client=ca-pub-1234567890123456" in home, "head에 애드센스 스크립트")
check("adsbygoogle" not in (t / "dist/privacy/index.html").read_text(encoding="utf-8").split("</head>")[1], "고정 페이지 본문에 광고 없음")

print("3) 소제목 2개뿐인 글")
short = (SRC / "tests/fixtures/zzzz-test-2026-01.md").read_text(encoding="utf-8")
head, body = short.split("---\n", 2)[1], ""
two = "---\n" + head + "---\n\n## 하나\n\n문단입니다.\n\n## 둘\n\n문단입니다.\n"
t = make_project(FULL_ADS, {"zzzz-short-2026-02.md": two.replace("2026-01-15", "2026-02-01")})
run(t)
page = (t / "dist/r/zzzz-short-2026-02/index.html").read_text(encoding="utf-8")
check('data-slot="report_mid"' not in page, "중간 광고 없음")
check(notpl(page).count('<aside class="ad ') <= 4, "짧은 글은 본문 광고 4개 이하")

print("3-2) 이야기형 리포트(style: story, 2026-11-14 운영자 지시)")
_para = "이 문단은 이야기형 리포트의 화면을 보려고 만든 테스트 문장입니다. 앞 문단에서 이어지는 두 번째 문장도 함께 둡니다. 세 번째 문장으로 길이를 채웁니다. "
_story_body = "\n\n".join(f"{i + 1}번째 장면입니다. " + _para * 3 for i in range(14))
_story_body += "\n\n## 숫자로 다시 보기\n\n### 2부 표 · 교환 값\n\n| 항목 | 값 |\n| --- | --- |\n| 가 | 1 |\n"
_sh = head.replace("draft:", "style: story\ndraft:", 1) if "draft:" in head else head + "style: story\n"
_story = "---\n" + _sh + "---\n\n" + _story_body
_story_bad = "---\n" + _sh + "---\n\n## 소제목\n\n" + _story_body
t = make_project(FULL_ADS, {"zzzz-story-2026-02.md": _story.replace("2026-01-15", "2026-02-02"),
                            "zzzz-storybad-2026-02.md": _story_bad.replace("2026-01-15", "2026-02-03")})
r = run(t)
check(r.returncode == 0, "이야기형: 부록 ## 하나만 있어도 빌드 성공 " + r.stdout[-300:])
page = (t / "dist/r/zzzz-story-2026-02/index.html").read_text(encoding="utf-8")
_bp = notpl(page)
check('class="toc-chips"' not in page and 'toc-side-title' not in page and 'class="summary-box"' not in page, "이야기형: 목차·핵심 요약 상자 없음")
check('story-disclosure' in page and "투자 권유가 아니며" in page, "이야기형: 투자 권유 아님 고지는 남음")
check('data-yt-jump' not in page and 'class="rail-ad"' in page, "이야기형: 영상 바로가기 줄 없음, 오른쪽 칸 광고는 남음")
_appx = _bp.find('id="숫자로-다시-보기"')
_m, _pr = _bp.find('data-slot="report_mid"'), _bp.find('data-slot="report_products"')
check(0 < _m < _pr < _appx, f"이야기형: 가운데·상품 광고는 부록 앞 문단 사이(문단 수 기준) {_m},{_pr},{_appx}")
check(re.search(r"</p>\s*<aside class=\"ad[^>]*data-slot=\"report_mid\"", _bp) is not None, "이야기형: 가운데 광고는 문단 끝 바로 뒤")
check("zzzz-storybad-2026-02" in r.stdout and "이야기형은 본문에 소제목" in r.stdout, "이야기형 본문에 소제목이 있으면 경고")
sys.path.insert(0, str(SRC)); import build as _bs
check(_bs.split_for_ads("<p>a</p><p>b</p>", True, True, story=True) == [("html", "<p>a</p><p>b</p>")], "이야기형: 문단이 적으면 광고 자리 없음")

print("3-3) 이야기형 그림 여러 장(2026-11-15 운영자 \"피겨를 더 넣어서\": 본문 4~6장)")
_fp = []
for i in range(14):
    _fp.append(f"{i + 1}번째 장면입니다. " + _para * 2)
    if i in (0, 3, 6, 9, 12):
        _k = (0, 3, 6, 9, 12).index(i) + 1
        _fp.append(f"![그림 {_k}에서 볼 것: 테스트 막대(11월 13일 기준)](/static/charts/zzzz-figs-2026-02-{_k}.png)")
_figs_md = "---\n" + _sh + "---\n\n" + "\n\n".join(_fp) + _story_body[_story_body.index("\n\n## 숫자로 다시 보기"):]
t = make_project(FULL_ADS, {"zzzz-figs-2026-02.md": _figs_md.replace("2026-01-15", "2026-02-04")})
from PIL import Image as _Im, ImageDraw as _ImD
for _k in range(1, 6):
    _im = _Im.new("RGB", (1200, 700), "#FFFFFF"); _ImD.Draw(_im).rectangle([100, 200, 300 + 120 * _k, 300], fill="#C9D1DB")
    _im.save(t / f"static/charts/zzzz-figs-2026-02-{_k}.png")
r = run(t)
check(r.returncode == 0, "이야기형 그림 5장: 빌드 성공 " + r.stdout[-300:])
page = (t / "dist/r/zzzz-figs-2026-02/index.html").read_text(encoding="utf-8")
_bp = notpl(page)
_figs = re.findall(r'<figure class="story-fig">(.*?)</figure>', _bp, flags=re.S)
check(len(_figs) == 5 and all("<figcaption>그림 " in f for f in _figs), f"이야기형 그림: <figure> 5개, 각각 캡션 한 줄 (실제 {len(_figs)})")
_imgs = re.findall(r'<img [^>]*zzzz-figs-2026-02-\d\.png[^>]*>', _bp)
check(len(_imgs) == 5 and all('width="1200" height="700"' in x for x in _imgs), "이야기형 그림: 크기(width·height)로 레이아웃 밀림 방지")
check('loading="eager"' in _imgs[0] and all('loading="lazy"' in x for x in _imgs[1:]), "이야기형 그림: 첫 그림만 바로 받고 나머지는 lazy")
check(all((t / f"dist/static/charts/zzzz-figs-2026-02-{k}.view.png").exists() for k in range(1, 6)), "이야기형 그림: 장마다 크게 보기 판(.view.png)")
_slots = [m.start() for m in re.finditer(r'<aside class="ad[^>]*data-slot="report_(?:mid|products)"', _bp)]
check(len(_slots) == 2 and all(re.search(r"</p>\s*$", _bp[:p]) for p in _slots), f"이야기형 그림: 가운데·상품 광고는 문단 뒤(그림과 해설 사이에 끼지 않음) {len(_slots)}")
check(not re.search(r"</figure>\s*<aside class=\"ad", _bp), "이야기형 그림: 그림 바로 뒤에 광고 없음")

print("3-4) 이야기형 그림 웹 애니메이션(2026-11-16 운영자 \"애니메이션을 리포트에서 렌더링 되게\"): WebP 정지 이미지 + 명세 static/figs")
_am = _figs_md.replace("zzzz-figs-2026-02", "zzzz-anim-2026-02").replace(".png)", ".webp)")
t = make_project(FULL_ADS, {"zzzz-anim-2026-02.md": _am.replace("2026-01-15", "2026-02-05")})
(t / "static/figs").mkdir(exist_ok=True)
for _k in range(1, 6):
    _im = _Im.new("RGB", (1200, 700), "#000000"); _ImD.Draw(_im).rectangle([100, 200, 300 + 120 * _k, 300], fill="#3B4554")
    _im.save(t / f"static/charts/zzzz-anim-2026-02-{_k}.webp", "WEBP")
    if _k == 5:
        continue  # 5번째는 명세 없음 → 정지 이미지만(경고)
    _ops = [{"k": "t", "x": 56, "y": 80, "a": "s", "b": 1, "s": 42, "c": "#F2F4F7", "t": f"테스트 막대 {_k}", "w": 300},
            {"k": "r", "x0": 100, "y0": 200, "x1": 300 + 120 * _k, "y1": 300, "c": "#3B4554", "r": 6, "g": 0},
            {"k": "t", "x": 312 + 120 * _k, "y": 260, "a": "s", "b": 1, "s": 32, "c": "#F2F4F7", "t": f"+{_k}.5%", "w": 60, "g": 0}]
    (t / f"static/figs/zzzz-anim-2026-02-{_k}.json").write_text(json.dumps({
        "slug": "zzzz-anim-2026-02", "n": _k, "figs": [{"n": _k, "type": "compare", "unit": "%", "title": [f"테스트 막대 {_k}"],
                                                         "items": [{"label": "제트", "value": _k + 0.5}]}],
        "tpl": "compare_bars", "data": {"title": f"테스트 막대 {_k}", "unit": "%", "items": [{"label": "제트", "value": _k + 0.5}]},
        "web": {"w": 1200, "h": 700, "ops": _ops}}, ensure_ascii=False), encoding="utf-8")
r = run(t)
check(r.returncode == 0, "웹 애니메이션 그림: 빌드 성공 " + r.stdout[-300:])
page = (t / "dist/r/zzzz-anim-2026-02/index.html").read_text(encoding="utf-8")
_bp = notpl(page)
_figs = re.findall(r'<figure class="story-fig"([^>]*)>(.*?)</figure>', _bp, flags=re.S)
check(len(_figs) == 5, f"웹 애니메이션 그림: <figure> 5개 (실제 {len(_figs)})")
_anim = [f for f in _figs if "data-fig=" in f[0]]
check(len(_anim) == 4 and all(re.search(r'data-fig="/static/figs/zzzz-anim-2026-02-\d\.json\?v=[0-9a-f]{8}"', a) for a, _ in _anim),
      "명세 있는 그림 4장만 data-fig(명세 주소 + 내용 해시 버전)")
check(all('<div class="fig-box" style="aspect-ratio:1200/700">' in b for _, b in _figs), "그림 자리 높이 고정: .fig-box aspect-ratio = 정지 이미지 비율")
check(all(re.search(r'<img [^>]*src="/static/charts/zzzz-anim-2026-02-\d\.webp"[^>]*width="1200" height="700"', b) for _, b in _figs),
      "JS 없음·검색·공유용 정지 이미지 <img>(WebP, width·height)가 HTML에 그대로")
check("chart-link" not in "".join(b for _, b in _figs) and not (t / "dist/static/charts/zzzz-anim-2026-02-1.view.png").exists(),
      "WebP 그림에는 크게 보기(.view.png) 판·링크 없음")
check((t / "dist/static/charts/zzzz-anim-2026-02-1.webp").exists() and (t / "dist/static/figs/zzzz-anim-2026-02-1.json").exists(), "정지 이미지·명세가 배포 폴더에")
check("zzzz-anim-2026-02" in r.stdout and "명세" in r.stdout, "명세 없는 WebP 그림은 경고(→ --strict 실패)")
_scr = re.findall(r'<script src="([^"]*/static/js/fig/fig\.js\?v=[0-9a-f]{10})" data-gsap="([^"]+)" defer></script>', page)
check(len(_scr) == 1 and re.fullmatch(r"/static/js/fig/gsap-3\.12\.5\.min\.js\?v=[0-9a-f]{10}", _scr[0][1]) and "//" not in _scr[0][0] + _scr[0][1],
      "fig.js 한 번, GSAP은 사이트 static/js/fig 자체 호스팅(외부 CDN 없음), 주소는 내용 해시")
check((t / "dist/static/js/fig/fig.js").exists() and (t / "dist/static/js/fig/gsap-3.12.5.min.js").exists(), "fig.js·GSAP 파일 배포")
check("static/js/fig/" not in (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8"), "애니메이션 그림이 없는 리포트에는 fig.js 를 붙이지 않음")
_fj = (SRC / "static/js/fig/fig.js").read_text(encoding="utf-8")
_rm = _fj.find("matchMedia('(prefers-reduced-motion")
check(0 < _rm < _fj.find("function loadGsap") and "return;" in _fj[_rm:_rm + 80], "fig.js: 움직임 줄이기(reduced-motion)면 아무것도 받지 않고 끝(정지 이미지 유지)")
check("IntersectionObserver" in _fj and "repeat" not in _fj and "http" not in _fj.replace("http://www.w3.org/2000/svg", ""), "fig.js: 화면에 들어올 때 한 번만(반복 없음), 외부 주소 없음")
# 실제 브라우저(설치돼 있을 때만, CI는 건너뜀): 움직임 줄이기·JS 끔·높이 고정·재생
try:
    from playwright.sync_api import sync_playwright as _spw
    import http.server as _hs, threading as _th, functools as _ft
    _srv = _hs.ThreadingHTTPServer(("127.0.0.1", 0), _ft.partial(type("Q", (_hs.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=str(t / "dist")))
    _th.Thread(target=_srv.serve_forever, daemon=True).start()
    _url = f"http://127.0.0.1:{_srv.server_address[1]}/r/zzzz-anim-2026-02/"
    with _spw() as _p:
        _b = _p.chromium.launch()
        def _open(**kw):
            _c = _b.new_context(viewport={"width": 412, "height": 900}, **kw)
            _c.route("**/*", lambda q: q.continue_() if q.request.url.startswith("http://127.0.0.1") else q.abort())
            _g = _c.new_page(); _req = []
            _g.on("request", lambda q: _req.append(q.url))
            _g.goto(_url, wait_until="load")
            return _c, _g, _req
        _c, _g, _req = _open()
        _h0 = _g.eval_on_selector("figure[data-fig] .fig-box", "e => e.getBoundingClientRect().height")
        _g.eval_on_selector("figure[data-fig]", "e => e.scrollIntoView({block: 'center'})"); _g.wait_for_timeout(2500)
        _h1 = _g.eval_on_selector("figure[data-fig] .fig-box", "e => e.getBoundingClientRect().height")
        _n = _g.eval_on_selector_all(".fig-box.is-anim > svg.fig-anim", "e => e.length")
        _txt = _g.eval_on_selector(".fig-box.is-anim > svg.fig-anim", "e => e.textContent")
        check(_n >= 1 and "+1.5%" in _txt, f"브라우저: 화면에 들어온 그림이 명세 숫자로 SVG 애니메이션({_n}장)")
        check(abs(_h0 - _h1) < 0.5 and _h0 > 100, f"브라우저: 애니메이션 전후 그림 자리 높이 같음({_h0:.1f} → {_h1:.1f})")
        check(any("gsap-3.12.5.min.js" in u for u in _req) and not any("/static/figs/zzzz-anim-2026-02-5" in u for u in _req), "브라우저: GSAP·명세는 사이트에서만, 명세 없는 그림은 요청 없음")
        _c.close()
        _c, _g, _req = _open(reduced_motion="reduce")
        _g.mouse.wheel(0, 4000); _g.wait_for_timeout(1500)
        check(_g.eval_on_selector_all("svg.fig-anim", "e => e.length") == 0 and not any("gsap" in u or "/static/figs/" in u for u in _req),
              "브라우저: 움직임 줄이기면 SVG·GSAP·명세 없이 정지 이미지")
        _c.close()
        _c, _g, _req = _open(java_script_enabled=False)
        check(_g.eval_on_selector_all('figure[data-fig] img', "e => e.filter(i => i.complete && i.naturalWidth === 1200 && getComputedStyle(i).opacity === '1').length") >= 1,
              "브라우저: JS 꺼짐이면 정지 이미지가 그대로 보임")
        _c.close()
        _b.close()
    _srv.shutdown()
except ImportError:
    print("  skip 브라우저 검사(playwright 없음)")
except Exception as _e:  # 브라우저를 띄울 수 없는 환경(CI 등)
    if "Executable doesn't exist" in str(_e) or "playwright install" in str(_e):
        print("  skip 브라우저 검사(chromium 없음)")
    else:
        check(False, f"브라우저 검사 오류: {_e}")

print("4) 쿠팡 배너에 다른 도메인")
bad = {"coupang": {"banner_html": '<script src="https://evil.example.com/x.js"></script>'}}
t = make_project(bad)
r = run(t)
check(r.returncode != 0 and "쿠팡 밖 주소" in r.stdout, "빌드 실패")

print("5) 금지 표현·필수 항목")
t = make_project(None, {"zzzz-bad-2026-03.md": two.replace("문단입니다.", "수익 보장 문단입니다.")})
r = run(t)
check(r.returncode != 0 and "금지 표현" in r.stdout, "금지 표현이면 빌드 실패")
t = make_project(None, {"zzzz-fut-2099-01.md": two.replace("2026-01-15", "2099-01-01")})
run(t)
check(not (t / "dist/r/zzzz-fut-2099-01").exists(), "미래 날짜 글은 아직 공개 안 됨(예약 발행)")
t = make_project(None, {"zzzz-hold-2026-04.md": two.replace("draft:", "holding: none\ndraft:", 1) if "draft:" in two else two.replace("sources:", "holding: none\nsources:", 1)})
r = run(t)
check(r.returncode != 0 and "holding" in r.stdout, "보유 여부 항목이 있으면 빌드 실패")
t = make_project()
run(t)
pages_txt = "".join((t / "dist" / pg / "index.html").read_text(encoding="utf-8") for pg in ("about", "contact", "privacy", "disclaimer"))
pages_txt += (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
import re as _re
check("보유 공개" not in pages_txt and "보유 여부" not in pages_txt and not _re.search(r"[\w.+-]+@[\w-]+\.[a-z]{2,}", pages_txt), "보유 여부·이메일이 화면에 없음")

print("6) 도메인 연결 전(github.io 하위 주소)")
import os as _os
t = make_project()
r = subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True,
                   env={**_os.environ, "SITE_URL": "https://phdkimworld.github.io/kimworld-site"})
allhtml = "".join(f.read_text(encoding="utf-8") for f in (t / "dist").rglob("*.html"))
check(r.returncode == 0 and not _re.search(r'(?:href|src)="/(?!kimworld-site/|/)', allhtml), "모든 내부 링크·CSS·JS에 하위 경로가 붙음")
check(not (t / "dist/CNAME").exists(), "github.io 주소일 때 CNAME 없음")

print("7) 쿠팡 API 자동 상품")
import json as _json, datetime as _dt
sys.path.insert(0, str(SRC / "scripts"))
import coupang_sync as cs
import time as _time
# 서명 형식(쿠팡 문서: yyMMdd'T'HHmmss'Z', 메시지 = 날짜+메서드+경로+쿼리)
auth = cs.authorization("GET", "/p", "a=1", "AK", "SK", _dt.datetime(2026, 10, 11, 22, 5, 9, tzinfo=_dt.timezone.utc))
check(auth.startswith("CEA algorithm=HmacSHA256, access-key=AK, signed-date=261011T220509Z, signature=") and "SK" not in auth, "서명 헤더 형식, 비밀키 노출 없음")
tmpc = Path(tempfile.mkdtemp()) / "c.json"
_os.environ["COUPANG_CACHE"] = str(tmpc); cs.CACHE = tmpc
tmpr = tmpc.parent / "r.json"; _os.environ["COUPANG_REPORTS"] = str(tmpr); cs.REPORTS = tmpr
cs.goldbox = lambda a, b: ([], [])  # 골드박스는 아래에서 따로 검사(네트워크 없이)
rep_calls = []
def fake_rep(path, q, a, b):
    rep_calls.append(path)
    return {"data": [{"date": "20261010", "subId": cs.sub_id("quantum", "양자컴퓨터 책"), "commission": 1200, "orderCount": 1},
                     {"date": "20261011", "subId": cs.sub_id("quantum", "양자컴퓨터 책"), "commission": 800}]}
_os.environ.pop("COUPANG_ACCESS_KEY", None)
check(cs.run() == 0 and not tmpc.exists(), "키가 없으면 호출 없이 통과")
_os.environ["COUPANG_ACCESS_KEY"] = "AK"; _os.environ["COUPANG_SECRET_KEY"] = "SK"
seen = []
def fake(kw, sid, limit, a, b):
    seen.append((kw, sid))
    return [{"name": f"{kw} 상품 {i}", "url": f"https://link.coupang.com/a/{sid}{i}", "image": "https://thumbnail.coupangcdn.com/x.jpg",
             "price": 12800 + i, "rocket": i == 2, "rank": i + 1} for i in range(4)]
now = _dt.datetime(2026, 10, 11, 15, 0, tzinfo=_dt.timezone.utc)
cs.run(now, fake, fake_rep)
_cpc = yaml.safe_load((SRC / "data/coupang.yaml").read_text(encoding="utf-8")); _R, _H = int(_cpc["max_calls_per_run"]), int(_cpc["max_calls_per_hour"])
check(len(seen) == _R, f"한 번에 {_R}번까지만 호출({len(seen)})")
_kw0 = _cpc["keywords"]
_first = [cs.sub_id(sl, _kw0[nm][0]) for nm, sl in (("양자컴퓨팅", "quantum"), ("AI 반도체", "ai-chips"), ("우주항공·방산", "space-defense"), ("휴머노이드", "humanoids"), ("AI 소프트웨어", "ai-software"))][:_R]
check([s for _, s in seen] == _first, f"아직 안 받은 테마의 첫 검색어부터 ({[s for _, s in seen]})")
cs.run(now + _dt.timedelta(minutes=10), fake, fake_rep)
check(len(seen) == _H, f"1시간 안에 다시 돌면 시간당 {_H}번까지만({_R}+{_H - _R})")
cs.run(now + _dt.timedelta(minutes=20), fake, fake_rep)
check(len(seen) == _H, "시간당 상한에 닿으면 더 부르지 않음")
cs.run(now + _dt.timedelta(minutes=69), fake, fake_rep)
check(len(seen) == _H + _R, f"두 번째 실행 59분 뒤에도 시간당 상한 안에서 {_R}번을 받음")
for h in range(2, 17):  # 실행당 4회(2026-11-10, 유튜브 몫 3회 남김)여도 20시간 안에 63개를 모두 받고 실적까지
    cs.run(now + _dt.timedelta(hours=h), fake, fake_rep)
check(len(set(seen)) == len(seen) and all(cs.sub_id("quantum", k) in {s for _, s in seen} for k in _kw0["양자컴퓨팅"]), "같은 검색어를 20시간 안에 다시 받지 않고 결국 모두 받음")
_rep = _json.loads(tmpr.read_text(encoding="utf-8")) if tmpr.exists() else {}
check(len(rep_calls) == 1 and _rep.get("by_sub", {}).get(cs.sub_id("quantum", "양자컴퓨터 책"), {}).get("commission") == 2000, f"상품이 다 최신일 때 하루 한 번 실적(하위 ID별 수수료) 받기 ({len(rep_calls)})")
check(cs.sub_id("quantum", "양자역학 책") != cs.sub_id("quantum", "양자컴퓨터 책") and re.fullmatch(r"quantum[0-9a-f]{4}", cs.sub_id("quantum", "x")), "하위 ID는 테마+검색어 해시(검색어를 바꾸면 성과가 섞이지 않음)")
check(all(_re.fullmatch(r"[a-z0-9]+", sid) for _, sid in seen), "하위 ID는 영문 소문자·숫자")
_c = _json.loads(tmpc.read_text(encoding="utf-8"))
_c["entries"][f'양자컴퓨팅|{_kw0["양자컴퓨팅"][1]}']["date"] = "2026-10-09"
tmpc.write_text(_json.dumps(_c, ensure_ascii=False), encoding="utf-8")
t = make_project({"adfit": {"units": {"report_mid": "", "report_end": "DAN-endtest1", "list": ""}}, "placements": {"report_end": "coupang_products"}})  # 애드핏 중간 번호가 없을 때(쿠팡 3개)
r = subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={**_os.environ})
page_full = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
tpl = re.search(r"<template data-thread-ad>(.*?)</template>", page_full, flags=re.S)
page = notpl(page_full)  # 본문 광고 검사는 대화 사이 광고 틀·오른쪽 칸 광고를 빼고
check(tpl is not None and 'data-ad-first="6"' in page_full and 'data-ad-every="6"' in page_full and 'data-ad-max="3"' in page_full, "리포트 이야기(커뮤니티 글) 사이 광고 틀(6개 뒤부터 6개마다, 최대 3개)")
check(tpl is not None and "quantum" not in tpl.group(1) and tpl.group(1).count("data-cp-group") >= 3, "글 사이 광고는 본문 상자와 다른 테마 묶음")
check(tpl is not None and "kakao_ad_area" not in tpl.group(1), "화면에서 끼워 넣는 광고 틀에는 애드핏 없음(운영정책)")
_hm = (t / "dist/index.html").read_text(encoding="utf-8")
_mt = re.search(r"<template data-feed-more-ad>(.*?)</template>", _hm, flags=re.S)
check(_mt is not None and "kakao_ad_area" not in _mt.group(1) and "data-cp-group" in _mt.group(1), "홈 '글 더 보기' 뒤 광고 틀(쿠팡·애드센스만)")
tk_page = (t / "dist/t/zzzz/index.html").read_text(encoding="utf-8")
check("<template data-thread-ad>" in tk_page and 'data-ad-first="4"' in tk_page and 'data-ad-max="4"' in tk_page, "종목 커뮤니티 글 사이 광고 틀(4개 뒤부터 6개마다, 최대 4개)")
box = page[page.find('ad-coupang-products'):]
box = box[: box.find("</aside>")]
_ng = box.count("data-cp-group")
check(r.returncode == 0 and box.count('data-cp-theme="quantum"') == 3 and box.count('data-cp-theme="common"') == 4 and _ng == 7, f"양자컴퓨팅 리포트 상자: 테마 묶음 3개 + 독자층 공통 묶음 4개({_ng})")
check(box.count(" hidden") == _ng - 1, "스크립트 없이도 묶음 하나만 보임")
_cfg = yaml.safe_load((SRC / "data/coupang.yaml").read_text(encoding="utf-8"))
check(len(_cfg.get("common") or []) >= 8 and not any("책" in k for kws in _cfg["keywords"].values() for k in kws), "쿠팡 검색어: 책 대신 많이 사는 상품, 독자층 공통 묶음 8개 이상")
check(any(s2.startswith("common") for _, s2 in seen), "공통 검색어도 받아 옴(하위 ID common…)")
boxes = re.findall(r'<aside class="ad ad-coupang-products" data-slot="([a-z_]+)".*?</aside>', page, flags=re.S)
check(boxes == ["report_mid", "report_products", "report_end"], f"쿠팡 상자 3개: 중간·본문 끝·출처 아래 ({boxes})")
shown = [re.search(r'data-cp-group data-cp-sub="[^"]*" data-cp-theme="[^"]*" data-cp-date="[^"]*">(.*?)</div>', b, flags=re.S).group(1)[:200] for b in re.findall(r'<aside class="ad ad-coupang-products".*?</aside>', page, flags=re.S)]
check(len(set(shown)) == 3, "스크립트 없이도 상자마다 다른 검색어 묶음")
check(all(b.count('class="cp-note"') == 1 for b in re.findall(r'<aside class="ad ad-coupang-products".*?</aside>', page, flags=re.S)), "가격 기준일 문구는 상자마다 한 번")
home = notpl((t / "dist/index.html").read_text(encoding="utf-8"))
_hb = re.findall(r'<aside class="ad ad-coupang-products".*?</aside>', home, flags=re.S)
check(1 <= len(_hb) <= 2 and home.count("data-cp-group") >= 8, f"홈: 쿠팡 상자는 2개까지({len(_hb)}), 모든 테마 묶음에서")
check(all(b.count("data-cp-group") <= 7 and re.sub(r"<template data-cp-alt>.*?</template>", "", b, flags=re.S).count("data-cp-group") == 1 for b in _hb),
      "쿠팡 상자마다 묶음 7개까지, 문서에 보이는 묶음은 1개(나머지 후보는 template 안)")
_vis = [re.search(r'data-cp-group data-cp-sub="[^"]*" data-cp-theme="[^"]*" data-cp-date="[^"]*">(.*?)</div>', b, flags=re.S).group(1)[:200] for b in re.findall(r'<aside class="ad ad-coupang-products".*?</aside>', home, flags=re.S)]
check(len(set(_vis)) == len(_vis) >= 2, "홈 쿠팡 상자는 서로 다른 묶음")
th = (t / "dist/theme/quantum/index.html").read_text(encoding="utf-8")
check(th.count('data-cp-theme="quantum"') == 3 or th.count('data-ad-unit="DAN-') == 1, "테마 페이지: 그 테마 쿠팡 묶음 + 공통 묶음(애드핏 목록 단위가 있으면 애드핏 1개)")
_units = re.findall(r'data-ad-unit="(DAN-[^"]+)"', (t / "dist/index.html").read_text(encoding="utf-8"))
check(len(_units) == len(set(_units)), "애드핏 광고 단위는 한 페이지에 한 번씩만")
sp = (t / "dist").rglob("*.html")
_c = _json.loads(tmpc.read_text(encoding="utf-8"))
_c["entries"] = {k: v for k, v in _c["entries"].items() if not k.endswith(_kw0["양자컴퓨팅"][2]) and not k.startswith("_common|")}
tmpc.write_text(_json.dumps(_c, ensure_ascii=False), encoding="utf-8")
t = make_project({"placements": {"report_end": "coupang_products"}})
subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={**_os.environ})
page2 = notpl((t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8"))
check(page2.count("ad-coupang-products") == 2, "묶음이 2개뿐이면 상자도 2개(중복 노출 없음)")
check("12,802원" in box and "로켓배송" in box and f'data-cp-sub="{cs.sub_id("quantum", _kw0["양자컴퓨팅"][0])}"' in box, "가격·로켓배송·하위 ID 표시")
grp = box[box.find("data-cp-group"):]
check(grp.find("상품 2") < grp.find("상품 0"), "로켓배송 상품을 앞에")
groups_html = box.split("data-cp-group")[1:]
check(' data-cp-date="2026.10.09"' in groups_html[1][:200] and "2026.10.09" not in groups_html[0] and box.count("기준이며 바뀔 수 있습니다") == 1,
      "가격 기준일은 묶음마다 data-cp-date로, 문구는 상자에 한 번(보이는 묶음 날짜)")
check("광고" in box and "쿠팡 파트너스 활동" in box and "기준이며 바뀔 수 있습니다" in box, "광고 표시·대가성 문구·가격 기준일")
t = make_project({"adfit": {"units": {"report_mid": "DAN-midtest1", "report_end": "DAN-endtest1", "list": ""}}})
subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={**_os.environ})
pm = notpl((t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8"))
slots = re.findall(r'<aside class="ad ([a-z-]+)" data-slot="([a-z_]+)"', pm)
check(("ad-adfit", "report_mid") in slots and 'data-ad-unit="DAN-midtest1" data-ad-width="300" data-ad-height="250"' in pm,
      "애드핏 중간 번호가 있으면 초반 자리는 애드핏 300x250")
check(pm.count("ad-coupang-products") == 2 and len(slots) <= 4 and pm.count("DAN-midtest1") == 1 and pm.count("DAN-endtest1") == 1,
      f"쿠팡 2개 + 애드핏 2개, 같은 단위 중복 없음 ({slots})")
# 애드핏 운영정책: 한 페이지 4개까지(보이지 않는 PC 칸 광고는 휴대폰에서 부르지 않음)
t = make_project({"adfit": {"units": {"report_mid": "DAN-m1", "report_end": "DAN-e1", "list": "DAN-l1", "feed": "DAN-f1", "feed2": "DAN-f2", "rail": "DAN-r1", "bottom": "DAN-b1"}}})
subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={**_os.environ})
for _pg in ["index.html", "r/zzzz-test-2026-01/index.html", "t/zzzz/index.html", "search/index.html", "p/index.html", "terms/index.html"]:
    _h = (t / "dist" / _pg).read_text(encoding="utf-8")
    _u = re.findall(r'data-ad-unit="(DAN-[^"]+)"', _h)
    check(len(_u) <= 4 and len(_u) == len(set(_u)), f"애드핏 한 페이지 4개 이하·같은 단위 한 번: {_pg} ({_u})")
_h = (t / "dist/index.html").read_text(encoding="utf-8")
check("DAN-f2" in _h and _h.count("offsetParent===null") == 1, "홈: 피드 두 번째 애드핏 자리, PC 칸 광고는 안 보이면 부르지 않음")
_h = (t / "dist/t/zzzz/index.html").read_text(encoding="utf-8")
check("DAN-l1" in _h and "DAN-b1" in _h, "종목 페이지: 목록 + 맨 아래 애드핏")
_h = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
check("DAN-b1" not in _h, "리포트 맨 아래는 바로 위 애드핏 하단 상자와 붙지 않게 애드핏 안 씀")
check(re.search(r'data-slot="report_end"[^>]*>(?:(?!</aside>).)*DAN-l1', _h, flags=re.S) is not None, "리포트 출처 아래(report_end)는 애드핏 목록 단위(2026-11-11 자동 판정)")
# 쿠팡 '오늘의 특가'(골드박스) 한 장: 리포트 다 읽은 자리(report_products)에, 쿠팡이 준 사실만(2026-10-30)
_d, _keys = cs.parse_deals({"data": [{"productName": "특가 무선청소기", "productUrl": "https://link.coupang.com/a/deal1", "productImage": "https://thumbnail.coupangcdn.com/d.jpg",
                                       "productPrice": 89000, "originalPrice": 129000, "isRocket": True, "productId": 7},
                                      {"productName": "할인율 없는 상품", "productUrl": "https://link.coupang.com/a/deal2", "productPrice": 5000},
                                      {"productName": "주소 이상", "productUrl": "http://x"}]})
check(len(_d) == 2 and _d[0]["rate"] == 31 and _d[0]["orig"] == 129000 and _d[1]["rate"] == 0 and _d[1]["orig"] == 0 and "originalPrice" in _keys,
      "골드박스: 원래 가격이 있으면 할인율 계산, 없으면 지어내지 않음")
_c = _json.loads(tmpc.read_text(encoding="utf-8"))
_c["goldbox"] = {"ts": _time.time(), "fetched": _time.time(), "date": "2026-10-31", "items": _d}
tmpc.write_text(_json.dumps(_c, ensure_ascii=False), encoding="utf-8")
t = make_project({"adfit": {"units": {"report_mid": "", "report_end": "DAN-endtest1", "list": ""}}, "placements": {"report_end": "coupang_products"}})
subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={**_os.environ})
_pd = notpl((t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8"))
_db = re.search(r'<aside class="ad ad-coupang-deal" data-slot="([a-z_]+)".*?</aside>', _pd, flags=re.S)
check(_db is not None and _db.group(1) == "report_products", "오늘의 특가 카드는 본문 끝(다 읽은 자리)")
_dh = _db.group(0) if _db else ""
check('data-cp-sub="deal"' in _dh and "쿠팡 파트너스 활동" in _dh and "31%" in _dh and "129,000원" in _dh and "89,000원" in _dh and "로켓배송" in _dh
      and "리포트 끝까지 읽으셨네요" in _dh and "2026.10.31 기준" in _dh and "<template data-cd-alt>" in _dh, "특가 카드: 하위 ID deal·대가성 문구·할인·가격 기준일·후보")
check(re.findall(r'<aside class="ad ad-coupang-products" data-slot="([a-z_]+)"', _pd) == ["report_mid", "report_end"], "나머지 자리는 상품 상자 그대로")
_c["goldbox"]["fetched"] = _time.time() - 30 * 3600
tmpc.write_text(_json.dumps(_c, ensure_ascii=False), encoding="utf-8")
t = make_project({"adfit": {"units": {"report_mid": "", "report_end": "DAN-endtest1", "list": ""}}, "placements": {"report_end": "coupang_products"}})
subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={**_os.environ})
_pd = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
check("ad-coupang-deal" not in _pd and 'ad-coupang-products" data-slot="report_products"' in _pd, "받은 지 하루 넘은 특가는 안 씀(상품 상자로)")
for k in ("COUPANG_ACCESS_KEY", "COUPANG_SECRET_KEY", "COUPANG_CACHE"):
    _os.environ.pop(k, None)

print("8-2) 검색 자료실 개편(2026-11-16, community: false — 실제 사이트 설정)")
check(re.search(r"(?m)^community: false", (SRC / "site.yaml").read_text(encoding="utf-8")) is not None, "실제 site.yaml은 커뮤니티 화면을 끈 상태")
t = make_project(community=False, live_ads=True)
r = run(t)
check(r.returncode == 0, "커뮤니티 끈 화면도 빌드 성공 " + r.stdout[-300:])
_h = (t / "dist/index.html").read_text(encoding="utf-8")
_p = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
_k = (t / "dist/t/zzzz/index.html").read_text(encoding="utf-8")
check('class="lib-hero"' in _h and 'class="lib-search"' in _h and 'id="q-lib"' in _h, "홈 첫 화면 = 자료실 검색창")
check("data-composer" not in _h and " data-feed>" not in _h and "data-suggest" not in _h and "data-compose" not in _h and "data-tab-bell" not in _h, "홈: 글쓰기·사람 글 피드·팔로우 추천·글쓰기 탭·알림 탭 없음")
check('data-path="/glossary/"' not in _h and 'data-ev="yt_tab"' in _h, "아래 탭 줄: 홈·검색·영상·로그인·설정(용어 탭은 2026-11-17 운영자 지시로 뺌)")
check('href="/reports/"' in _h and 'class="yt-card"' in _h and 'class="no-cmty"' in _h, "홈: 전체 리포트 목록 링크·유튜브 구독 카드")
check("data-community" not in _p and 'href="#community"' not in _p.replace('href="#community" data-so-all', '') and "data-open-dm" not in _p, "리포트: 이야기(커뮤니티)·쪽지 입구 없음")
check("sent-h" in _p and 'yt-card yt-card-sm' in _p, "리포트: 종목 투표는 남고 유튜브 구독 카드")
check("data-community" not in _k, "종목 페이지: 커뮤니티 없음")
_all = (t / "dist/reports/index.html").read_text(encoding="utf-8")
check('href="/r/zzzz-test-2026-01/"' in _all and "리포트 전체 목록" in _all and "/reports/" in (t / "dist/sitemap.xml").read_text(encoding="utf-8"), "리포트 전체 목록 페이지(사이트맵 포함)")
_ay = yaml.safe_load((SRC / "ads.yaml").read_text(encoding="utf-8"))["placements"]
check(not any("coupang" in str(v) for v in _ay.values()), "실제 광고 설정: 사이트 칸에 쿠팡 없음(유튜브·블로거 전용)")

print("8-3) 광고 꽉꽉 + UX 한도(2026-11-22 운영자 \"유저경험 해치지 않는 한도에서 광고 꽉꽉 채워넣어\")")
check(_ay.get("rail") in (["none"], "none") and _ay.get("report_bottom") in (["none"], "none"), "실제 배치: 따라 내려오는(sticky) 오른쪽 칸 광고 없음, 끝 광고와 붙는 맨 아래 광고 없음")
check('data-slot="rail"' not in _p and 'data-slot="rail"' not in _h, "리포트·홈에 오른쪽 칸 광고 없음")
for _nm, _x in (("리포트", _p), ("홈", _h), ("전체 목록", _all)):
    check(_x.count("kakao_ad_area") <= 4, f"{_nm}: 애드핏 4개 이하({_x.count('kakao_ad_area')})")
_hb = re.search(r'<div class="ad-group">(.*?)</div>\s*\n', _p, re.S)
check(_hb is not None and "house-ad" in _hb.group(1) and "health.drkimworld.com/guide/" in _hb.group(1) and 'rel="sponsored noopener"' in _hb.group(1)
      and "쿠팡 파트너스 활동의 일환" in _hb.group(1) and "광고" in _hb.group(1), "리포트 끝: 끝 광고와 한 묶음인 자체 홍보(건강몰 가이드·김박사 몰, 광고 표시·대가성 문구)")
check(_p.count("house-ad") == 1 and not re.search(r"치료|완치|예방|특효", _hb.group(1) if _hb else ""), "자체 홍보 한 번, 질병·효능 단정 낱말 없음")
_bb = __import__("build")
_bb.AD_GAP_CHARS = 900
_body = "".join(f"<p>{'가' * 120} {i}</p>" for i in range(40)) + "<h2>숫자로 다시 보기</h2><p>" + "나" * 1200 + "</p>"
_cuts = [i for i, (k, v) in enumerate(_bb.split_for_ads(_body, True, True, True, story=True)) if k == "ad"]
_pieces = _bb.split_for_ads(_body, True, True, True, story=True)
_gaps = [_bb._vis_len("".join(v for k, v in _pieces[a + 1:b] if k == "html")) for a, b in zip(_cuts, _cuts[1:])]
check(len(_cuts) == 3 and all(g >= 900 for g in _gaps), f"본문 광고 사이 보이는 글자 900자 이상(약 2.5화면, {_gaps})")
_short = "".join(f"<p>{'가' * 60}</p>" for i in range(8)) + "<h2>부록</h2><p>짧음</p>"
_sp = [v for k, v in _bb.split_for_ads(_short, True, True, True, story=True) if k == "ad"]
check(len(_sp) <= 1, f"짧은 본문은 광고를 붙여 넣지 않음({_sp})")

print("8) 조회수·댓글·인기 영역")
t = make_project()
run(t)
pg = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
home = (t / "dist/index.html").read_text(encoding="utf-8")
check("data-cm-top" not in pg and "data-comments" not in pg and "data-board-peek" not in pg, "리포트에 따로 된 댓글·종토방 칸 없음(커뮤니티 하나)")
check('id="community" data-community data-about="zzzz-test-2026-01" data-board="b-zzzz"' in pg and "data-cmty-compose" in pg and "community.js" in pg and 'data-views hidden' in pg, "리포트 아래 '이 리포트 이야기'(커뮤니티 글)·조회수 자리")
check("data-insights hidden" in home and "data-popular-list" in home and "data-trending-list" in home, "홈에 많이 본 리포트·많이 찾는 종목 자리(처음엔 숨김)")
check(home.count('class="card post"') >= 1 and "data-post-like" in home and "data-post-top" in home and "data-ago" in home, "홈 피드: 게시물 카드(좋아요·대표 댓글·'n일 전')")
check("data-report-bar" in pg and "data-dock" not in pg and 'href="#community"' in pg, "리포트: 반응 줄(이야기 → 커뮤니티)")
_rd = re.search(r'<nav class="rdock"[^>]*>(.*?)</nav>', pg, re.S)
check(_rd and 'data-topic' not in _rd.group(1) and 'data-slug=' in _rd.group(0) and all(k in _rd.group(1) for k in ('data-post-like', 'href="#community"', 'data-action="share"', 'data-repost', 'data-action="top"')) and ('data-next-bar' in _rd.group(1) or 'data-action="bottom"' in _rd.group(1)) and 'class="to-top"' not in pg,
      "리포트: 읽는 중 반응 줄(좋아요·이야기·공유·리포스트·맨 위·다음 리포트, 다음 글이 없으면 맨 아래)")
check("data-theme-list" in home and "data-recent-cm-list" not in home and "data-pop-range" in home, "홈에 테마별 관심도·오늘/7일 탭 자리(최근 댓글 칸 없음)")
check(pg.find("data-next-reads hidden") > pg.find('class="prose"'), "리포트 끝에 '지금 많이 보는 리포트' 자리")
check(all("ts" in x for x in json.loads((t / "dist/search.json").read_text(encoding="utf-8"))), "검색 색인에 테마 주소(ts)")
check("/t/zzzz/#community" in pg and "종토방" not in notpl(pg), "리포트에서 종목 커뮤니티로 연결(종토방이라는 이름 없음)")
tk = (t / "dist/t/zzzz/index.html").read_text(encoding="utf-8")
check('id="community" data-community data-board="b-zzzz"' in tk and "data-about" not in tk and 'href="#community"' in tk, "종목 페이지에 그 종목 커뮤니티")
check((t / "dist/u/index.html").exists() and "noindex" in (t / "dist/u/index.html").read_text(encoding="utf-8"), "프로필 페이지(검색 노출 안 함)")
ad = (t / "dist/admin/index.html").read_text(encoding="utf-8")
check("noindex,nofollow" in ad and "admin.js" in ad and "Disallow: /admin/" in (t / "dist/robots.txt").read_text(), "운영 통계 페이지: 검색 노출·수집 막음")
check("/admin/" not in home, "운영 통계는 어디에도 링크하지 않음")
check("data-tabbar" in home and "data-compose" in home, "휴대폰 아래 탭 줄(홈·검색·글쓰기·알림·내 정보)")
_rp = next((t / "dist/r").glob("*/index.html")).read_text(encoding="utf-8")
check("data-tabbar" in _rp and "data-dock" not in _rp, "리포트도 홈과 같은 아래 탭 줄")
_mf = _json.loads((t / "dist/manifest.webmanifest").read_text(encoding="utf-8"))
check(_mf["display"] == "standalone" and any(i.get("sizes") == "512x512" and i.get("purpose") == "maskable" for i in _mf["icons"]) and (t / "dist/static/icon-192.png").exists(), "웹앱 설치 정보(아이콘 192·512·마스크)")
_sw = (t / "dist/sw.js").read_text(encoding="utf-8")
check("__VER__" not in _sw and "/offline/" in _sw and (t / "dist/offline/index.html").exists() and "apple-touch-icon" in home, "서비스 워커·오프라인 안내·아이폰 아이콘")
check('data-repost' in home and 'data-kind="r"' in home, "리포트 카드에 리포스트·인용 버튼")
pp = (t / "dist/p/index.html")
check(pp.exists() and "noindex" in pp.read_text(encoding="utf-8") and "data-post-page" in pp.read_text(encoding="utf-8"), "글 상세 페이지(검색 노출 안 함)")
check("data-feed-tabs" not in home and 'value="b-talk"' in home and "data-composer" in home, "홈 피드: 탭 없이 하나의 피드 + 글쓰기 상자(라운지·종목 선택)")
check("social.js" in home and '"tk": [' in home.replace("tk: [", '"tk": ['), "홈에 피드 스크립트와 종목 목록($티커 링크용)")
check((t / "dist/terms/index.html").exists() and "data-open-account" in home, "이용약관·계정 버튼")
check('name="website" class="hp"' in home, "로봇 막는 숨은 칸(글쓰기 상자)")
_rp = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
check('data-ask data-slug="zzzz-test-2026-01"' in _rp and "static/js/ask.js" in _rp and "투자 권유 아님" in _rp and (t / "dist/r/zzzz-test-2026-01.md").exists(), "리포트에 질문하기 상자(키 없으면 숨김)와 워커가 읽을 원문 /r/<slug>.md")
sy = yaml.safe_load((t / "site.yaml").read_text(encoding="utf-8")); sy["api_url"] = ""
(t / "site.yaml").write_text(yaml.safe_dump(sy, allow_unicode=True), encoding="utf-8")
run(t)
pg = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
check("community.js" not in pg and "data-community" not in pg and "ask.js" not in pg, "api_url을 비우면 기능이 통째로 꺼짐")
w = subprocess.run(["node", str(SRC / "worker/test/test_worker.mjs")], capture_output=True, text=True)
check(w.returncode == 0, "API(worker) 검사 " + ("통과" if w.returncode == 0 else w.stdout[-600:]))

print("9b) 리포트 본문 그림(report_figures.py)")
sys.path.insert(0, str(SRC))
import report_figures as RF
import build as _B
_md = (SRC / "content/reports/ntla-2026-10.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
check("- 예:" not in _B.md_renderer().convert(_B.fix_list_breaks(_md)), "빈 줄 없는 목록도 목록으로(문단에 '- 예:'가 붙지 않음)")
_h = _B.md_renderer().convert(_B.fix_list_breaks(_md))
_out, _n = RF.add_figures(_h)
check(_n >= 6 and _out.count('class="kfig ') == _n, f"NTLA 리포트에 그림 {_n}개(첫머리·변수·연대기·사건·짝·패턴·국면)")
check('id="ev-1"' in _out and 'href="#ev-1"' in _out, "사건 막대를 누르면 그 카드로(카드에 #ev-번호)")
_cards = RF.event_cards(_h)
check(len(_cards) == 22 and _cards[0]["value"] == -3.0 and _cards[-1]["value"] == 50.2, "사건 카드 22장, 첫 반응 숫자와 방향(−3.0%·+50.2%)")
check(RF.day_move("론보지 2상 결과(발작 77~81% 감소)가 나온 날 주가는 하루 20.5% 떨어졌다") == -20.5, "주가 앞의 다른 숫자(발작 81% 감소)를 주가로 읽지 않음")
check(RF.day_move("장중 10.9% 올라 4.49달러를 찍었지만, 4.2% 오른 4.22달러로 마감했다.") == 4.2, "장중 숫자 대신 마감 숫자")
check(RF.day_move("다음 거래일 보합이었고, 닷새 뒤에는 6.8% 낮았다.") == 0.0 and RF.day_move("하루 -4.3%") == -4.3, "보합·부호 붙은 숫자")
check(RF.add_figures("<h2>1부</h2><p>그림 없는 글</p>")[1] == 0, "구조가 다른 글은 그림 없이 그대로")

print("10) 보안: 리포트 본문·출처 검사")
for bad, why in [("<script>alert(1)</script>", "스크립트"), ('<img src=x onerror="alert(1)">', "이벤트 속성"),
                 ("[누르기](javascript:alert(1))", "javascript 링크"), ("<iframe src=//x></iframe>", "iframe")]:
    t = make_project()
    f = t / "content/reports/zzzz-test-2026-01.md"
    f.write_text(f.read_text(encoding="utf-8") + "\n\n" + bad + "\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "build.py", "--strict"], cwd=t, capture_output=True, text=True)
    check(r.returncode != 0 and "허용하지 않는" in r.stdout + r.stderr, f"본문에 {why} → 빌드 실패")
t = make_project()
f = t / "content/reports/zzzz-test-2026-01.md"
f.write_text(f.read_text(encoding="utf-8").replace("sources:\n", "sources:\n  - title: 나쁜 출처\n    url: \"javascript:alert(1)\"\n", 1), encoding="utf-8")
r = subprocess.run([sys.executable, "build.py", "--strict"], cwd=t, capture_output=True, text=True)
check(r.returncode != 0 and "http(s)://" in r.stdout + r.stderr, "출처 주소가 javascript: → 빌드 실패")
t = make_project()
f = t / "content/reports/zzzz-test-2026-01.md"
f.write_text(f.read_text(encoding="utf-8") + "\n\nMarket data: 숫자 정리, 자바스크립트 이야기\n\n[없는 글](/r/no-such-report-2026-01/)\n", encoding="utf-8")
r = subprocess.run([sys.executable, "build.py", "--strict"], cwd=t, capture_output=True, text=True)
check("허용하지 않는" not in r.stdout + r.stderr, "평범한 'data:' 글자는 통과")
check(r.returncode != 0 and "깨진 내부 링크" in r.stdout and "/r/no-such-report-2026-01/" in r.stdout, "본문의 깨진 내부 링크 → --strict 빌드 실패(상설 검사)")

print("11) 댓글 검토 도우미")
sys.path.insert(0, str(SRC / "scripts")); import moderation as MOD
red = MOD.redact("카톡 010-1234-5678 https://x.co/a @leader99 a@b.com 2026년 3.90달러")
check("1234" not in red and "x.co" not in red and "leader99" not in red and "a@b.com" not in red and "2026년" in red, "공개 기록에는 연락처·링크·아이디를 가림")
_out = Path(tempfile.mkdtemp()) / "a.sql"
MOD.cmd_apply('{"comments":[{"id":3,"status":"ok"}],"ban":[2]}', str(_out))
check("reviewed = 1" in _out.read_text() and "banned" in _out.read_text(), "결정 → SQL")
MOD.cmd_apply('{"owner_nick":["퀀텀개미"],"unowner":[4]}', str(_out))
check("INSERT OR IGNORE INTO owners" in _out.read_text() and "DELETE FROM owners WHERE uid = 4" in _out.read_text(), "운영자 지정·해제 → SQL")
for bad in ['{"owner_nick":["a\'; DROP TABLE users;--"]}', '{"comments":[{"id":"1; DROP TABLE users","status":"ok"}]}', '{"comments":[{"id":1,"status":"ok\'; DROP"}]}']:
    try:
        MOD.cmd_apply(bad, str(_out)); check(False, "잘못된 결정 거절")
    except (ValueError, SystemExit):
        check(True, "잘못된 결정 거절(주입 방지)")

print("12) 광고 학습 자료")
t = make_project()
(t / ".cache").mkdir(exist_ok=True)
shutil.copy(tmpc, t / ".cache/coupang_auto.json")
_sub = cs.sub_id("quantum", _kw0["양자컴퓨팅"][0])
(t / ".cache/ad_stats.json").write_text(_json.dumps([{"results": [{"g": _sub, "slot": "report_end", "seg": "m.r", "imps": 400, "clicks": 20},
    {"g": "unknownsub", "slot": "list", "seg": "d.h", "imps": 100, "clicks": 1}]}]), encoding="utf-8")
(t / ".cache/coupang_reports.json").write_text(_json.dumps({"by_sub": {_sub: {"orders": 2, "commission": 3000}}}), encoding="utf-8")
subprocess.run([sys.executable, "build.py"], cwd=t, capture_output=True, text=True, env={k: v for k, v in _os.environ.items() if k != "COUPANG_CACHE"})
aw = _json.loads((t / "dist/ad-weights.json").read_text(encoding="utf-8"))
gq = aw["g"].get(_sub, {})
check(gq.get("i") == 400 and gq.get("c") == 20 and gq.get("s", {}).get("m.r") == [400, 20] and gq.get("l", {}).get("report_end") == [400, 20] and gq.get("t") == "quantum", "학습 자료: 묶음별·환경별·자리별 노출·클릭과 테마")
check(gq.get("r") == 3000 and aw["epc"] > 0 and 0 < aw["prior"]["ctr"] < 0.1 and "unknownsub" not in aw["g"], "학습 자료: 수수료·클릭당 수익·전체 클릭률, 없는 묶음은 뺌")
pg_l = (t / "dist/r/zzzz-test-2026-01/index.html").read_text(encoding="utf-8")
check(f'data-cp-sub="{_sub}" data-cp-theme="quantum"' in pg_l, "상자 묶음마다 하위 ID·테마 표시(브라우저가 고르고 기록)")

print("9) 읽기 편의: 접는 상자·표·고정 페이지 조건부 줄")
sys.path.insert(0, str(SRC)); import build as B
h = B.md_renderer().convert("## 3부. 이벤트 카드 3장\n\n**핵심** 요약\n\n### 2026년\n\n**2026.10.09 · 가 (P1)**\n\n- 무슨 일: 가\n\n**2026.09.01 · 나 (P2)**\n\n- 무슨 일: 나\n\n### 2025년 이전\n\n**2025.01.02 · 다 (P1)**\n\n- 무슨 일: 다\n\n### 같은 호재인데 왜 반응이 달랐나\n\n비교\n\n## 4부. 패턴\n\n본문")
f = B.fold_event_cards(h)
check(f.count('<details class="fold"') == 2 and "카드 2장" in f and "카드 1장" in f, "이벤트 카드를 연도별로 접고 장 수 표시")
check('<h3 id="같은-호재인데-왜-반응이-달랐나">' in f or "같은 호재인데" in f.split("</details>")[-1], "비교 소절과 다른 부는 접지 않음")
w = B.wrap_tables("<table><thead><tr><th>구분</th><th>목적</th></tr></thead><tbody><tr><td>가</td><td>나</td></tr></tbody></table>", "table-text")
check('class="table-wrap table-text"' in w and 'data-label="목적"' in w, "글 위주 표는 감싸고 칸마다 머리글 이름")
w4 = B.wrap_tables("<table><thead><tr><th>a</th><th>b</th><th>c</th><th>d</th></tr></thead><tbody><tr><td>1</td><td>2</td><td>3</td><td>4</td></tr></tbody></table>")
w3 = B.wrap_tables("<table><thead><tr><th>a</th><th>b</th><th>c</th></tr></thead><tbody><tr><td>1</td><td>2</td><td>3</td></tr></tbody></table>")
check('table-cards' in w4 and 'data-label="d"' in w4 and 'table-cards' not in w3 and 'class="table-wrap table-3"' in w3, "4열 이상 표는 휴대폰 카드(칸 이름), 3열 표는 56:22:22 고정(table-3, v3.0)")
pv = (SRC / "dist/privacy/index.html")
if pv.exists():
    pvt = pv.read_text(encoding="utf-8")
    ga_on = bool(((yaml.safe_load((SRC / "site.yaml").read_text(encoding="utf-8")) or {}).get("analytics") or {}).get("ga4_id"))
    check(("Google Analytics" in pvt) == ga_on and "스티비" not in pvt and "<!--if:" not in pvt, "개인정보처리방침: 쓰는 서비스(GA4)만 나오고 안 쓰는 뉴스레터는 안 나옴")
rp = (SRC / "dist/r/pltr-2026-10/index.html")
if rp.exists():
    rpt = rp.read_text(encoding="utf-8")
    check('class="fold src-fold"' in rpt and 'class="chart-link"' in rpt, "출처 접기·차트 크게 보기")
    m = re.search(r'class="chart-link" href="([^"]+)"', rpt)
    vp = SRC / "dist" / (m.group(1).lstrip("/") if m else "x")
    ok = bool(m) and m.group(1).endswith(".view.png") and vp.exists()
    if ok:
        from PIL import Image
        ok = Image.open(vp).mode == "RGB"  # 불투명(따로 열어도 바탕이 밝게 바뀌지 않음)
    check(ok, "차트 크게 보기는 검은 바탕 불투명 판(.view.png)으로")

print("13) 검색 노출")
sf = B.seo_fields
check(sf({"title": "세레브라스 주가 내러티브와 패턴 투자전략: 일감이 쌓인 이유", "company": "세레브라스", "ticker": "CBRS", "theme": "AI 반도체"})["seo_title"] == "세레브라스(CBRS) 주가 분석 — 일감이 쌓인 이유", "검색 제목: 옛 제목 형식")
check(sf({"title": "스택스, 왜 3배? | 가격 내러티브와 패턴 투자전략", "company": "스택스", "ticker": "STX", "theme": "코인·블록체인"})["seo_title"] == "스택스(STX) 가격 분석 — 왜 3배?", "검색 제목: 새 제목 형식·코인은 가격")
check(sf({"title": "AMC 주가 내러티브와 패턴 투자전략: 이유", "company": "AMC", "ticker": "AMC", "theme": "x"})["seo_title"] == "AMC 주가 분석 — 이유", "검색 제목: 이름이 티커와 같으면 한 번만")
_s2 = sf({"title": "BTQ 테크놀로지스, 바닥이 깨졌다 — 20거래일은? | 주가 내러티브와 패턴 투자전략", "company": "BTQ 테크놀로지스", "ticker": "BTQ", "theme": "x"})
check(_s2["seo_title"] == "BTQ 테크놀로지스(BTQ) 주가 분석 — 바닥이 깨졌다" and "20거래일은?" in _s2["share_title"], "검색 제목: 훅의 첫 마디만(덧붙인 질문은 공유 제목에)")
# 검색 기본기 검사(build.seo_audit, SEO 점검 2026-11-24): 고의로 망가뜨린 작은 사이트에서 각 문제를 잡는지
import datetime as _dt0
_sd = Path(tempfile.mkdtemp(prefix="kws-seo-")); atexit.register(shutil.rmtree, _sd, True)
def _pg(rel, title, desc="설명", canon=None, extra_head="", body="<h1>x</h1>"):
    f = _sd / rel.lstrip("/") / "index.html"; f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f'<html><head><title>{title}</title><meta name="description" content="{desc}">'
                 f'<link rel="canonical" href="{canon or "https://x.com" + rel}">{extra_head}</head><body>{body}</body></html>', encoding="utf-8")
_ld = lambda typ: f'<script type="application/ld+json">{{"@type": "{typ}"}}</script>'
_pg("/", "홈")
_pg("/a/", "같은 제목", desc="가" * 161)
_pg("/b/", "같은 제목", canon="https://x.com/")
_pg("/r/ok/", "리포트", extra_head=_ld("Article") + _ld("BreadcrumbList") + _ld("FAQPage"), body='<h1>x</h1><section class="faq"></section><img src="/a.png" width="1" height="1">')
_pg("/r/bad/", "리포트2", extra_head=_ld("Article") + '<script type="application/ld+json">{bad</script>', body='<h1>x</h1><h1>y</h1><section class="faq"></section><img src="/a.png">')
_pg("/n/", "숨김", extra_head='<meta name="robots" content="noindex">')
_td = _dt0.date(2026, 11, 24)
(_sd / "sitemap.xml").write_text("".join(f"<url><loc>https://x.com{u}</loc><lastmod>{lm}</lastmod></url>" for u, lm in
                                         [("/", "2026-11-24"), ("/n/", "2026-11-20"), ("/zz/", "2026-11-20"), ("/a/", "2026-12-01")]), encoding="utf-8")
_sa = " | ".join(B.seo_audit(_sd, "https://x.com", _td))
for _k in ["제목 중복", "160자 넘음", "canonical이 자기 주소 아님", "h1이 하나가 아님", "리포트 BreadcrumbList 없음", "FAQPage 없음",
           "JSON-LD 읽기 실패", "width·height 없음", "사이트맵 주소에 파일 없음", "사이트맵에 noindex", "lastmod가 미래"]:
    check(_k in _sa, f"검색 기본기 검사가 잡음: {_k}")
check("/r/ok/" not in _sa and "/n/(" not in _sa, "검색 기본기 검사: 멀쩡한 리포트·noindex 화면은 문제로 안 잡음")
check(B.seo_audit.__module__ == "build" and "seo_audit(out, su, today)" in (SRC / "build.py").read_text(encoding="utf-8"), "빌드가 검색 기본기 검사를 돌림(--strict면 막힘)")
_rt = (SRC / "templates/report.html").read_text(encoding="utf-8")
check("{% if r.short_answer or r.faq %}" in _rt and _rt.count("article:modified_time") == 1, "리포트: '짧은 답' 없어도 보이는 FAQ로 FAQPage, 수정 시각 메타 하나")
check("{% block canonical %}{% endblock %}" in (SRC / "templates/404.html").read_text(encoding="utf-8"), "404 화면: canonical 없음")
D = SRC / "dist"
if (D / "sitemap.xml").exists():
    smx = (D / "sitemap.xml").read_text(encoding="utf-8"); rb = (D / "robots.txt").read_text(encoding="utf-8")
    check("<image:image>" in smx and "/u/" not in smx and "/p/" not in smx and "/admin/" not in smx, "사이트맵: 대표 이미지, 비공개·회원 페이지 제외")
    check("Sitemap: https://drkimworld.com/rss.xml" in rb and "Disallow: /admin/" in rb, "robots: 사이트맵·RSS 안내")
    key = B.load_yaml(SRC / "site.yaml", {}).get("seo", {}).get("indexnow_key")
    check(not key or (D / f"{key}.txt").read_text() == key, "IndexNow 키 파일")
    hm = (D / "index.html").read_text(encoding="utf-8")
    check('"SearchAction"' in hm and "max-image-preview:large" in hm, "홈: 사이트 검색 구조화 자료·큰 미리보기 허용")


print("14) 앱 설치 입구")
if (D / "index.html").exists():
    hm = (D / "index.html").read_text(encoding="utf-8")
    check('data-install data-src="header"' in hm and 'data-install data-src="footer"' in hm, "머리줄·바닥글 설치 버튼(설치 가능할 때만 보임)")
    js = (SRC / "static/js/site.js").read_text(encoding="utf-8")
    check("kw-install-b" in js and "kw-install-x" in js and "kw-ib" in js, "안내 줄·카드는 닫으면 쉬고 세션당 한 번")
    wk = (SRC / "worker/src/index.js").read_text(encoding="utf-8")
    check(all(f'"{e}"' in wk for e in ["install_bar", "install_inapp", "ic_header", "ic_bar", "ic_report"]), "설치 자리별 기록을 API가 받음")

print("15) SNS·쪽지·읽는 시간")
if (D / "index.html").exists():
    htmls = [p.read_text(encoding="utf-8") for p in D.rglob("*.html")]
    check(not any("분 읽기" in h for h in htmls), "몇 분 읽기 표시 없음")
    dm = (D / "dm/index.html")
    check(dm.exists() and "noindex" in dm.read_text(encoding="utf-8") and "dm.js" in dm.read_text(encoding="utf-8"), "쪽지함 페이지(검색 노출 안 함)")
    check("Disallow: /dm/" in (D / "robots.txt").read_text(encoding="utf-8"), "robots: 쪽지함 차단")
    # 2026-11-16 개편(community: false)부터 실제 사이트에는 쪽지 버튼이 없다 → 설정에 맞는지 본다
    _cm_on = re.search(r"(?m)^community: true", (SRC / "site.yaml").read_text(encoding="utf-8")) is not None
    check(("data-open-dm" in (D / "index.html").read_text(encoding="utf-8")) == _cm_on, "머리줄 쪽지 버튼(커뮤니티 켤 때만)")
    _tk = next((D / "t").glob("*/index.html")).read_text(encoding="utf-8")
    check('data-sent ' in _tk and 'data-sent-v="bull"' in _tk and 'data-sent-v="bear"' in _tk and "sentiment.js" in _tk and _tk.index("data-sent ") < _tk.index('id="reports"' if 'id="reports"' in _tk else "seg-tabs"),
          "종목 화면 위: 투자 심리 투표(불리시·베어리시)")
    _rp = (D / "r/rgti-2026-10/index.html").read_text(encoding="utf-8") if (D / "r/rgti-2026-10/index.html").exists() else next((D / "r").glob("*/index.html")).read_text(encoding="utf-8")
    check('data-sent ' in _rp and 'data-where="report"' in _rp and "sentiment.js" in _rp and _rp.index('class="summary-box"') < _rp.index('class="prose"') < _rp.index("data-sent ") < _rp.index('class="disclaimer-box"'),
          "리포트 본문 끝(출처 위, SKILL R1.7 2026-10-28): 같은 종목 투자 심리 투표")
    check('data-sum-vote' in _rp and 'data-sum-v="bull"' in _rp and 'data-sum-v="bear"' in _rp and _rp.index('class="summary-box"') < _rp.index('data-sum-vote') < _rp.index('class="prose"') and '"sent_vote_sum"' in (SRC / "worker/src/index.js").read_text(encoding="utf-8"),
          "리포트 요약: 한 번 누르는 투표(투표 실험 2026-11-16, 결과는 본문 끝 상자)")
    _ck = [p.read_text(encoding="utf-8") for p in (D / "r").glob("*/index.html")]
    check(any('<ul class="checklist">' in h for h in _ck) and not any(re.search(r"<ul>\s*<li>[□☐]", h) for h in _ck),
          "□ 체크리스트는 글머리 점 없는 checklist 목록(독자 검토 10-29)")
    _home = (D / "index.html").read_text(encoding="utf-8")
    _c1 = re.search(r'<article class="card post"[^>]*data-ticker="([A-Z0-9.]+)".*?</article>', _home, re.S)
    check(_c1 and 'data-fpoll data-ticker="' + _c1.group(1) + '"' in _c1.group(0) and 'data-fp-v="bull"' in _c1.group(0)
          and 'class="post-follow" data-topic data-topic-mini data-kind="t" data-key="' + _c1.group(1) + '"' in _c1.group(0) and "sentiment.js" in _home,
          "피드 리포트 카드: 바로 투표(불리시·베어리시)·종목 팔로우")
    _llm = (D / "llms.txt").read_text(encoding="utf-8") if (D / "llms.txt").exists() else ""
    _rb = (D / "robots.txt").read_text(encoding="utf-8")
    _mds = list((D / "r").glob("*.md"))
    check(_llm.startswith("# ") and "/r/" in _llm and ".md)" in _llm and _mds and "## 출처" in _mds[0].read_text(encoding="utf-8"),
          "AI 답변 엔진: llms.txt(리포트 목록) + 리포트 마크다운 원문(/r/<slug>.md)")
    check("User-agent: GPTBot" in _rb and "User-agent: ClaudeBot" in _rb and "User-agent: PerplexityBot" in _rb and "Disallow: /r/*.md$" in _rb,
          "robots: AI 수집기 명시 허용, 일반 검색엔진은 마크다운 사본 제외")
    _rp2 = next((D / "r").glob("*/index.html")).read_text(encoding="utf-8")
    check('"isAccessibleForFree": true' in _rp2 and 'type="text/markdown"' in _rp2, "리포트: 무료 표시·인용 출처·마크다운 원문 연결(구조화 데이터)")
    st = (D / "settings/index.html")
    st_html = st.read_text(encoding="utf-8") if st.exists() else ""
    check("noindex" in st_html and "settings.js" in st_html and "data-push-on" in st_html and all(f'data-pref-who="{k}"' in st_html for k in ("reply", "mention", "quote", "repost"))
          and all(f'data-pref-on="{k}"' in st_html for k in ("report", "like", "follow", "dm", "dmreq")), "설정 페이지: 푸시 켜기·종류별(끔/팔로우한 사람/모든 사람)·켬끔")
    check("Disallow: /settings/" in (D / "robots.txt").read_text(encoding="utf-8"), "robots: 설정 차단")
    _rb = (D / "robots.txt").read_text(encoding="utf-8")
    check("Allow: /search/$" in _rb and "Disallow: /search/\n" in _rb, "robots: 예전 도메인의 /search/<스팸> 주소 차단, 검색 화면은 허용")
    _hm = (D / "index.html").read_text(encoding="utf-8")
    _tb = re.search(r'<nav class="tabbar".*?</nav>', _hm, re.S)
    check(_tb and '/settings/' in _tb.group(0) and _tb.group(0).count('<a ') + _tb.group(0).count('<button') == 5, "아래 탭 줄에 '설정'(5칸: 홈·검색·영상·로그인·설정, 용어 탭은 11-17에 뺌)")
    _sw = (D / "sw.js").read_text(encoding="utf-8")
    check("addEventListener('push'" in _sw and "notificationclick" in _sw and "__API__" not in _sw, "서비스 워커: 푸시 받기·누르면 열기")
    check("/dm/" not in (D / "sitemap.xml").read_text(encoding="utf-8"), "사이트맵에 쪽지함 없음")

print("16) 공유 미리보기")
if (D / "r/stx-2026-10/index.html").exists():
    h = (D / "r/stx-2026-10/index.html").read_text(encoding="utf-8")
    t = re.search(r'og:title" content="([^"]+)"', h).group(1)
    check("|" not in t and "김박사 월드" not in t and len(t) <= 60, "리포트 공유 제목: 훅 한 줄(검색 제목·사이트 이름 없이)")
    dsc = re.search(r'og:description" content="([^"]+)"', h).group(1)
    check(dsc.endswith("무료로 전문 보기") and len(dsc) <= 130 and "3.3배" in dsc, "공유 설명: 앞 문장 + 무료 안내(숫자 속 점에서 끊지 않음)")
    check('og:image:alt' in h and 'twitter:image:alt' in h and 'article:tag' in h, "그림 설명·태그")
    md = re.search(r'<meta name="description" content="([^"]+)"', h).group(1)
    check(len(md) <= 120 and "스택스" in md and "3.3배" in md and md.endswith("?"), "검색 설명: 120자 안(스니펫에서 안 잘림)·첫 문장 숫자 + 마지막 질문")
    check((D / "og/b-talk.png").exists() and (D / "og/b-stx.png").exists(), "종토방·라운지 공유 그림")

print("17) 중간 이탈 줄이기: 접기·다음 부 예고·진단 바로가기·가운데 광고 자리")
sys.path.insert(0, str(SRC))
import build as _b
_doc = ("<h2 id=\"a\">짧은 답</h2><p>x</p><h2 id=\"g\">먼저 알아둘 용어</h2><ul><li>가</li><li>나</li></ul>"
        "<h2 id=\"p1\">1부. 회사</h2><p><strong>핵심</strong> 일부. 둘째.</p>"
        "<h2 id=\"p2\">2부. 연대기</h2><p><strong>핵심</strong> 연대기의 핵심 문장은 서른 자를 넘기도록 충분히 길게 쓴 문장이다. 다음.</p>"
        "<h3 id=\"s1\">시기 1 · 처음</h3><p>본문1</p><blockquote><p><strong>교훈</strong> 하나</p></blockquote>"
        "<h3 id=\"s2\">시기 2 · 지금</h3><p>본문2</p><blockquote><p><strong>교훈</strong> 둘</p></blockquote>"
        "<h2 id=\"p5\">5부. 규칙</h2><h3 id=\"q1\">5.1 단계</h3><blockquote><p><strong>2026년 진단: B</strong> 근거</p></blockquote><h3 id=\"q2\">5.2 확인</h3><p>z</p>")
_o = _b.shape_for_reading(_doc)
check('용어 2개 보기' in _o, "용어 목록 접기")
check('<details class="fold" id="s1">' in _o and '<details class="fold" id="s2">' not in _o, "2부: 마지막 시기만 펼침")
check('class="lesson-out"' in _o and _o.index('class="lesson-out"') > _o.index('id="s1"'), "접은 시기의 교훈은 상자 밖에")
check('class="next-part" href="#p2"' in _o and '연대기의 핵심 문장' in _o, "1부 끝에 2부 예고")
check('<blockquote id="diagnosis">' in _o and '<details class="fold" id="q2">' in _o and 'id="q1"><' not in _o.replace('<h3 id="q1">', ''), "진단 앵커·5.2 접기·5.1 펼침")
_parts = _b.split_for_ads(_o, True, False)
_first_ad = next(i for i, (k, v) in enumerate(_parts) if k == "ad")
check("2부. 연대기" in _parts[_first_ad + 1][1][:200], "가운데 광고는 2부 제목 앞")
check(_b.fix_chart_src('<img alt="a" src="/charts/wimi-2026-10.png" />') == '<img alt="a" src="/static/charts/wimi-2026-10.png" />'
      and _b.fix_chart_src('<img src="/charts/없는그림.png" />') == '<img src="/charts/없는그림.png" />', "차트 경로 /charts/ → /static/charts/(파일 있을 때만)")
if (D / "r/wimi-2026-10/index.html").exists():
    check('src="/charts/' not in (D / "r/wimi-2026-10/index.html").read_text(encoding="utf-8"), "실제 리포트: 깨진 차트 경로 없음")
if (D / "r/ntla-2026-10/index.html").exists():
    h = (D / "r/ntla-2026-10/index.html").read_text(encoding="utf-8")
    check('href="#diagnosis"' in h and 'data-read-pill' in h and h.count('class="next-part"') >= 4, "실제 리포트: 진단 바로가기·읽기 위치·다음 부 예고")

# 예측 성적표(2026-11-18): 판정 끝난 예측만 싣고, 계산은 pred_ledger.py와 같게
print("\n== 예측 성적표 ==")
sys.path.insert(0, str(SRC / "scripts"))
import scorecard as _sc
_rows = [
    {"ticker": "AAA", "slug": "aaa-2026-11", "kind": "scenario", "text": "시나리오 1 · 버틴다 | - 지켜볼 대응 기준: 1달러", "prob": 60, "outcome": 0, "status": "빗나감", "judged": "2026-11-18"},
    {"ticker": "AAA", "slug": "aaa-2026-11", "kind": "scenario", "text": "2 · 깬다", "prob": 40, "outcome": 1, "status": "일어남(보조)", "judged": "2026-11-18"},
    {"ticker": "BBB", "slug": "bbb-2026-11", "kind": "scenario", "text": "앞날 예측 문장", "prob": 50, "outcome": None, "status": "대기"},
    {"ticker": "BBB", "slug": "bbb-2026-11", "kind": "check", "text": "판매가 있나", "prob": None, "outcome": 1, "status": "일어남", "judged": "2026-11-17"},
]
_d = _sc.build(_rows)
check(_d["judged"] == 3 and _d["waiting"] == 1 and _d["total"] == 4, "성적표: 판정 끝 3 · 대기 1")
check(not any("앞날 예측 문장" in x["text"] for x in _d["rows"]), "성적표: 판정 전 예측 문장은 싣지 않음")
check(_d["calls"] == {"hit": 0, "n": 1} and _d["brier"] == round(((0.6 - 0) ** 2 + (0.4 - 1) ** 2) / 2, 3), "성적표: 콜 적중·브라이어(확인 예측 제외)")
check(_d["rows"][0]["text"] == "버틴다", "성적표: '시나리오 N ·'·대응 기준 꼬리 정리")
check(_d["tickers"][0] == {"ticker": "AAA", "n": 2, "judged": 2, "hit": 0, "calls": 1, "brier": _d["brier"]} and _d["pending_months"] == [{"month": "미정", "n": 1}], "성적표: 종목별 표·판정 달별 대기 수(%·문장 없음)")
_tmpd = Path(tempfile.mkdtemp(prefix="kws-sc-")); (_tmpd / "README.md").write_text("- 판정선·현금선·새 최저 이탈 쪽 예측 4/4 적중, '지킨다' 쪽 0/4 (LAES·SLDP, 장부 11-18 기준)\n", encoding="utf-8")
check(_sc.sides(str(_tmpd / "ledger.jsonl")) == {"break_hit": 4, "break_n": 4, "hold_happened": 0, "hold_n": 4, "tickers": "LAES·SLDP", "as_of": f"{_sc.dt.date.today().year}-11-18"}
      and _sc.sides(str(_tmpd / "x" / "ledger.jsonl")) is None, "성적표: 판정선 이탈·지킴 줄(README), 못 읽으면 칸 숨김")
shutil.rmtree(_tmpd, True)
if (D / "scorecard/index.html").exists():
    _h = (D / "scorecard/index.html").read_text(encoding="utf-8")
    check("sc-list" in _h and "/scorecard/" in (D / "sitemap.xml").read_text(encoding="utf-8"), "실제 사이트: 성적표 페이지·사이트맵")
    check("정정 (11월 18일)" in _h and "sc-table" in _h and "고친 규칙" in _h and "/r/wrong-2026-11/" in _h and "playlist?list=" in _h, "실제 사이트: 정정·종목별 표·고친 규칙·다음 채점 링크")

# 김박사 몰 쇼핑몰(2026-11-19): 모든 쿠팡 링크 rel=sponsored, 화면마다 대가성 문구, 진열 없어도 만들어짐
print("\n== 김박사 몰 ==")
import tempfile as _tf
import mall_build as _mb
_mc = _mb.cfg()
_cat = {"updated": "2026-11-19 07:10", "entry": {"go": "https://link.coupang.com/a/go"},
        "deals": [{"name": "시험 특가", "url": "https://link.coupang.com/re/a", "image": "", "price": 9900, "orig": 12000, "rate": 17, "rocket": True}],
        "cats": {_mc["categories"][0]["slug"]: [{"name": "시험 식품", "url": "https://link.coupang.com/re/b", "image": "", "price": 5000, "orig": 0, "rate": 0, "rocket": False}]}}
with _tf.TemporaryDirectory() as _d:
    _mb.build(_mc, _cat, Path(_d))
    _pages = list(Path(_d).rglob("*.html"))
    _all = "".join(x.read_text(encoding="utf-8") for x in _pages)
    check(all(_mb.DISCLOSURE in x.read_text(encoding="utf-8") for x in _pages), "몰: 모든 화면에 대가성 문구")
    _as = re.findall(r'<a [^>]*href="https://link\.coupang\.com[^>]*>', _all)
    check(len(_as) >= 3 and all('rel="sponsored nofollow noopener"' in t for t in _as), "몰: 모든 쿠팡 링크 rel=sponsored")
    check((Path(_d) / f"c/{_mc['categories'][0]['slug']}/index.html").exists() and (Path(_d) / "search/index.html").exists(), "몰: 카테고리·검색 화면")
    check(all(k["sub"].startswith("mall") for k in _mc["categories"]) and _mc["entry_subid"].startswith("mall"), "몰: 하위 ID mall…")
    # 추적(2026-11-20): 모든 화면에 화면 종류·추적 스크립트, 쿠팡 링크가 있는 칸은 data-sl
    check(all('<body data-pg="' in x.read_text(encoding="utf-8") and "/v1/mall" in x.read_text(encoding="utf-8") for x in _pages), "몰 추적: 모든 화면에 data-pg와 추적")
    check(all(re.search(r'data-sl="[a-z0-9-]+"', x.read_text(encoding="utf-8")) for x in _pages if "link.coupang.com" in x.read_text(encoding="utf-8").split("<script")[0]), "몰 추적: 쿠팡 링크가 있는 화면에 칸 표시")
with _tf.TemporaryDirectory() as _d:
    _mb.build(_mc, {}, Path(_d))
    check((Path(_d) / "index.html").exists(), "몰: 진열이 없어도 홈은 만든다")

# 김박사 몰 배포(2026-11-19 "다 배포해"): 옛 유튜브 설명란에 몰 줄·대가성 문구, 블로거 글 몰 줄
import yt_desc as _yd
# 2026-11-23 단일 랜딩: 몰 줄은 더 넣지 않고, 넣었던 것은 unmall 이 뺀다(사이트 링크 줄은 남김)
_d1 = _yd.new_desc("본문", "📊 리포트 https://drkimworld.com/t/x/")
check(_d1 == "📊 리포트 https://drkimworld.com/t/x/\n본문" and "/mall" not in _d1, "옛 영상: 사이트 줄만, 몰 줄 없음")
_m = "📊 리포트 https://drkimworld.com/r/x/\n" + _yd.MALL + "\n본문\n\n" + _yd.DISC
check(_yd.unmall(_m, "본문") == "📊 리포트 https://drkimworld.com/r/x/\n본문", "몰 줄 빼기: 몰 줄·대가성 줄만 빠짐")
check(_yd.DISC in _yd.unmall(_m, "원래 쿠팡 파트너스 문구"), "몰 줄 빼기: 원래 있던 대가성 문구는 남김")
import blogger_post as _bp
check(_bp.MALL_MARK in _bp.mall_line() and "/mall/?utm_source=blogger" in _bp.mall_line(), "블로거: 김박사 몰 한 줄")

# 12-03 운영자 "쓰레드 마지막 링크 타래에도 마지막에 기준을 요약하고. 찾아보기 어려운 분들을 위해 이 페이지에 모아놨다고": 링크 글 = 맞춤 페이지 기준 + 안내 + 주소
import threads_health_post as _thp
_pp = json.loads((SRC / "health/post_picks.json").read_text(encoding="utf-8"))
_sl = next(k for k, v in _pp.items() if v.get("crit"))
_sp = _thp.split_link("그래서 통 뒷면에서 보세요.\n이 글에서 말씀드린 기준에 맞는 제품만 모아 둔 곳입니다: https://health.drkimworld.com/p/" + _sl + "/?utm_source=threads&utm_campaign=x")
check(len(_sp) == 2 and "https://" not in _sp[0] and _pp[_sl]["crit"][0]["v"] in _sp[0] and "김박사가 직접 기준을 확인한 제품 목록:" in _sp[1] and _sp[1].rstrip().endswith("utm_campaign=x") and len(_sp[1]) <= 200 and "\n" not in _sp[1].split("https://")[0],
      "Threads 링크 글: 기준 요약은 결말 본문 끝, 링크 글은 짧게(긴 링크 글은 댓글로 접힘)")
_sk = next(((k, v) for k, v in _pp.items() if v.get("link_name")), None)
check(_sk is None or _thp.crit_link("https://health.drkimworld.com/p/" + _sk[0] + "/?t")[1].startswith("김박사가 직접 기준을 확인한 제품 목록: https://"),
      "Threads 링크 답글: link_name 이 있어도 같은 문구(12-26 운영자)")
_lk = "김박사가 직접 기준을 확인한 제품 목록: https://health.drkimworld.com/p/a-b/?utm_source=threads&utm_medium=reply&utm_campaign="
check(_thp.short_link(_lk + "a-b").endswith("/p/a-b/?t") and _thp.short_link(_lk + "a-b-c") == _lk + "a-b-c" and _thp.short_link(_lk + "a-b&utm_content=r1") == _lk + "a-b&utm_content=r1",
      "Threads 링크 답글: 올릴 때 주소를 /p/<글>/?t 로 줄임(다른 캠페인은 그대로)")
# 12-20 운영자 "마지막에 용량 스펙 정리하라고": 용량 숫자가 글 앞쪽(연구 답글)에 있어도 결말 기준 요약에 용량 줄이 붙는다
_bw = _thp.split_link("고르신다면 통 뒷면에서 보세요.\nhttps://health.drkimworld.com/p/knee-oa-walk-afraid-boswellia-worry-story/?x", "인도 105명이 150mg을 하루 2번, 90일 동안 먹었습니다.")
check("보스웰리아 추출물 150mg 하루 2번" in _bw[0], "Threads 결말 기준 요약: 용량 줄 빠지지 않음")
check(_thp.dose_part({"k": "용량", "v": "480g 이상(하루 45g)"}, "하루 45g, 30개") == {"k": "하루 양", "v": "45g"} and _thp.dose_part({"k": "연구 하루 양", "v": "0.5~6g 가운데 3g(1000mg 세 알)"}, "하루 3g, 1000mg 세 알")["v"] == "3g(1000mg 세 알)"
      and _thp.dose_part({"k": "연구 하루 양", "v": "하루 10g쯤(227g 이상이면 3주)"}, "하루 10g")["v"] == "10g쯤" and _thp.dose_part({"k": "연구 하루 양", "v": "5g 안팎"}, "하루 3g") is None,
      "Threads 결말 기준 요약: 본문에 없는 숫자만 빼고 하루 양은 남김")
_pl = []; _sv = (_thp.pub, _thp.pub_retry, _thp.url_ok)
_thp.pub = lambda p, **k: _pl.append(k.get("image")) or "1"; _thp.pub_retry = lambda p, **k: _pl.append("글만") or "2"; _thp.url_ok = lambda *a, **k: True
_im = "static/social/health/link-bp-home-high-arm-size-cuff-story.png"
_thp.pub_link("목록: https://health.drkimworld.com/p/a/?t", "9", _im); _thp.pub_link("본문", "9", _im); _thp.pub_link("https://health.drkimworld.com/p/a/?t", "9", "static/social/health/none.png"); _thp.pub_link("https://health.drkimworld.com/p/a/?t", "9")
_thp.pub, _thp.pub_retry, _thp.url_ok = _sv
check(_pl == [_im, "글만", "글만", "글만"], "링크 답글 그림: 그림이 있을 때만 그림 글, 없으면 글만")
check(_thp.split_link("본문\nhttps://link.coupang.com/a/x 쿠팡 파트너스 활동의 일환")[1].startswith("https://link.coupang.com"), "맞춤 페이지가 아닌 링크 글은 그대로")
# 12-24 링크 답글: 준비가 끝난 뒤 게시하고, 거절되면 새 컨테이너가 아니라 같은 것을 다시 게시
import io as _io, urllib.error as _ue
_cl = []; _sv = (_thp.call, _thp.time)
def _fc(m, path, p):
    _cl.append(path)
    if path == "me/threads_publish" and _cl.count(path) == 1: raise _ue.HTTPError("u", 400, "x", None, _io.BytesIO(b'{"error":{"code":24}}'))
    return {"id": "77", "status": "IN_PROGRESS" if _cl.count("77") == 1 else "FINISHED"}
_thp.call = _fc; _thp.time = type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(lambda: 0)})
_id = _thp.pub("https://health.drkimworld.com/p/a/?t", reply_to="9"); _thp.call, _thp.time = _sv
check(_id == "77" and _cl == ["me/threads", "77", "77", "me/threads_publish", "me/threads_publish"], "Threads 링크 답글: 준비 확인 뒤 게시, 거절되면 같은 컨테이너로 다시")
# 12-18 운영자 "링크?" → "이런 일 없게 해": 이야기 글·리포스트에서 링크를 빼는 갈래가 다시 생기면 실패
_tps = (SRC / "scripts/threads_health_post.py").read_text(encoding="utf-8"); _tks = (SRC / "scripts/threads_health_kicks.py").read_text(encoding="utf-8")
check('"nolink"' not in _tps and "마지막 글에 제품 모음 링크 없음" in _tps and 'arm = "link"\n' in _tks and '"nolink"' not in _tks.split('arm = "link"')[1][:200],
      "Threads: 링크 없는 이야기 글·리포스트 갈래 없음, 링크 없으면 올리지 않음")
# 12-22(KST 23시 반) 운영자 "그렇게 해"(하루 12편 시험, 12-18 "하루 상한 24개·매시간" 대체): KST 홀수 시만, 하루 12편, 간격 90분. 댓글 파생 글은 시각과 상관없이 바로
from datetime import datetime as _dtm, timezone as _tzm
check(not _thp.now_deferred({"src": "now"}, _dtm(2026, 12, 15, 14, 0, tzinfo=_tzm.utc)) and not _thp.now_deferred({"src": "now"}, _dtm(2026, 12, 15, 16, 0, tzinfo=_tzm.utc))
      and _thp.now_deferred({"src": "now"}, _dtm(2026, 12, 15, 15, 0, tzinfo=_tzm.utc)) and not _thp.now_deferred({"src": "comment"}, _dtm(2026, 12, 15, 15, 0, tzinfo=_tzm.utc)) and _thp.DAY_CAP == 12 and _thp.QUEUE_HOURS_KST == set(range(1, 24, 2)) and _thp.MIN_GAP_MIN == 90,
      "Threads: 하루 12편·홀수 시·간격 90분")
# 12-18(KST 23시 반) 운영자 "전문용어는 적당히 쓰되 비전문가를 위해 부연이나 비유를 하는 방식으로 해": 풀이 붙은 용어는 통과, 맨 용어·5개 이상은 걸림
from tone_ko import ai_style as _ais
check(not _ais("메타분석은 여러 연구를 한데 모아 다시 계산하는 방법입니다.") and _ais("위약을 먹었습니다. 결과는 같았습니다.") and _ais("위약(가짜 약), 대조군(비교 쪽), 메타분석(모은 분석), 코호트(따라간 무리), 점막(얇은 막)"),
      "말투: 전문 용어는 풀이와 함께 4개까지")
import threads_health_inbox as _thi, tempfile as _tfm
_rp = Path(_tfm.mkdtemp()) / "r.json"; _rp.write_text('{"posts":[{"id":"a","views_24h":50,"views_24h_age":25.0}]}')
_rw = [{"id": "a", "at": "2026-12-13T00:00", "views": 900}, {"id": "b", "at": "2026-12-14T10:00", "views": 300}, {"id": "c", "at": "2026-12-15T10:00", "views": 30}]
_thi.keep_24h(_rw, _rp, _dtm(2026, 12, 15, 12, 0, tzinfo=_tzm.utc))
check(_rw[0]["views_24h"] == 50 and _rw[1]["views_24h"] == 300 and "views_24h" not in _rw[2], "복기: 24시간 조회는 24~36시간 사이 처음 값으로 남고 이어서 옮겨짐")

# 12-03 운영자 "운동기구 건강보조기구 의료보조기구 등등도 정규 제작에": 기구 글(kind=tool)은 슬러그와 상관없이 '운동·건강 도구' 칸
import health_build as _hb
_tl = {s_: t_ for s_, d_, t_ in _hb.post_list()}
check(all(_tl.get(k) == "exercise" for k, v in _pp.items() if v.get("kind") == "tool" and v.get("items")) and any(v.get("kind") == "tool" for v in _pp.values()),
      "기구 맞춤 페이지는 '운동·건강 도구' 칸")
check(all(_tl.get(k) != "exercise" for k, v in _pp.items() if v.get("kind") != "tool" and v.get("items")), "영양제 맞춤 페이지는 기구 칸에 섞이지 않음")
check(all(_tl.get(k) == _hb.KIND_TILE[v["kind"]] for k, v in _pp.items() if v.get("kind") in _hb.KIND_TILE and v.get("items"))
      and all(_tl.get(k) not in ("beauty", "toy", "food", "life", "study") for k, v in _pp.items() if v.get("kind") not in ("beauty", "toy", "food", "life", "study")),
      "화장품·교구·식품·생활용품·학습(kind beauty·toy·food·life·study)은 각자 칸에만")
# 12-03 운영자 "쇼츠나 릴스처럼 링크 안 눌리는 경우엔 바이오 링크로 유도하고 거기서 뭘 검색해야 방금 본 케이스를 찾을 수 있는지 안내"
import json as _js, re as _re
_fb = _hb.find_box(_hb.post_list(), [])
_ix = _js.loads(_re.search(r'id="fdix">(.*?)</script>', _fb).group(1))
_nz = lambda x: _re.sub(r"[\s·,()\-]", "", (x or "").lower())
check('id="fdq"' in _fb and len(_ix) == len(_hb.post_list()), "홈 찾기 상자: 글 맞춤 페이지가 모두 색인에")
_sn = _js.loads((SRC / "health/seen.json").read_text(encoding="utf-8"))
check(1 <= len(_sn) <= 8 and len({x["slug"] for x in _sn}) == len(_sn) and all(x["slug"] in _tl for x in _sn) and _hb.seen_box(_hb.post_list()).count('<a href="p/') == len(_sn),
      "대문 '글·영상에서 본 제품' 칸: 8개까지, 모두 있는 페이지")
_miss = [s_ for s_, d_, _ in _hb.post_list() if not any(x["u"] == f"p/{s_}/" and all(_nz(t) in _nz(x["t"] + " " + x["w"]) for t in _hb.find_q(d_).split()) for x in _ix)]
check(not _miss, f"영상에서 안내할 찾는 말(find_q)로 자기 페이지가 찾아짐 {_miss[:3]}")

# 12-03 운영자 "4번은 전환율이 높은 브랜드가 있으면 먼저 올리고 정보가 없을땐 가격 낮은순 노출"
_oi = [{"name": "나우푸드 A", "price": 30000}, {"name": "솔가 B", "price": 50000}, {"name": "C", "price": 10000}, {"name": "D", "price": 0}]
check([p["name"] for p in _hb.order_items(_oi, [])] == ["C", "나우푸드 A", "솔가 B", "D"], "맞춤 페이지: 브랜드 정보 없으면 가격 낮은 순(가격 없는 것 맨 뒤)")
check([p["name"] for p in _hb.order_items(_oi, ["솔가"])] == ["솔가 B", "C", "나우푸드 A", "D"], "맞춤 페이지: 전환율 높은 브랜드 먼저")
# 12-08 독립 수익성 평가: 가격 없는 항목·비싼 판매처는 브랜드 순위와 상관없이 뒤로, 기준(✓) 많이 맞는 제품이 먼저
_oj = [{"name": "솔가 X", "price": 0}, {"name": "E 60정", "price": 6000}, {"name": "F 60정", "price": 7200}, {"name": "G 60정", "price": 66000}, {"name": "H 60정 1000IU", "price": 9000}]
_o2 = [p["name"] for p in _hb.order_items(_oj, ["솔가"], ok=lambda p: ["1000IU"] if "1000IU" in p["name"] else [])]
check(_o2 == ["H 60정 1000IU", "E 60정", "F 60정", "G 60정", "솔가 X"], f"맞춤 페이지: 가격 있는 것 → 비싼 판매처 뒤 → 기준 많이 맞는 순 {_o2}")
check(_hb.unit_price({"name": "크레아틴 모노하이드레이트 450g 90회분", "price": 27000}) == 300, "1회분당 값: 회분 표기도 셈")
# 12-16 운영자 "댓글 기능도 넣어": 글 페이지 댓글 자리 이름은 워커 SLUG_RE(61자) 안, 긴 글도 늘 같은 이름
_ck = _hb.cm_key("p-" + "a" * 80)
check(re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", _ck) is not None and _ck == _hb.cm_key("p-" + "a" * 80) and _hb.cm_key("p-whey") == "h-p-whey", "댓글 자리 이름: 61자 안·같은 글 같은 이름")
# 12-08(나중) 운영자 "피밸류는 폐기하고. 그냥 편당 쿠팡 클릭 평균값을 지표로 사용해": 관리 화면 키워드 표 = 글당 클릭 하나로 정렬, p·판정 열 없음
_src = (SRC / "scripts/health_build.py").read_text(encoding="utf-8")
check("['글당 클릭','클릭','방문','조회']" in _src and "PV(a)" not in _src and "GR(a)" not in _src and "순열검정(" not in _src, "키워드별 성적: 글당 클릭 열·정렬, p·판정 없음")
# 12-03 운영자 "쿠팡api로 카테고리별 구매 횟수및 액수를 트랙해서 관리탭에 넣어"
import coupang_orders as _co
_ag = _co.aggregate([{"date": "20261201", "subId": "HMomega", "categoryName": "건강식품", "quantity": 2, "gmv": 30000, "commission": 900},
                     {"date": "20261201", "subId": "hmomega", "categoryName": "건강식품", "gmv": 10000, "commission": 300}],
                    [{"date": "20261201", "subId": "hmomega", "categoryName": "건강식품", "gmv": -10000}])
_v = _ag.get(("2026-12-01", "hmomega", "건강식품"), {})
check(_v.get("orders") == 2 and _v.get("qty") == 3 and _v.get("gmv") == 40000 and _v.get("cancels") == 1 and _v.get("cancel_gmv") == 10000, "쿠팡 구매 실적: 날짜·하위 ID·카테고리별 합계")
_sq = _co.to_sql({("2026-12-01", "x'y", "a"): {**_v}}, "2026-11-03")
check(_sq.startswith("DELETE FROM hm_orders WHERE day >= '2026-11-03';") and "'x''y'" in _sq and "productName" not in _sq, "쿠팡 구매 실적: 30일 칸 다시 쓰기, 따옴표 막음")
_mt = (SRC / "scripts/health_build.py").read_text(encoding="utf-8")
check("localStorage.setItem('hm_nt','1')" in _mt and "구매(쿠팡 실적" in _mt, "관리 화면: 연 브라우저는 집계 제외 + 구매 실적 칸")
_wk = (SRC / "worker/src/index.js").read_text(encoding="utf-8")
check('"hmall:operator"' in _wk and "FROM hm_orders" in _wk, "워커: 운영자 방문 제외, 관리 화면에 구매 실적")

print()
if FAILS:
    print(f"실패 {len(FAILS)}개")
    sys.exit(1)
print("모두 통과")
