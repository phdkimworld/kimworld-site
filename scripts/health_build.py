#!/usr/bin/env python3
"""김박사 건강몰 — 영양제 성분 가이드 + 쿠팡 검색 결과 정적 사이트(운영자 지시 2026-11-19 ET, 설정 health/health.yaml).

1) 받기(--fetch): 쿠팡 파트너스 API — 헬스/건강식품 베스트(bestcategories/1024, 하위 ID hmbest) 1회 +
   성분 검색(search) searches_per_run 회(가장 오래된 성분부터, 하위 ID hm<코드>). 결과는 health/catalog.json(공개 — 이름·가격은 어차피 공개).
   실패한 칸은 지난 값을 그대로 둔다. 상품 이름에 질병·의약품 낱말(drop_words)이 있으면 진열하지 않는다.
2) 만들기(--build <출력 폴더>): 홈 · /guide/ · /guide/<slug>/ (성분 가이드 + 쿠팡 검색 결과) · /best/ (noindex) · /about/ ·
   sitemap.xml · robots.txt · 404. 검색 노출: canonical, 설명, OG, JSON-LD(WebSite·Article·BreadcrumbList·FAQPage 없음), 사이트맵 lastmod.
3) 검사(--check): 가이드 문구에 금지 낱말(banned)이 없는지, 출처·확인일이 있는지. 빌드도 같은 검사를 먼저 한다.
사용: python3 scripts/health_build.py --fetch --build dist-health
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import hashlib
import json
import os
import sys
import urllib.parse
import time
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import coupang_sync as cs  # noqa: E402
import mall_track  # noqa: E402

CFG = ROOT / "health" / "health.yaml"
CAT = ROOT / "health" / "catalog.json"
RES = ROOT / "health" / "research.json"  # 건강월드 리서치 스냅숏(scripts/health_research_sync.py)
BEST = "/v2/providers/affiliate_open_api/apis/openapi/products/bestcategories/"
DISCLOSURE = "김박사 건강몰은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
SITE = "https://drkimworld.com/?utm_source=health&utm_medium=web"
MALL = "https://mall.drkimworld.com/?utm_source=health"
YT = "https://www.youtube.com/channel/UCNh9LrCUc0nTPKLMWPhnviw"  # 김박사 건강월드(2026-11-24: 본 채널 @drkimworld 대신 건강 채널로)
KST = dt.timezone(dt.timedelta(hours=9))


def cfg(path: Path = CFG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_cat(path: Path = CAT) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


# ---------- 검사 ----------
def check(c: dict) -> list[str]:
    errs = []
    banned = c.get("banned") or []
    seen = set()
    for g in c.get("guides") or []:
        s = g.get("slug", "?")
        if s in seen:
            errs.append(f"{s}: slug 중복")
        seen.add(s)
        if not str(g.get("sub", "")).startswith("hm"):
            errs.append(f"{s}: 하위 ID는 hm 으로 시작해야 함")
        if not (g.get("keywords") or g.get("keyword")):
            errs.append(f"{s}: keywords 없음")
        for k in ("name", "match", "intro", "functions", "cautions", "choose", "sources", "verified"):
            if not g.get(k):
                errs.append(f"{s}: {k} 없음")
        text = " ".join([str(g.get("intro", ""))] + [f.get("text", "") + f.get("dose", "") for f in g.get("functions") or []]
                        + [str(x) for x in g.get("choose") or []])
        for w in banned:
            if w in text:
                errs.append(f"{s}: 금지 낱말 '{w}'")
        # 주의사항은 공식 문구에 '당뇨치료제' 같은 약 이름이 들어가므로 '치료'·'처방'만 빼고 검사
        ctext = " ".join(str(x) for x in g.get("cautions") or [])
        for w in banned:
            if w not in ("치료", "처방") and w in ctext:
                errs.append(f"{s}: 주의사항 금지 낱말 '{w}'")
        for src in g.get("sources") or []:
            if not str(src.get("url", "")).startswith("https://"):
                errs.append(f"{s}: 출처 주소는 https:// 만")
    # 시청자 프로필(2026-11-24): 코드 형식·가이드 존재·금지 낱말, profile_map 은 있는 코드만
    codes = set()
    gs = {g.get("slug") for g in c.get("guides") or []}
    for pr in c.get("profiles") or []:
        code = str(pr.get("code", ""))
        if not re.fullmatch(r"[a-z]{2,8}", code) or code in codes:
            errs.append(f"프로필 코드 '{code}': 영문 소문자 2~8자, 중복 금지")
        codes.add(code)
        for s in pr.get("guides") or []:
            if s not in gs:
                errs.append(f"프로필 {code}: 없는 가이드 {s}")
        text = " ".join([str(pr.get("name", "")), str(pr.get("food", ""))] + [str(x) for x in pr.get("steps") or []]
                        + [f'{m.get("who", "")} {m.get("pick", "")}' for m in pr.get("match") or []])
        if not pr.get("match"):
            errs.append(f"프로필 {code}: match(이런 분 → 이런 조건의 제품) 없음")
        for w in banned:
            if w in text:
                errs.append(f"프로필 {code}: 금지 낱말 '{w}'")
    for k, v in (c.get("profile_map") or {}).items():
        if v not in codes:
            errs.append(f"profile_map {k}: 없는 프로필 {v}")
    for k, v in (c.get("guide_profile") or {}).items():
        if k not in gs or v not in codes:
            errs.append(f"guide_profile {k}: 가이드·프로필 확인")
    return errs


def clean(items: list[dict], drop: list[str], match: list[str] | None = None) -> list[dict]:
    out, names = [], set()
    for p in items:
        n = p.get("name", "")
        if not n or n in names or any(w in n for w in drop):
            continue
        if match is not None and not any(m.lower() in n.lower() for m in match):
            continue
        names.add(n)
        out.append(p)
    return out


def junk(c: dict, items: list[dict]) -> list[dict]:
    """끼워팔기 낱말(bundle_words)·묶음 상한(bundle_max, 기본 80,000원)을 넘는 상품 빼기.
    2026-11-29 외부 점검(같은 상품 12박스·물티슈 끼워팔기·26만 원 1년치가 맨 앞) → 11-30 제미나이 점검: fetch 에서도 걸러 keep_items 자리를 안 차지하게."""
    spam = c.get("bundle_words") or ["물티슈", "증정", "쇼핑백", "사은품"]
    cap = int(c.get("bundle_max") or 80000)
    return [p for p in items if not any(w in p.get("name", "") for w in spam) and not (p.get("price") and p["price"] > cap)]


def dkey(name: str) -> str:
    """같은 상품 묶음 판단 열쇠 = 브랜드(첫 낱말) + 첫 함량 표기(1000IU·400mg 등).
    11-30 제미나이 점검: 앞 두 낱말은 '1+1'·'[국내배송]'에 걸려 다른 상품이 지워지고, '건기남의'·띄어쓰기 차이로 같은 상품이 남았다."""
    n = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", name)
    n = re.sub(r"\d+\s*\+\s*\d+", " ", n)
    words = re.sub(r"[^0-9A-Za-z가-힣]", " ", n).split()
    brand = re.sub(r"의$", "", words[0]).lower() if words else ""
    m = re.search(r"(\d[\d,.]*)\s*(mg|mcg|μg|iu|IU|억|g)\b", n)
    return brand + "|" + (m.group(1).replace(",", "") + m.group(2).lower() if m else "")


def dedupe(items: list[dict]) -> list[dict]:
    """같은 열쇠면 하나만: 둘 다 1알당 값이 있으면 낮은 쪽, 한쪽만 있으면 있는 쪽, 둘 다 없으면 총액 낮은 쪽. 순서는 원래대로."""
    def better(a, b):
        ua, ub = unit_price(a), unit_price(b)
        if ua and ub:
            return ua < ub
        if ua or ub:
            return bool(ua)
        return (a.get("price") or 1e12) < (b.get("price") or 1e12)
    best = {}
    for p in items:
        k = dkey(p.get("name", ""))
        if k not in best or better(p, best[k]):
            best[k] = p
    return [p for p in items if best.get(dkey(p.get("name", ""))) is p]


def gclean(c: dict, g: dict, items: list[dict]) -> list[dict]:
    """가이드 진열: 공통 금지어 + 그 가이드의 exclude(편에 안 맞는 상품 — 예: 오메가3의 임산부용·SDA·대량 묶음) + match,
    그리고 prefer 낱말이 든 상품을 앞으로(예: rTG·EPA·DHA 고함량). 2026-11-21 운영자 '제품도 신경써서 찾아놓고'."""
    # not_supplement(2026-11-24 운영자 "제품이 그 설명에 정확히 충족하는지 확실히"): 반려동물 간식·요거트·음료처럼 영양제가 아닌 상품은 모든 가이드에서 뺀다
    out = clean(items, (c.get("drop_words") or []) + (c.get("not_supplement") or []) + (g.get("exclude") or []), g.get("match") or [g["name"]])
    out = dedupe(junk(c, out))
    pref = [w.lower() for w in g.get("prefer") or []]
    if pref:
        out.sort(key=lambda p: -sum(w in p.get("name", "").lower() for w in pref))
    return out


# ---------- 받기 ----------
def get(path: str, q: dict, access: str, secret: str) -> dict:
    query = urllib.parse.urlencode(q)
    req = urllib.request.Request(f"{cs.DOMAIN}{path}?{query}", headers={
        "Authorization": cs.authorization("GET", path, query, access, secret, dt.datetime.now(dt.timezone.utc)),
        "Content-Type": "application/json;charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def pairs(c: dict) -> list[tuple[dict, str]]:
    return [(g, k) for g in c.get("guides") or [] for k in (g.get("keywords") or [g["keyword"]])]


def plan(c: dict, cat: dict) -> list[tuple[dict, str]]:
    """가장 오래 전에 받은(또는 한 번도 안 받은) (성분, 검색어)부터 searches_per_run 개. 같은 성분이 한 번에 두 번 걸리지 않게."""
    at = cat.get("at") or {}
    out, used = [], set()
    # HEALTH_ONLY="magnesium,vitamin-d": 진열이 빈 성분을 먼저 채울 때(손으로 실행할 때만)
    only = {x.strip() for x in os.environ.get("HEALTH_ONLY", "").split(",") if x.strip()}
    cand = sorted(pairs(c), key=lambda gk: at.get(f"{gk[0]['slug']}|{gk[1]}", ""))
    if only:  # 손 실행은 성분을 번갈아(한 성분에 몰리지 않게): 성분별 n번째 검색어끼리 묶어 차례로
        seen: dict = {}
        cand = sorted(cand, key=lambda gk: (seen.__setitem__(gk[0]["slug"], seen.get(gk[0]["slug"], -1) + 1) or seen[gk[0]["slug"]]))
    for g, k in cand:
        if only and g["slug"] not in only:
            continue
        if g["slug"] in used and not only:  # 손 실행(HEALTH_ONLY)은 빈 성분을 채우려고 같은 성분을 여러 검색어로(2026-11-24: 쿠팡 검색 API가 검색당 1개만 줌)
            continue
        out.append((g, k)); used.add(g["slug"])
        if len(out) >= int(os.environ.get("HEALTH_SEARCHES") or c.get("searches_per_run") or 2):
            break
    return out


def merge(new: list[dict], old: list[dict], today: str, keep: int, days: int) -> list[dict]:
    """새로 찾은 상품을 앞에, 예전 상품은 뒤에(이름 기준 중복 제거). days 일 동안 다시 안 잡힌 것은 뺀다."""
    cut = (dt.date.fromisoformat(today) - dt.timedelta(days=days)).isoformat()
    out, seen = [], set()
    for p in [{**x, "seen": today} for x in new] + [{**x, "seen": x.get("seen") or today} for x in old if (x.get("seen") or today) >= cut]:
        if p["name"] in seen:
            continue
        seen.add(p["name"]); out.append(p)
    return out[:keep]


def shorten(cat: dict, subs: dict, access: str, secret: str, maker=None, limit: int = 200, today: str = "") -> int:
    """2027-01-02 운영자 "나머지도 알아서 바꿔": 검색이 주는 긴 주소(/re/AFFSDP)는 눌러도 쿠팡 집계에 거의 안 잡혀 단축 링크(/a/)로 바꾼다.
    한 번 만든 것은 cat["short"] 에 남겨 다시 쓴다. 같은 묶음에서 다른 상품은 됐는데 못 만든 상품은
    판매가 끝난 것으로 보고, 오늘(today) 검색에 잡힌 것이 아니면 진열에서 뺀다."""
    if maker is None:
        from yt_shop import deeplink as maker
    old, use, todo = cat.get("short") or {}, {}, {}
    for slug, items in (cat.get("products") or {}).items():
        for p in items:
            q = dict(re.findall(r"[?&](pageKey|itemId|vendorItemId)=(\d+)", p.get("url") or ""))
            if "/re/" in (p.get("url") or "") and q.get("pageKey"):
                rest = "&".join(f"{k}={q[k]}" for k in ("itemId", "vendorItemId") if k in q)
                u = f"https://www.coupang.com/vp/products/{q['pageKey']}" + ("?" + rest if rest else "")
                todo.setdefault(slug, {}).setdefault(u, []).append(p)
            elif p.get("url") in old.values():
                use.update({k: v for k, v in old.items() if v == p["url"]})
    n = asked = 0
    good = next((k.split("|", 1)[1] for k in reversed(list(old))), "")  # 전에 됐던 상품 하나를 묶음마다 같이 보내, 전부 실패해도 '쿠팡 오류'와 '판매 끝'을 가른다
    for slug, d in todo.items():
        need = [u for u in d if f"{slug}|{u}" not in old]
        got = {u: old[f"{slug}|{u}"] for u in d if f"{slug}|{u}" in old}
        for i in range(0, len(need), 9):
            if asked >= limit:
                break
            asked += 9
            try:
                part = need[i:i + 9]
                r = maker(part + ([good] if good and good not in part else []), subs.get(slug) or "hmguide", access, secret)
                got.update(r)
                if r and today:
                    gone = {id(p) for u in part if u not in r for p in d[u] if p.get("seen") != today}
                    cat["products"][slug] = [p for p in cat["products"][slug] if id(p) not in gone]
            except Exception as e:
                print(f"::warning title=김박사 건강몰::단축 링크 실패 {type(e).__name__}")
            time.sleep(0 if maker.__module__ != "yt_shop" else 2)
        for u, s in got.items():
            if u in d and str(s).startswith("https://link.coupang.com/a/"):
                use[f"{slug}|{u}"] = s
                for p in d[u]:
                    p["url"] = s; n += 1
    cat["short"] = use
    return n


def fetch(c: dict, searcher=None, getter=get) -> dict:
    access, secret = os.environ.get("COUPANG_ACCESS_KEY", "").strip(), os.environ.get("COUPANG_SECRET_KEY", "").strip()
    cat = load_cat()
    if not (access and secret):
        print("::notice title=김박사 건강몰::쿠팡 키 없음 — 저장된 진열로 만든다")
        return cat
    drop = c.get("drop_words") or []
    ok = 0
    try:
        items, _ = cs.parse_deals(getter(BEST + str(c["best_category"]), {"limit": 50, "subId": c["best_subid"], "imageSize": "230x230"}, access, secret))
        allm = [m for g in c.get("guides") or [] for m in g.get("match") or []]
        items = clean(items, drop, allm)
        cat["best"] = items  # 성분과 무관한 베스트는 비운다(빈 목록이면 화면에서 빠짐)
        ok += bool(items)
    except Exception as e:
        print(f"::warning title=김박사 건강몰::베스트 실패 {type(e).__name__}")
    prods, at = cat.setdefault("products", {}), cat.setdefault("at", {})
    now = dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    today = now[:10]
    for g, kw in plan(c, cat):
        key = f"{g['slug']}|{kw}"
        at[key] = now  # 실패해도 다음 차례로 넘어가도록 시도 시각은 남긴다
        try:
            if searcher is None:
                js = getter(cs.SEARCH_PATH, {"keyword": kw, "limit": int(c.get("per_search") or 10), "subId": g["sub"]}, access, secret)
                raw = cs.parse(js)
                if not raw:
                    print(f"::warning title=김박사 건강몰::{kw} 검색 0개 rCode={js.get('rCode')} {str(js.get('rMessage') or '')[:80]}")
            else:
                raw = searcher(kw, g["sub"], int(c.get("per_search") or 10), access, secret)
            items = junk(c, clean(raw, drop + (c.get("not_supplement") or []) + (g.get("exclude") or []), g.get("match") or [g["name"]]))
            prods[g["slug"]] = merge(items, prods.get(g["slug"]) or [], today, int(c.get("keep_items") or 24), int(c.get("keep_days") or 14))
            ok += bool(items)
            print(f"{kw}: 받은 {len(raw)} · 관련 {len(items)} · 쌓인 {len(prods[g['slug']])}")
            if raw and not items:  # 관련 0이면 무엇이 왔는지 앞 3개 이름(공개 정보)만 — 2026-11-21 진열이 안 느는 원인 확인용
                print("   받은 예: " + " | ".join(str(p.get("name", ""))[:40] for p in raw[:3]))
        except Exception as e:
            print(f"::warning title=김박사 건강몰::{kw} 검색 실패 {type(e).__name__} {str(e)[:80]}")
    if ok:
        cat["updated"] = now
    if searcher is None and getter is get:
        print(f"단축 링크로 바꿈 {shorten(cat, {g['slug']: g['sub'] for g in c.get('guides') or []}, access, secret, today=today)}개")
    CAT.parent.mkdir(parents=True, exist_ok=True)
    CAT.write_text(json.dumps(cat, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"::notice title=김박사 건강몰::받은 칸 {ok} · 베스트 {len(cat.get('best') or [])} · 성분 {len(prods)}/{len(c.get('guides') or [])}")
    return cat


# ---------- 화면 ----------
CSS = """
:root{--bg:#f6f8f6;--card:#fff;--ink:#14231c;--muted:#5f6b66;--line:#dfe6e1;--accent:#2f9e6b;--accent-ink:#fff;--soft:#e8f4ee;--red:#c8442f}
/* 밝은 화면 고정: 휴대폰 다크 모드에서 크림 상자 위 밝은 글씨가 안 보이던 문제(2026-11-26) */
:root{color-scheme:light}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.65 -apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
a{color:inherit}.wrap{max-width:1080px;margin:0 auto;padding:0 16px}
header{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:5}
.top{display:flex;align-items:center;gap:12px;padding:10px 0}.logo{font-weight:800;font-size:19px;text-decoration:none;white-space:nowrap}.logo span{color:var(--accent)}
.tag{color:var(--muted);font-size:13px;display:none}@media(min-width:720px){.tag{display:inline}}
nav.gn{display:flex;gap:6px;overflow-x:auto;padding:0 0 10px;scrollbar-width:none}nav.gn::-webkit-scrollbar{display:none}
nav.gn a{flex:none;padding:5px 12px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:13px;background:var(--bg)}nav.gn a.on{background:var(--accent);color:var(--accent-ink);border-color:var(--accent);font-weight:700}
.disc{font-size:12px;color:var(--muted);padding:8px 0;margin:0}
.hero{margin:14px 0 6px;padding:22px 18px;border-radius:16px;background:var(--soft)}.hero h1{margin:0 0 6px;font-size:23px;line-height:1.35}.hero p{margin:0;color:var(--muted);font-size:14px}
h1.t{font-size:24px;line-height:1.35;margin:18px 0 6px}.lead{color:var(--muted);margin:0 0 14px}
h2{font-size:19px;margin:28px 0 10px}h2 small{font-size:12px;color:var(--muted);font-weight:400;margin-left:6px}
.gl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}@media(min-width:720px){.gl{grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px}}
.gc{display:block;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;text-decoration:none}.gc b{font-size:16px}.gc small{display:block;color:var(--muted);font-size:12px;margin-top:2px}.gc p{margin:6px 0 0;font-size:12px;line-height:1.45;color:var(--muted);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}@media(min-width:720px){.gc p{font-size:13px}}
table.fn{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;font-size:14px}
table.fn th,table.fn td{padding:10px 12px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}table.fn th{background:var(--soft);font-size:13px}
ul.ck{padding-left:20px}ul.ck li{margin:4px 0}.box{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 16px}
.note{font-size:13px;color:var(--muted)}.src{font-size:13px}.src li{margin:2px 0}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}@media(min-width:640px){.grid{grid-template-columns:repeat(3,1fr)}}@media(min-width:900px){.grid{grid-template-columns:repeat(5,1fr)}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden;display:flex;flex-direction:column;text-decoration:none}
.card .im{aspect-ratio:1;background:#fff;display:flex;align-items:center;justify-content:center}.card img{width:100%;height:100%;object-fit:contain}
.tgs{display:flex;gap:4px;flex-wrap:wrap}.tg{font-size:11px;padding:1px 6px;border-radius:6px;background:#E8F1FF;color:#1D4ED8}.tg.lo{background:#FFF3B0;color:#7A5B00}.per{font-size:12px;color:var(--muted)}
.stick{display:none}@media(max-width:640px){.stick{display:block;position:fixed;left:12px;right:12px;bottom:12px;z-index:9;text-align:center;padding:12px;border-radius:12px;background:var(--accent);color:#fff;font-weight:700;text-decoration:none;box-shadow:0 6px 18px rgba(0,0,0,.25)}}
.btn.jump{display:inline-block;margin:4px 0 8px}
.card .b{padding:9px 10px 11px;display:flex;flex-direction:column;gap:4px;flex:1}.card .n{font-size:13px;line-height:1.35;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:2.7em}
.pr{font-weight:800;font-size:15px}.go{margin-top:auto;font-size:14px;font-weight:800;color:var(--ink);border:1px solid var(--ink);border-radius:2px;padding:7px 4px;text-align:center}
.ad{font-size:11px;font-weight:700;color:var(--muted);border:1px solid var(--line);border-radius:4px;padding:0 5px;margin-left:6px;vertical-align:middle;display:inline-block;white-space:nowrap}
.fnl{margin:22px 0;padding:16px;border-radius:14px;border:2px solid var(--accent);background:var(--card)}.fnl h3{margin:0 0 4px;font-size:17px}.fnl p{margin:0 0 10px;color:var(--muted);font-size:14px}
.btn{display:inline-block;padding:10px 18px;border-radius:999px;background:var(--accent);color:var(--accent-ink);font-weight:800;text-decoration:none}
.kicker{margin:0 0 6px;font-size:12px;font-weight:700;letter-spacing:.08em;color:var(--accent)}.hero .btn{margin-top:14px}
@media(min-width:720px){.hero{padding:38px 34px}.hero h1{font-size:32px}}
nav.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 4px}nav.chips a{padding:5px 12px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:13px;background:var(--card)}
.row h2{display:flex;align-items:baseline;gap:6px;font-size:17px}.row h2 a.more{margin-left:auto;font-size:13px;font-weight:400;color:var(--muted);text-decoration:none}
h2.sec{margin-top:40px;padding-top:18px;border-top:1px solid var(--line)}.row{scroll-margin-top:110px}
.crumb{font-size:12px;color:var(--muted);margin:12px 0 0}.crumb a{text-decoration:none}
footer{margin-top:40px;padding:22px 0 40px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}footer a{color:var(--ink)}
.empty{color:var(--muted);padding:20px 0}
.adbox{margin:22px 0;min-height:1px;text-align:center}
/* ── 건강몰 디자인 v2(운영자 2026-11-24 "페이지 디자인이 조악 — 대형 채널 배워서"): 썸네일 v3·영상 슬라이드와 같은 크림·딥그린·노랑, 엠블럼, 성분 색 아이콘 ── */
:root{--bg:#F6F1E4;--card:#fff;--ink:#0F1B2D;--muted:#5B6878;--line:#E3DCCB;--accent:#0F8A5F;--accent-ink:#fff;--soft:#FFF8DC;--brand:#0F3D2E;--hl:#FFE600}
header{background:var(--brand);border-bottom:0}header .logo{color:#fff;display:flex;align-items:center;gap:8px;font-size:20px}header .logo span{color:var(--hl)}header .tag{color:#cfe3d8}
nav.gn a{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.18);color:#fff}nav.gn a.on{background:var(--hl);color:#111;border-color:var(--hl)}
.hero{position:relative;overflow:hidden;background:var(--brand);color:#fff;border-radius:22px;padding:26px 20px 24px}
.hero .kicker{color:var(--hl)}.hero h1{font-size:28px;line-height:1.3;color:#fff;letter-spacing:-.5px}.hero h1 em{font-style:normal;color:#111;background:linear-gradient(transparent 12%,var(--hl) 12%,var(--hl) 92%,transparent 92%);padding:0 4px}
.hero p{color:#d7e7de}.hero .btn{background:var(--hl);color:#111;box-shadow:4px 4px 0 #000}
.hero>*{position:relative;z-index:1}.hero .pills{position:absolute;z-index:0;right:-36px;bottom:-30px;width:170px;height:170px;opacity:.35;pointer-events:none}
.hero .pills i{position:absolute;width:96px;height:52px;border-radius:26px;background:radial-gradient(28px 14px at 35% 30%,#fff9,#fff0 70%),radial-gradient(circle at 50% 60%,#ffd54a,#e09b00 70%,#9a6200);transform:rotate(-30deg)}
.hero .pills i:nth-child(2){left:70px;top:70px;transform:rotate(20deg);background:radial-gradient(28px 14px at 35% 30%,#fff,#fff0 70%),radial-gradient(circle,#fff,#dfe6ee 75%,#b9c4d0);width:70px;height:70px;border-radius:50%}
.hero .pills i:nth-child(3){left:10px;top:110px;transform:rotate(60deg);background:linear-gradient(90deg,#5EE0A0 50%,#fff 50%)}
.trust{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}.trust span{font-size:12px;font-weight:700;padding:4px 10px;border-radius:999px;background:rgba(255,255,255,.12);color:#fff;border:1px solid rgba(255,255,255,.2)}
@media(min-width:720px){.hero{padding:40px 36px}.hero p{max-width:620px}.hero h1{font-size:38px}.hero .pills{right:30px;top:40px;bottom:auto;width:240px;height:240px;opacity:.95}}
h2{font-weight:900;letter-spacing:-.3px}
.gc{position:relative;padding:44px 14px 14px;border-radius:16px;border:2px solid var(--line);transition:transform .12s,box-shadow .12s}
.gc:hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(15,27,45,.10)}
.gc:before{content:"";position:absolute;left:16px;top:16px;width:36px;height:20px;border-radius:10px;background:linear-gradient(90deg,var(--c,#0F8A5F) 50%,#fff 50%);border:2px solid var(--c,#0F8A5F);transform:rotate(-30deg)}
.gc b{font-size:17px;font-weight:900}
.card{border-radius:16px;border:2px solid var(--line);transition:transform .12s,box-shadow .12s}.card:hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(15,27,45,.12)}
.pr{font-size:17px;font-weight:900}.tg{font-weight:700}.tg.lo{background:var(--hl);color:#111}
.btn{background:var(--brand);color:var(--hl);box-shadow:3px 3px 0 #000}
.stick{background:var(--brand)!important;color:var(--hl)!important;box-shadow:0 6px 18px rgba(0,0,0,.25)}
.fnl{border:0;background:var(--brand);color:#fff;border-radius:18px;padding:18px 18px 18px 74px;position:relative}
.fnl:before{content:"";position:absolute;left:18px;top:20px;width:42px;height:30px;border-radius:8px;background:#ff0033}
.fnl:after{content:"";position:absolute;left:34px;top:27px;border-left:13px solid #fff;border-top:8px solid transparent;border-bottom:8px solid transparent}
.fnl h3{color:#fff}.fnl p{color:#d7e7de}.fnl .btn{background:var(--hl);color:#111}
table.fn th{background:var(--soft)}h1.t{font-weight:900;letter-spacing:-.5px}
/* 시청자 프로필 상자·자가 점검·정렬(2026-11-24) */
.pf{margin:18px 0;padding:16px 16px 14px;border-radius:18px;background:#FFF8D6;border:2px solid #111;box-shadow:4px 4px 0 #111}
.pf .pk{margin:0;font-size:13px;font-weight:800;color:var(--brand)}.pf h2{margin:2px 0 8px;font-size:20px;border:0;padding:0}
.pf ol{margin:0 0 10px;padding-left:22px}.pf ol li{margin:4px 0;line-height:1.5}
.pq{background:#fff;border-radius:12px;padding:12px;margin:10px 0}.pq p{margin:8px 0 6px;font-weight:700;font-size:15px}
.pq button,.sortbar button{font:inherit;font-size:14px;padding:7px 12px;margin:0 6px 6px 0;border-radius:999px;border:1.5px solid #111;background:#fff;cursor:pointer}
.pq button.on,.sortbar button.on{background:var(--brand);color:var(--hl)}.pq .res{display:none;margin-top:8px;padding:10px;border-radius:10px;background:var(--soft);font-size:14px;line-height:1.55}
.pq .res.on{display:block}.pp2{margin:16px 0 0;font-size:15px;font-weight:600}.pn{margin:8px 0 0;font-size:14px}.pn a{display:inline-block;margin:4px 6px 0 0;padding:5px 12px;border-radius:999px;background:var(--brand);color:#fff;text-decoration:none}
.pn a.cur{background:#fff;color:#111;border:1px solid #111}
/* 논문 정리(2026-11-26) */
.tw{overflow-x:auto}.cmp{border-collapse:collapse;min-width:640px;font-size:14px}.cmp th,.cmp td{border:1px solid #ccc;padding:6px;vertical-align:top}.rbox{display:grid;grid-template-columns:1fr auto;gap:2px 10px;align-items:center;margin:16px 0;padding:14px 16px;border-radius:16px;background:var(--brand);color:#fff;text-decoration:none;box-shadow:4px 4px 0 #111}
.rbox .rk{grid-column:1;font-size:12px;font-weight:800;color:var(--hl)}.rbox b{grid-column:1;font-size:17px}.rbox .rn{grid-column:1;font-size:13px;color:#d7e7de}
.rbox .rg{grid-column:2;grid-row:1/4;font-weight:900;color:#111;background:var(--hl);border-radius:999px;padding:8px 14px;white-space:nowrap}
.rbox.go{background:#fff;color:var(--ink);border:2px solid #111}.rbox.go .rk{color:var(--accent)}
.rnote{font-size:13px;color:var(--muted);background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.rtoc{background:#fff;border:2px solid var(--line);border-radius:14px;padding:12px 16px;margin:14px 0}.rtoc ol{margin:6px 0 0;padding-left:20px}.rtoc li{margin:4px 0}.rtoc a{text-decoration:none;color:var(--accent);font-weight:700}
.re{background:#fff;border:2px solid var(--line);border-radius:18px;padding:16px;margin:16px 0;scroll-margin-top:110px}
.re h2{margin:4px 0 10px;font-size:20px}.ra{margin:0;font-size:12px;color:var(--muted)}.ra span{display:inline-block;margin-right:8px;padding:2px 8px;border-radius:999px;background:var(--hl);color:#111;font-weight:800}
.rans{margin:0 0 8px;line-height:1.65}.rans b,.rkey b{display:inline-block;margin-right:6px;padding:1px 8px;border-radius:6px;background:var(--brand);color:var(--hl);font-size:12px}
.rkey{margin:0 0 10px;font-size:14px;color:var(--muted)}
.rvs{display:flex;gap:10px;flex-wrap:wrap;margin:8px 0}.rv{display:block;width:180px;text-decoration:none;font-size:13px;font-weight:700}.rv img{width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:10px;display:block;background:#ddd}.rv.sh{width:110px}.rv.sh img{aspect-ratio:9/16}
.rp summary{cursor:pointer;font-weight:800;color:var(--accent);padding:6px 0}.tw{overflow-x:auto}.rp table{font-size:13px;min-width:560px}.rp a{color:var(--accent)}
.ri{background:#fff;border:2px solid var(--line);border-radius:16px;padding:6px 16px 12px;margin:12px 0}.ri h2 a{text-decoration:none}.ri ul{margin:0;padding-left:20px}.ri li{margin:5px 0}.ri li a{color:var(--ink)}.pnext{margin:18px 0;padding:14px 16px;border-radius:14px;background:var(--soft);font-weight:700}
.pnext a{color:var(--brand)}table.pm{width:100%;border-collapse:collapse;margin:6px 0 4px;background:#fff;border-radius:12px;overflow:hidden;font-size:14px}
table.pm th{background:var(--brand);color:var(--hl);text-align:left;padding:8px 10px}table.pm td{padding:8px 10px;border-top:1px solid #eee;vertical-align:top}table.pm td:first-child{width:40%}table.pm td:last-child{font-weight:700}.sortbar{margin:4px 0 10px}.card.hide{display:none}
/* ── 건강몰 디자인 v4 '뒷면 표기'(2026-11-27 운영자 "새 단장" + Anthropic frontend-design 점검):
   v3(크림·명조·테라코타)는 AI 생성 화면의 대표 패턴이라 폐기. 이 몰의 주제 = 영양제 뒷면 '영양·기능정보' 표 →
   흰 종이·검정 굵은 괘선·숫자 중심 표기·한 가지 포인트색(식약처 인증 느낌의 진녹색)만. 한 서체(Pretendard/시스템 고딕)로 굵기 대비.
   카드 둥글림·부드러운 그림자·호버 들썩임·제목 한 단어 색칠 걷어냄. 기억할 한 요소 = 첫 화면의 '표기 상자'. ── */
:root{--bg:#FFFFFF;--card:#FFFFFF;--ink:#141414;--muted:#55575A;--line:#141414;--accent:#00704A;--accent-ink:#fff;--soft:#F2F4F1;--brand:#141414;--hl:#00704A}
body{background:var(--bg);font-family:"Pretendard",-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;font-feature-settings:"tnum"}
h1,h2,h3{font-family:inherit;font-weight:900;letter-spacing:-.6px}
header{background:#fff;border-bottom:3px solid var(--ink)}header .logo{color:var(--ink)}header .logo span{color:var(--ink)}header .tag{color:var(--muted)}
nav.gn a{background:#fff;border:1px solid var(--ink);border-radius:2px;color:var(--ink)}nav.gn a.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.disc{border-bottom:1px solid #d9d9d9}
.hero{background:#fff;color:var(--ink);border:3px solid var(--ink);border-radius:0;box-shadow:none;padding:0}
.hero>*{padding-left:18px;padding-right:18px}.hero .kicker{margin:0;padding-top:10px;padding-bottom:8px;border-bottom:8px solid var(--ink);color:var(--ink);font-size:13px;letter-spacing:0}
.hero h1{color:var(--ink);font-size:30px;line-height:1.25;padding-top:14px;padding-bottom:10px;border-bottom:1px solid var(--ink);margin:0}.hero h1 em{color:inherit;background:none;padding:0}
.hero p{color:var(--ink);padding-top:10px;padding-bottom:12px;border-bottom:4px solid var(--ink);margin:0}
.hero .btn{margin:14px 18px 6px;background:var(--accent);color:#fff;box-shadow:none;border-radius:4px}
.hero .trust{margin:0;padding-top:6px;padding-bottom:14px}.trust span{background:#fff;color:var(--ink);border:1px solid var(--ink);border-radius:2px;font-weight:700}
.hero .pills{display:none}
@media(min-width:720px){.hero h1{font-size:44px}.hero{padding:0}.hero p{max-width:none}}
.kicker{color:var(--accent)}
.gc{background:#fff;border:0;border-top:6px solid var(--ink);border-radius:0;box-shadow:none;padding:12px 2px 14px;transition:none}
.gc:hover,.card:hover{transform:none;box-shadow:none}.gc:hover b{color:var(--accent)}
.gc:before{display:none}.gc b{font-size:18px;font-weight:900;color:var(--ink)}.gc small{color:var(--muted)}
.gl{gap:14px 16px}
.card{background:#fff;border:1px solid var(--ink);border-radius:0}.card .im{border-bottom:1px solid var(--ink)}
.pr{color:var(--ink)}.tg{background:#fff;color:var(--ink);border:1px solid var(--ink);border-radius:2px}.tg.lo{background:var(--accent);color:#fff;border-color:var(--accent)}
.btn{background:var(--accent);color:#fff;box-shadow:none;border-radius:4px}
.stick{background:var(--accent)!important;color:#fff!important;border-radius:6px!important}
.fnl{background:#fff;color:var(--ink);border:3px solid var(--ink);border-radius:0;padding:16px 16px 16px 16px}.fnl:before,.fnl:after{display:none}.fnl h3{color:var(--ink)}.fnl p{color:var(--muted)}.fnl .btn{background:var(--accent);color:#fff}
.box,.rnote,.rtoc,.re,.ri,.pq{background:#fff;border:1px solid var(--ink);border-radius:0}
table.fn{border:3px solid var(--ink);border-radius:0}table.fn th{background:#fff;color:var(--ink);border-bottom:4px solid var(--ink)}table.fn td{border-bottom:1px solid var(--ink)}
.pf{background:#fff;border:3px solid var(--ink);border-radius:0;box-shadow:none}.pf .pk{color:var(--accent)}
.pq button,.sortbar button{border:1px solid var(--ink);border-radius:2px;background:#fff}.pq button.on,.sortbar button.on{background:var(--ink);color:#fff}
.pq .res{background:var(--soft);border-radius:0}.pn a{background:var(--ink);border-radius:2px}.pn a.cur{background:#fff;color:var(--ink);border:1px solid var(--ink)}
.rbox{background:#fff;color:var(--ink);border:3px solid var(--ink);border-radius:0;box-shadow:none}.rbox .rk{color:var(--accent)}.rbox .rn{color:var(--muted)}.rbox .rg{background:var(--accent);color:#fff;border-radius:4px}
.rbox.go{border-width:1px}.rans b,.rkey b{background:var(--ink);color:#fff;border-radius:2px}.ra span{background:#fff;color:var(--ink);border:1px solid var(--ink);border-radius:2px}
table.pm{border:2px solid var(--ink);border-radius:0}table.pm th{background:var(--ink);color:#fff}
h2.sec{border-top:3px solid var(--ink)}footer{border-top:3px solid var(--ink)}
a:focus-visible,button:focus-visible{outline:3px solid var(--accent);outline-offset:2px}

"""

EMBLEM = '''<svg width="{px}" height="{px}" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><circle cx="100" cy="100" r="96" fill="#141414"/><g transform="rotate(-35 86 88)"><rect x="52" y="70" width="68" height="36" rx="18" fill="#FFFFFF"/><rect x="86" y="70" width="34" height="36" rx="18" fill="#00704A"/><rect x="86" y="70" width="14" height="36" fill="#00704A"/></g><circle cx="86" cy="88" r="46" fill="none" stroke="#00704A" stroke-width="12"/><line x1="120" y1="122" x2="152" y2="154" stroke="#00704A" stroke-width="16" stroke-linecap="round"/></svg>'''
GCOL = {"omega3": "#0b5cad", "lutein": "#e85d04", "milk-thistle": "#6d28d9", "coq10": "#c1121f", "saw-palmetto": "#4d7c0f", "red-ginseng": "#7f1d1d", "probiotics": "#0096c7", "magnesium": "#3d4f8f", "vitamin-d": "#ff9f0a", "vitamin-c": "#ff7a00"}


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


UNIT = re.compile(r'(\d{2,4})\s*(캡슐|소프트젤|정|포|알|스틱|개입|회분|서빙|T|tab)', re.I)  # 12-08 회분·서빙(분말 크레아틴·콜라겐)


def unit_price(p: dict) -> int | None:
    """상품명에 적힌 개수로 1알(1포)당 값 — 참고값. 틀린 값을 보이느니 안 보인다(2026-11-22).
    2026-11-29 외부 점검: '오메가3 1000 소프트젤'의 1000(함량)을 1,000알로 읽어 1알 21원이 뜸 → 400 넘는 수는 개수로 안 봄.
    '30캡슐 2박스'·'60정 x 2개'·'180정, 3개'처럼 묶음 수가 하나로 분명하면 곱한다(전엔 비움)."""
    n = p.get("name", ""); m = UNIT.findall(n)
    if len(m) != 1 or not p.get("price"):
        return None
    cnt = int(m[0][0])
    if not 10 <= cnt <= 400:
        return None
    if re.search(r'세트|개월', n):
        return None
    mult = {int(a or b) for a, b in re.findall(r'[x×]\s*(\d+)|(\d+)\s*(?:박스|곽|팩|병|통|개(?!입|월))', n)} - {cnt}
    mult.discard(1)
    if len(mult) > 1 or any(k > 12 for k in mult):
        return None
    total = cnt * (mult.pop() if mult else 1)
    return round(p["price"] / total)


# 12-03 운영자 "제품 브랜드 별로도 전환 트랙킹해": 카드마다 data-br(브랜드)을 달고 mall_track 이 노출(bs)·쿠팡 클릭(br)을 보낸다 → 워커 hm_brand.
BRANDS = [("라이프익스텐션", r"라이프\s?익스텐션|life\s?extension"), ("쏜리서치", r"쏜\s?리서치|^쏜\b|thorne"), ("퓨어인캡슐레이션", r"퓨어\s?(인|엔)캡슐|pure\s?encap|^퓨어\b"),
          ("나우푸드", r"나우\s?푸드|now\s?foods"), ("뉴트리코스트", r"뉴트리코스트|nutricost"), ("스포츠리서치", r"스포츠\s?리서치|sports\s?research"),
          ("알러지리서치그룹", r"알러지\s?리서치|allergy\s?research"), ("닥터스베스트", r"닥터스\s?베스트|doctor'?s\s?best"), ("재로우", r"재로우|jarrow"),
          ("가든오브라이프", r"가든\s?오브\s?라이프|garden\s?of\s?life"), ("스완슨", r"스완슨|swanson"), ("고려은단", r"고려은단"), ("솔가", r"솔가|solgar"),
          ("노르딕내츄럴스", r"노르딕|nordic"), ("락토핏", r"락토핏"), ("네이쳐스웨이", r"네이(쳐|처)스\s?웨이|nature'?s\s?way"), ("메타제닉스", r"메타제닉스|metagenics"),
          ("컬처렐", r"컬처렐|culturelle"), ("종근당건강", r"종근당"), ("정관장", r"정관장"), ("커클랜드", r"커클랜드|kirkland"), ("헬시오리진스", r"헬시\s?오리진|healthy\s?origins"),
          ("뉴트리디데이", r"뉴트리디데이"), ("솔라레이", r"솔라레이|solaray"), ("닥터머콜라", r"머콜라|mercola"), ("자미에슨", r"자미에슨|jamieson"), ("유한양행", r"유한양행"),
          ("동아제약", r"동아제약"), ("일양약품", r"일양약품"), ("경남제약", r"경남제약"), ("마이라이프", r"마이라이프"), ("내츄럴플러스", r"내츄럴플러스"), ("쉬프", r"쉬프|schiff"),
          ("비타매틱", r"비타매틱"), ("아임비타", r"아임비타"), ("더블우드", r"더블우드|double\s?wood"), ("애터미", r"애터미"), ("뉴로하스", r"뉴로하스"), ("네이처벨", r"네이처벨"), ("건기남", r"건기남"), ("대웅제약", r"대웅제약"), ("피터앤존", r"피터앤존"),
          ("노벨랩스", r"노벨랩스"), ("유니마트", r"유니마트"), ("세모", r"^세모\b"), ("캘리포니아골드", r"캘리포니아\s?골드|california\s?gold"), ("아이원", r"^아이원"),
          ("뉴트리정", r"뉴트리정"), ("프리솔라", r"프리솔라"), ("헬스프랜드", r"헬스프랜드"), ("플로멘텀", r"flomentum"), ("웨일닥터", r"웨일닥터"), ("홍삼담은", r"홍삼담은")]
_BRX = [(n, re.compile(rx, re.I)) for n, rx in BRANDS]


def brand_of(p: dict) -> str:
    nm = p.get("name", "")
    for n, rx in _BRX:
        if rx.search(nm) or rx.search(p.get("brand") or ""):
            return n
    b = (p.get("brand") or "").strip()
    return b[:30] if b and "브랜드" not in b else "기타"


def card(p: dict, low: bool = False) -> str:
    price = f'<div class="pr">{p["price"]:,}원</div>' if p.get("price") else ""
    u = unit_price(p)
    per = f'<div class="per">1{"포" if "포" in p.get("name", "") or "스틱" in p.get("name", "") else "알"}당 약 {u:,}원</div>' if u else ""
    tags = ("".join([('<span class="tg">로켓배송</span>' if p.get("rocket") else ""), ('<span class="tg lo">1알당 가장 낮음</span>' if low else "")]))
    img = f'<img src="{esc(p["image"])}" alt="" loading="lazy" referrerpolicy="no-referrer">' if p.get("image") else ""
    return (f'<a class="card" data-br="{esc(brand_of(p))}" data-per="{u or 0}" data-rk="{1 if p.get("rocket") else 0}" href="{esc(p["url"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'<div class="im">{img}</div><div class="b">{("<div class=tgs>" + tags + "</div>") if tags else ""}<div class="n">{esc(p["name"])}</div>{price}{per}<div class="go">쿠팡 가격·성분표 ›</div></div></a>')


def cards(items: list[dict]) -> str:
    us = [(unit_price(p), i) for i, p in enumerate(items)]
    ok = [x for x in us if x[0]]
    low = min(ok)[1] if len(ok) >= 3 else -1
    return "".join(card(p, i == low) for i, p in enumerate(items))


def funnel(c: dict, *slots: str) -> str:
    f = c.get("funnels") or {}
    for s in slots:
        x = f.get(s)
        if x and x.get("url", "").startswith("https://"):
            return (f'<section class="fnl" data-slot="{esc(s)}"><h3>{esc(x.get("title"))}</h3><p>{esc(x.get("text"))}</p>'
                    f'<a class="btn" href="{esc(x["url"])}">{esc(x.get("button") or "자세히 보기")}</a></section>')
    return ""


SW_JS = """// 김박사 건강몰 서비스 워커(11-30): 페이지는 항상 네트워크 먼저(가격·상품이 바뀌므로), 끊기면 오프라인 안내. 그림만 캐시.
const C = 'hm-v2';
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(['/offline/', '/og/icon-192.png'])).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
// 12-01 앱 알림: 내 댓글 답글·좋아요(서버 push.js 가 보낸 {t,b,u,g})
self.addEventListener('push', e => { let d = {}; try { d = e.data ? e.data.json() : {}; } catch (x) { d = { t: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.t || '김박사 건강몰', { body: d.b || '', icon: '/og/icon-192.png', tag: d.g || undefined, data: { u: d.u || '/' }, lang: 'ko' })); });
self.addEventListener('notificationclick', e => { e.notification.close(); const u = new URL((e.notification.data && e.notification.data.u) || '/', self.location.origin); u.searchParams.set('from', 'push');
  e.waitUntil(self.clients.openWindow(u.href)); });
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin) return;
  if (r.mode === 'navigate') { e.respondWith(fetch(r).catch(() => caches.match('/offline/'))); return; }
  if (u.pathname.startsWith('/og/')) { e.respondWith(caches.match(r).then(h => h || fetch(r).then(res => { const cp = res.clone(); caches.open(C).then(c => c.put(r, cp)); return res; }))); }
});
"""


CONCERN = {  # 홈 설문 1번 보기(식약처 기능성 분야 이름으로만, 효능 단정 아님)
    "omega3": "혈중 중성지방·혈행", "lutein": "눈(황반색소)", "milk-thistle": "간 건강", "coq10": "항산화·혈압",
    "saw-palmetto": "전립선 건강", "red-ginseng": "피로·면역", "probiotics": "장 건강", "magnesium": "에너지·신경·근육",
    "vitamin-d": "뼈 건강", "vitamin-c": "항산화(비타민C)"}
QUIZ_JS = r"""<style>.qz{scroll-margin-top:72px;margin:14px 0 10px;padding:18px 16px;border-radius:16px;background:var(--soft)}.qz h1{margin:0 0 4px;font-size:22px}.qs{margin:0 0 12px;color:var(--muted);font-size:14px}
.qo{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}.qo button{padding:12px 10px;border:1.5px solid #d6d6d6;border-radius:12px;background:#fff;font-size:16px;font-weight:800;text-align:left;cursor:pointer;color:#141414}
.qo button small{display:block;font-weight:500;color:var(--muted);font-size:12px;margin-top:2px}.qo button.on{border-color:#00704A;background:#E8F5EE}
.qz.picked .qo{display:flex;gap:6px;overflow-x:auto;-webkit-overflow-scrolling:touch;padding-bottom:4px;scrollbar-width:none}.qz.picked .qo::-webkit-scrollbar{display:none}
.qz.picked .qo button{flex:none;padding:8px 12px;border-radius:999px;font-size:14px}.qz.picked .qo button small{display:none}.qz.picked .qs{display:none}
.qp{margin-top:12px;scroll-margin-top:84px}.qp h2{font-size:18px;margin:4px 0 8px}.qi{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px;scrollbar-width:none}.qi::-webkit-scrollbar{display:none}
.qi button{flex:none;padding:7px 12px;border-radius:999px;border:1.5px solid #141414;background:#fff;font-size:14px;font-weight:700;cursor:pointer;color:#141414}.qi button.on{background:#141414;color:#fff}
.qp .grid{margin-top:8px}.qn{font-size:13px;color:var(--muted);line-height:1.6;margin:10px 0 0}.qn a{font-weight:700}.qm{display:block;margin-top:10px;padding:12px;border-radius:12px;background:#141414;color:#fff!important;text-align:center;font-weight:800;text-decoration:none}
@media(min-width:720px){.qo{grid-template-columns:repeat(4,1fr)}}</style>
<script>(function(){var Z=document.getElementById('quiz');if(!Z)return;var E=window.hmEv||function(){},P=Z.querySelector('.qp'),T=null;
function ing(t,k){var tp=Z.querySelector('template[data-k="'+t+'|'+k+'"]');P.querySelector('.grid').innerHTML=tp?tp.innerHTML:'';
P.querySelectorAll('.qi button').forEach(function(b){b.classList.toggle('on',b.dataset.k===k)});
var gd=tp&&tp.dataset.gd;P.querySelector('.qn').innerHTML=(tp&&tp.dataset.nt?tp.dataset.nt+'<br>':gd?'<a href="guide/'+gd+'/">고르는 법(뒷면 숫자) 보기 ›</a> · <a href="guide/'+gd+'/#cautions">약 드시는 분 주의사항</a><br>':'드시는 약이 있다면 상품 페이지 표시사항을 확인하고, 필요하면 약사·의사와 상담하세요.<br>')+'쿠팡 파트너스 링크입니다. 추천·보증이 아닙니다.'}
function pick(b){var t=b.dataset.t;Z.querySelectorAll('.qo button').forEach(function(x){x.classList.toggle('on',x===b)});Z.classList.add('picked');
var ks=JSON.parse(b.dataset.ks);P.querySelector('h2').textContent=b.firstChild.textContent+' 제품';
P.querySelector('.qi').innerHTML=ks.map(function(k){return '<button type="button" data-k="'+k+'">'+k+'</button>'}).join('');
P.querySelectorAll('.qi button').forEach(function(x){x.onclick=function(){ing(t,x.dataset.k);E('quiz-ing',t+'|'+x.dataset.k)}});
var pt=Z.querySelector('template[data-p="'+t+'"]');P.querySelector('.qpp').innerHTML=pt?pt.innerHTML:'';var m=P.querySelector('.qm');m.href=b.dataset.m;m.textContent=b.firstChild.textContent+' 전체 제품 보기 ›';
ing(t,ks[0]);P.hidden=false;E('quiz-home-1',t);E('quiz-done',t);b.scrollIntoView({block:'nearest',inline:'center'});setTimeout(function(){Z.scrollIntoView({behavior:'smooth',block:'start'})},120)}
var Q=document.getElementById('qtpl'),L=null;function load(){if(!Q||Q.dataset.ok)return Promise.resolve();if(!L)L=fetch(Q.dataset.src).then(function(r){return r.text()}).then(function(t){Q.innerHTML=t;Q.dataset.ok=1}).catch(function(){L=null});return L||Promise.resolve()}
function go(b){load().then(function(){pick(b)})}
Z.querySelectorAll('.qo button').forEach(function(b){b.onclick=function(){go(b)}});
(window.requestIdleCallback||function(f){setTimeout(f,1500)})(function(){load()});
var h=(location.hash||'').slice(1);if(h){var hb=Z.querySelector('.qo button[data-t="'+h+'"]');if(hb)go(hb)}
})();</script>"""


UI_CSS = """<style>header .top{display:flex;align-items:center;gap:8px}header .top .tag{display:none}#hm-acct,#hm-login,#hm-admin{flex:none;font-size:13px;font-weight:700;padding:6px 10px;border-radius:999px;border:1.5px solid #141414;color:#141414;text-decoration:none;max-width:9em;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#hm-acct{margin-left:auto}#hm-admin{background:#00704A;border-color:#00704A;color:#fff!important}
.card.fhit{outline:2px solid #00704A}.fnote{font-size:13px;color:var(--muted);margin:0 0 8px}.q3 button{font-size:14px}a.card{position:relative}.card .im{position:relative}.sv{position:absolute;top:6px;right:6px;width:36px;height:36px;border-radius:18px;border:0;background:rgba(255,255,255,.92);font-size:20px;line-height:36px;color:#d33;box-shadow:0 1px 4px rgba(0,0,0,.2);cursor:pointer;z-index:2}
#hm-login{background:#141414;color:#fff!important}
.hmt{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(20px);opacity:0;background:#141414;color:#fff;padding:10px 14px;border-radius:12px;font-size:14px;z-index:2147483646;transition:.2s;pointer-events:none}.hmt.on{opacity:1;transform:translateX(-50%)}
.trd{list-style:none;padding:0;margin:0 0 8px;display:grid;grid-template-columns:repeat(2,1fr);gap:8px}.trd a{display:block;padding:10px;border:1.5px solid #e2e2e2;border-radius:12px;text-decoration:none;color:inherit;font-weight:700}.trd b{color:#00704A;margin-right:6px}.trd small{display:block;font-weight:500;color:var(--muted);font-size:12px}
section.cm{margin:26px 0}.cmf textarea{width:100%;box-sizing:border-box;border:1.5px solid #d6d6d6;border-radius:12px;padding:10px;font:inherit;font-size:15px}.cmf input[name=nick]{border:1.5px solid #d6d6d6;border-radius:10px;padding:8px;font-size:14px;width:150px;margin-bottom:6px}
.cmf button{margin-top:6px;background:#141414;color:#fff;border:0;border-radius:10px;padding:10px 16px;font-weight:800;font-size:15px}.cmn{font-size:13px;margin-bottom:6px}.hp{position:absolute;left:-9999px}.cmm{color:#b3261e;font-size:13px;margin:4px 0}
.cml{list-style:none;padding:0}.cml li{border-top:1px solid #eee;padding:10px 0}.cmh{margin:0;font-size:13px}.cmh small{color:var(--muted)}.cmb{margin:4px 0;white-space:pre-wrap;font-size:15px}.lk{border:1px solid #ddd;background:#fff;border-radius:999px;padding:2px 10px;font-size:13px;color:#888}.lk.on{color:#d33;border-color:#d33}
.mel{list-style:none;padding:0}.mel li{display:flex;align-items:center;gap:8px;border-top:1px solid #eee;padding:8px 0}.mel a{display:flex;gap:10px;align-items:center;flex:1;text-decoration:none;color:inherit}.mel img,.mel .ph{width:56px;height:56px;border-radius:8px;object-fit:cover;background:#f2f2f2;flex:none}.mel small{display:block;color:var(--muted)}
.lgb{display:grid;gap:8px;max-width:320px;margin:10px 0}.lg{display:block;text-align:center;padding:12px;border-radius:12px;font-weight:800;text-decoration:none;border:1.5px solid #ddd}
.rm,.clr{border:1px solid #ddd;background:#fff;border-radius:8px;padding:4px 8px;font-size:12px}.me-a{padding:12px 14px;border-radius:14px;background:var(--soft)}.nk input{border:1.5px solid #d6d6d6;border-radius:10px;padding:8px;font-size:15px}.nk button{margin-left:4px}</style>"""
UI_JS = "<script>" + (Path(__file__).resolve().parent / "health_ui.js").read_text(encoding="utf-8") + "</script>"


def cm_key(slug: str) -> str:
    """댓글 자리 이름 h-<페이지>. 워커 SLUG_RE 가 61자까지라 길면 앞부분+해시 8자로 줄인다(같은 글은 늘 같은 이름)."""
    k = "h-" + slug
    if len(k) > 61:
        k = k[:52] + "-" + hashlib.sha1(slug.encode()).hexdigest()[:8]
    return k


def cm_box(slug: str) -> str:
    """12-01 페이지 댓글 자리(익명·필명). slug 는 h-<페이지>. 12-16 운영자 "댓글 기능도 넣어": 글 페이지(/p/·건강 노트)에도."""
    return f'<section class="cm" data-slug="{esc(cm_key(slug))}"></section>'


# 12-01 운영자 "영양제마다 주안점이 다 달라야지 낮은순 하나만 띄워주면 뭐야": 성분별 '먼저 볼 것'.
# l = 보기 이름, d = 설명(가이드 '고를 때 확인할 것'과 같은 축), re = 상품명에서 그 표시를 찾는 말(맞는 제품을 위로, 그 안에서 1알당 값 순).
FOCUS = {
    "omega3": [{"l": "rTG 형태", "d": "흡수 연구가 많은 재에스터화(rTG) 표기", "re": "rTG|알티지"},
               {"l": "EPA+DHA 고함량", "d": "1일 EPA+DHA 합이 큰 제품(상품명 표기)", "re": "EPA.?DHA|고함량|[0-9,]{3,}\\s*mg"},
               {"l": "식물성(조류) 오메가3", "d": "생선 대신 미세조류 원료", "re": "식물성|조류|알지|algae"}],
    "lutein": [{"l": "지아잔틴 함께", "d": "AREDS2 조합(루테인 10mg+지아잔틴 2mg)", "re": "지아잔틴|zeaxanthin"},
               {"l": "루테인 20mg", "d": "연구 용량 상단(하루 20mg)", "re": "20\\s*mg"},
               {"l": "베타카로틴 없는 것", "d": "흡연 경험이 있다면", "re": "^(?!.*(베타카로틴|비타민A)).*"}],
    "milk-thistle": [{"l": "실리마린 130mg", "d": "식약처 기능성 기준(하루 130mg)", "re": "실리마린|130\\s*mg"},
                     {"l": "밀크씨슬 단일", "d": "다른 성분 섞이지 않은 것", "re": "^(?!.*(복합|비타민|아티초크|헛개)).*"}],
    "coq10": [{"l": "하루 100mg", "d": "식약처 기준 90~100mg", "re": "100\\s*mg|90\\s*mg"},
              {"l": "유비퀴놀(환원형)", "d": "환원형 코엔자임Q10 표기", "re": "유비퀴놀|ubiquinol|환원형"}],
    "saw-palmetto": [{"l": "로르산 표기", "d": "기능성 지표성분 로르산 함량", "re": "로르산|lauric"},
                     {"l": "쏘팔메토 단일", "d": "아연·호박씨 등 섞이지 않은 것", "re": "^(?!.*(아연|호박씨|복합|옥타코사놀)).*"}],
    "red-ginseng": [{"l": "6년근", "d": "원료 연근 표기", "re": "6년근|육년근"},
                    {"l": "스틱·포 타입", "d": "1포 = 1일 섭취량이라 비교가 쉬움", "re": "스틱|포\\b|파우치"},
                    {"l": "진세노사이드 표기", "d": "1포당 진세노사이드 함량을 적은 제품", "re": "진세노사이드|Rg1|Rb1|Rg3"}],
    "probiotics": [{"l": "보장균수 100억 이상", "d": "1일 보장균수(CFU)가 큰 제품", "re": "100억|[1-9][0-9]{2,}억|보장"},
                   {"l": "실온 보관", "d": "냉장 없이 보관(소비기한 확인)", "re": "실온|상온"},
                   {"l": "아연·비타민D 없는 단일", "d": "유산균만", "re": "^(?!.*(아연|비타민|복합|멀티)).*"}],
    "magnesium": [{"l": "구연산(시트르산)", "d": "흡수 시험에서 산화보다 앞선 형태", "re": "구연산|시트르산|시트레이트|citrate"},
                  {"l": "글리시네이트(킬레이트)", "d": "아미노산 결합형", "re": "글리시|비스글리시|킬레이트|glycinate"},
                  {"l": "비타민B6 함께", "d": "B6 복합 표기", "re": "B6|b6"}],
    "vitamin-d": [{"l": "1,000~2,000IU", "d": "하루 상한 4,000IU 안에서 흔한 용량", "re": "1[,]?000\\s*IU|2[,]?000\\s*IU|25\\s*(μg|mcg|ug)|50\\s*(μg|mcg|ug)"},
                  {"l": "비타민K2 함께", "d": "D3+K2 복합 표기", "re": "K2|k2|메나퀴논"},
                  {"l": "비타민D3", "d": "D3(콜레칼시페롤) 표기", "re": "D3|d3|콜레칼시페롤"}],
    "vitamin-c": [{"l": "1,000mg 이하", "d": "합산 1일 30~1,000mg 범위", "re": "^(?!.*(2000|3000|2,000|3,000)).*"},
                  {"l": "분말·스틱", "d": "나눠 먹기 쉬운 형태", "re": "분말|파우더|스틱"},
                  {"l": "건강기능식품 표기", "d": "일반의약품과 구분", "re": "건강기능식품"}],
}


ADMIN_HTML = r"""<div id="hm-admin-page"><h1 class="t">건강몰 관리 · 트래픽</h1><p class="note">운영자 계정만 볼 수 있습니다. 합계만(개인 정보 없음).</p>
<p class="per"><button data-d="7">7일</button><button data-d="14" class="on">14일</button><button data-d="30">30일</button><button data-d="90">90일</button></p><div id="adm">불러오는 중…</div></div>
<style>.per button{border:1.5px solid #141414;background:#fff;border-radius:999px;padding:6px 12px;margin-right:6px;font-weight:700}.per button.on{background:#141414;color:#fff}
.kp{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin:10px 0}.kp div{background:var(--soft);border-radius:12px;padding:10px}.kp b{display:block;font-size:22px}.kp small{color:var(--muted)}.up{color:#00704A}.dn{color:#b3261e}
.atw{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}.at{width:100%;border-collapse:collapse;font-size:13px;margin:6px 0 14px}.at th,.at td{border-bottom:1px solid #eee;padding:5px 4px;text-align:right;white-space:nowrap}.at th:first-child,.at td:first-child{text-align:left;white-space:normal;word-break:keep-all;min-width:4.5em}@media(max-width:640px){.at{font-size:11.5px}.at th,.at td{padding:5px 2px}}/* 12-08 운영자 "스마트폰에서 테이블 안 잘리게": 머리글 세로 쪼개짐·키워드 잘림·화면 밀림 */
.cvb{display:inline-block;width:80px;height:8px;background:#eee;border-radius:4px;overflow:hidden;vertical-align:middle}.cvb i{display:block;height:100%;background:#FFD400}.bars{display:flex;align-items:flex-end;gap:2px;height:120px;margin:8px 0 2px}.bars i{flex:1;background:#00704A;min-height:1px;position:relative}.bars i b{position:absolute;bottom:0;left:0;right:0;background:#FFD400}.bl{display:flex;justify-content:space-between;font-size:11px;color:var(--muted)}
@media(min-width:720px){.kp{grid-template-columns:repeat(4,1fr)}}</style>
<script>(function(){var API='https://api.drkimworld.com',D=14,box=document.getElementById('adm');
var f=function(n){return (n||0).toLocaleString()},pc=function(a,b){return b?Math.round(a*1000/b)/10+'%':'-'},esc=function(x){return String(x==null?'':x).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};
function tb(h,rows){return '<div class="atw"><table class="at"><tr>'+h.map(function(x){return '<th>'+x+'</th>'}).join('')+'</tr>'+rows.map(function(r){return '<tr>'+r.map(function(x){return '<td>'+x+'</td>'}).join('')+'</tr>'}).join('')+'</table></div>'}
var CH={search:'검색',ai:'AI',youtube:'유튜브',social:'SNS',messenger:'메신저',community:'커뮤니티·블로그',referral:'다른 사이트',email:'메일',direct:'직접·앱',internal:'내부'};
function load(){box.textContent='불러오는 중…';fetch(API+'/v1/hm/admin?days='+D,{credentials:'include'}).then(function(r){return r.json().then(function(d){d._s=r.status;return d})}).then(function(d){
if(d._s===403||d._s===401){box.innerHTML='<p>운영자 계정으로 로그인해야 볼 수 있습니다. <a href="/me/">로그인</a></p>';return}
try{localStorage.setItem('hm_nt','1')}catch(e){}  // 12-03 운영자 "운영자 트래픽 제외": 관리 화면을 연 브라우저는 몰 집계에서 뺀다(워커도 운영자 로그인·그날 IP를 뺌)
var H=function(a){return (a||[]).filter(function(x){return x.site==='health'})};
var t=H(d.totals)[0]||{},pv=H(d.prev)[0]||{},dif=function(a,b){if(!b)return '';var r=Math.round((a-b)*100/b);return ' <small class="'+(r>=0?'up':'dn')+'">'+(r>=0?'▲':'▼')+Math.abs(r)+'%</small>'};
var html='<div class="kp"><div><small>방문(세션)</small><b>'+f(t.sess)+dif(t.sess,pv.sess)+'</b></div><div><small>쿠팡 클릭</small><b>'+f(t.clicks)+dif(t.clicks,pv.clicks)+'</b></div><div><small>클릭률(클릭/방문)</small><b>'+pc(t.clicks,t.sess)+'</b></div><div><small>참여율·2쪽 이상</small><b>'+pc(t.engaged,t.sess)+' · '+pc(t.deep,t.sess)+'</b></div>'
+'<div><small>회원(내 목록 쓴 사람)</small><b>'+f(d.members&&d.members.n)+'</b></div><div><small>저장한 제품 합계</small><b>'+f(d.members&&d.members.saves)+'</b></div><div><small>댓글('+D+'일)</small><b>'+f((d.comments||[]).reduce(function(a,x){return a+x.n},0))+'</b></div><div><small>확인 대기 댓글</small><b>'+f(d.held)+'</b></div></div>';
var dy={};H(d.daily).forEach(function(x){dy[x.day]=x});var days=Object.keys(dy).sort(),mx=Math.max.apply(null,days.map(function(k){return dy[k].sess}).concat([1]));
var O=d.orders||{},oc=O.byCat||[],os=O.bySub||[],ot=oc.reduce(function(a,x){a.o+=x.orders||0;a.g+=x.gmv||0;a.c+=x.commission||0;a.x+=x.cancels||0;a.ho+=x.hm_orders||0;return a},{o:0,g:0,c:0,x:0,ho:0});
html+='<h2>구매(쿠팡 실적, 하루 늦게 채워짐'+(O.last?' · 마지막 '+esc(O.last):'')+') <small>모든 채널 합계, 건강몰 = 하위 ID hm…</small></h2>'+(oc.length?'<div class="kp"><div><small>주문</small><b>'+f(ot.o)+'</b></div><div><small>구매액</small><b>'+f(ot.g)+'원</b></div><div><small>수수료</small><b>'+f(ot.c)+'원</b></div><div><small>건강몰 주문 · 클릭당 주문</small><b>'+f(ot.ho)+' · '+pc(ot.ho,t.clicks)+'</b></div></div>'
+tb(['쿠팡 카테고리','주문','수량','구매액','수수료','건강몰 주문','취소'],oc.map(function(x){return [esc(x.cat),f(x.orders),f(x.qty),f(x.gmv),f(x.commission),f(x.hm_orders),f(x.cancels)]}))
+tb(['하위 ID(어디서 샀나)','주문','구매액','수수료'],os.slice(0,20).map(function(x){return [esc(x.sub),f(x.orders),f(x.gmv),f(x.commission)]})):'<p class="note">12-04 새벽부터 쌓입니다(쿠팡 실적은 하루 늦게).</p>');
html+='<h2>날짜별 방문 <small>초록 = 방문, 노랑 = 쿠팡 클릭</small></h2><div class="bars">'+days.map(function(k){var x=dy[k];return '<i title="'+k+' 방문 '+x.sess+' · 클릭 '+x.clicks+'" style="height:'+(x.sess*100/mx)+'%"><b style="height:'+(x.sess?Math.min(100,x.clicks*100/x.sess):0)+'%"></b></i>'}).join('')+'</div><div class="bl"><span>'+(days[0]||'')+'</span><span>'+(days[days.length-1]||'')+'</span></div>';
html+='<h2>일별 전환율 <small>쿠팡 클릭 ÷ 방문, 최근 날짜가 위</small></h2>'+tb(['날짜','방문','쿠팡 클릭','클릭률',''],days.slice().reverse().map(function(k){var x=dy[k],r=x.sess?x.clicks*100/x.sess:0;return [k.slice(5),f(x.sess),f(x.clicks),pc(x.clicks,x.sess),'<span class="cvb"><i style="width:'+Math.min(100,r*2)+'%"></i></span>']}));
html+='<h2>들어온 길(채널)</h2>'+tb(['채널','방문','참여','쿠팡 클릭','클릭률'],H(d.channels).map(function(x){return [CH[x.ch]||esc(x.ch),f(x.sess),pc(x.engaged,x.sess),f(x.clicks),pc(x.clicks,x.sess)]}));
var SN={'naver-blog':'네이버 블로그'},sr=H(d.sources),nb=sr.filter(function(x){return x.src==='naver-blog'})[0]||{src:'naver-blog',sess:0,clicks:0};sr=sr.slice(0,15);if(!sr.some(function(x){return x.src==='naver-blog'}))sr.push(nb);// 12-23 운영자: 네이버 블로그는 방문이 0이어도 줄을 보인다
html+='<h2>출처</h2>'+tb(['출처','방문','쿠팡 클릭'],sr.map(function(x){return [SN[x.src]||esc(x.src),f(x.sess),f(x.clicks)]}));
html+='<h2>캠페인(utm)</h2>'+tb(['출처 · 캠페인','방문','쿠팡 클릭'],H(d.campaigns).slice(0,15).map(function(x){return [esc((SN[x.src]||x.src)+' · '+x.camp),f(x.sess),f(x.clicks)]}));
html+='<h2>브랜드별 전환 <small>노출 = 그 브랜드 제품이 보인 페이지뷰, 클릭률 = 쿠팡 클릭 ÷ 노출</small></h2>'+((H(d.brands).length)?tb(['브랜드','노출','쿠팡 클릭','클릭률'],H(d.brands).slice(0,30).map(function(x){return [esc(x.brand),f(x.seen),f(x.clicks),pc(x.clicks,x.seen)]})):'<p class="note">12-03부터 쌓입니다.</p>');
html+='<h2>클릭 자리</h2>'+tb(['종류 · 자리','클릭'],H(d.clicks).slice(0,20).map(function(x){return [esc(x.kind+' · '+x.sub),f(x.n)]}));
html+='<h2>시청자 프로필별</h2>'+tb(['프로필','방문','쪽수','쿠팡 클릭'],H(d.profiles).slice(0,12).map(function(x){return [esc(x.prof),f(x.sess),f(x.pv),f(x.coupang)]}));
html+='<h2>댓글 많은 페이지</h2>'+tb(['페이지','댓글','필명 댓글'],(d.comments||[]).map(function(x){return [esc(x.slug.replace(/^h-/,'')),f(x.n),f(x.named)]}));
box.innerHTML=html+'<div id="kw"></div>';kw(H(d.campaigns))}).catch(function(){box.textContent='불러오지 못했습니다.'})}
// 12-02 운영자 "각 포스트를 다각도 키워드 별로도 트랙해서 애널리틱스에 넣고" + "애널리틱스 페이지에도 추가": 글 키워드(/post_tags.json) × 캠페인 방문·클릭
// 12-20 운영자 "이렇게까진 필요없어. 다른 소스랑 동일 하게 처리해": 페이스북 전용 칸 없앰 — 채널·출처·캠페인 표에서 다른 소스와 똑같이
function kw(camps){fetch('/post_tags.json').then(function(r){return r.json()}).then(function(T){var by={};camps.forEach(function(x){var k=String(x.camp||'').replace(/\.(reply|post|selflink)$/,'');var o=by[k]=by[k]||{s:0,c:0};o.s+=x.sess||0;o.c+=x.clicks||0});
var PL=window._kwp||'',A={},TS=0,TC=0;Object.keys(T).forEach(function(slug){var t=T[slug],m={s:0,c:0};(t.camps||[slug]).forEach(function(c){var o=by[c];if(o){m.s+=o.s;m.c+=o.c}});
if(PL&&((t.tags||{})['플랫폼']||['Threads']).indexOf(PL)<0)return;TS+=m.s;TC+=m.c;/* 12-05 운영자 "콜라겐 키워드가 왜 두편이야": 조회·방문 0인 글도 편수에 넣음(조회 평균은 조회 기록 있는 글만으로) *//* 12-05 운영자 "오메가 3 37편은 뭐야. 똑바로 세": 몰 방문·클릭은 Threads 글에서만 나오므로 '편'은 Threads 글 수, 유튜브·블로그·릴스는 '다른 채널' 칸으로 따로(전체 보기). 플랫폼 버튼을 누르면 그 채널 수 */var isT=((t.tags||{})['플랫폼']||['Threads']).indexOf('Threads')>=0;Object.keys(t.tags||{}).forEach(function(dim){(t.tags[dim]||[]).forEach(function(v){var k=dim+'|'+v,a=A[k]=A[k]||{dim:dim,v:v,n:0,o:0,vn:0,vw:0,s:0,c:0};if(PL||isT)a.n++;else a.o++;if(t.views&&(PL||isT)){a.vn++;a.vw+=t.views};/* 12-08 태그 검증: 조회 평균에 유튜브 조회가 섞여 낮게 나오던 것 → 세는 글(Threads)만 */a.s+=m.s;a.c+=m.c})})});
/* 12-08(나중) 운영자 "피밸류는 폐기하고. 그냥 편당 쿠팡 클릭 평균값을 지표로 사용해": 순열검정·판정 없앰, 글당 클릭 하나로 정렬 */
var ps=['','Threads','유튜브 쇼츠','유튜브 롱폼','블로그','인스타 릴스','페이스북'];
var h='<h2>글 키워드별 성적 <small>조회(Threads·유튜브 평균) + 몰 방문·쿠팡 클릭('+D+'일) · 편 = Threads 글 수(몰 방문·클릭은 Threads에서만 나옴, 플랫폼 버튼을 누르면 그 채널 글 수) · 타채널 = 유튜브·블로그·릴스 글 수 · 글당 = 클릭 ÷ 편 · 3편 미만은 흐리게 · 정렬 = 글당 클릭(3편 미만은 아래)</small></h2><p class="kwp">'+ps.map(function(p){return '<button type="button" data-p="'+p+'"'+(p===PL?' class="on"':'')+'>'+(p||'전체')+'</button>'}).join(' ')+'</p>';
['플랫폼','고민','대상','이야기 종류','발단 틀','근거 종류','성분·제품','제품군','게시 시간대'].forEach(function(dim){var rs=Object.keys(A).map(function(k){return A[k]}).filter(function(a){return a.dim===dim}).filter(function(a){return a.n>0||a.o>0}).sort(function(a,b){return ((a.n<3)-(b.n<3))||(b.c/(b.n||1e9)-a.c/(a.n||1e9))||(b.n-a.n)});var K_=dim==='성분·제품'?15:10;rs=rs.slice(0,K_);
if(!rs.length)return;h+='<h3>'+dim+'</h3>'+tb(['키워드','편'].concat(PL?[]:['타채널']).concat(['글당 클릭','클릭','방문','조회']),rs.map(function(a){var g=a.n<3?' style="opacity:.5"':'';return ['<span'+g+'>'+esc(a.v)+'</span>',f(a.n)].concat(PL?[]:[f(a.o)]).concat(['<b>'+(a.n?(Math.round(a.c*100/a.n)/100):'-')+'</b>',f(a.c),f(a.s),f(Math.round((a.vn?a.vw/a.vn:0)))])}))});
var K=document.getElementById('kw');K.innerHTML=h+'<style>.kwp button{padding:5px 10px;border-radius:999px;border:1.5px solid #141414;background:#fff;font-weight:700;margin:2px}.kwp button.on{background:#141414;color:#fff}</style>';
K.querySelectorAll('.kwp button').forEach(function(b){b.onclick=function(){window._kwp=b.dataset.p;kw(camps)}})}).catch(function(){})}
document.querySelectorAll('.per button').forEach(function(b){b.onclick=function(){D=+b.dataset.d;document.querySelectorAll('.per button').forEach(function(x){x.classList.toggle('on',x===b)});load()}});load()})();</script>"""


def rss_img(base: str, slug: str) -> str:
    og = slug if (Path(__file__).resolve().parent.parent / f"health/og/{slug}.png").exists() else "home"
    return f"{base}/og/{og}.png?v=1"


def rss_guide_html(base: str, g: dict, path: str) -> str:
    """12-02 네이버 권장: 이미지가 든 본문 전체. 가이드의 소개·기능성·고르는 법·주의사항."""
    li = lambda xs: "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in xs) + "</ul>"
    fn = [f"{f['text']} — 하루 {f['dose']}" if f.get("dose") else f["text"] for f in g.get("functions") or []]
    return (f'<p><img src="{esc(rss_img(base, g["slug"]))}" alt="{esc(g["name"])} 고르는 법" width="1200" height="630"></p>'
            f'<p>{esc(g.get("intro", ""))}</p>'
            + (f"<h3>식약처 인정 기능성·하루 섭취량</h3>{li(fn)}" if fn else "")
            + (f"<h3>고를 때 확인할 것</h3>{li(g['choose'])}" if g.get("choose") else "")
            + (f"<h3>섭취 시 주의사항</h3>{li(g['cautions'])}" if g.get("cautions") else "")
            + f'<p><a href="{esc(base)}/{esc(path)}">{esc(g["name"])} 제품 1알당 값 비교 보기</a></p>')


def rss_research_html(base: str, g: dict, eps: list) -> str:
    qs = "".join(f"<h3>{esc(rfix(e['question']))}</h3><p>{esc(e.get('answer', ''))}</p>"
                 + (f"<p>핵심 숫자: {esc(e['key'])}</p>" if e.get("key") else "") for e in eps)
    return (f'<p><img src="{esc(rss_img(base, g["slug"]))}" alt="{esc(g["name"])} 논문 정리" width="1200" height="630"></p>' + qs
            + f'<p><a href="{esc(base)}/research/{esc(g["slug"])}/">근거 논문 전체 보기</a></p>')


def rss_xml(c: dict, base: str, items: list) -> str:
    """RSS 2.0. items: (제목, 경로, 설명, YYYY-MM-DD[, 본문 HTML]). 최신순 50개. 본문은 content:encoded, 이미지는 enclosure."""
    from email.utils import format_datetime
    from datetime import datetime, timezone, timedelta
    def rfc(d: str) -> str:
        try:
            return format_datetime(datetime.strptime(d[:10], "%Y-%m-%d").replace(hour=9, tzinfo=timezone(timedelta(hours=9))))
        except ValueError:
            return format_datetime(datetime.now(timezone.utc))
    items = sorted(items, key=lambda x: x[3], reverse=True)[:50]
    def item(t, u, d, dt, html=""):
        img = ""
        if html:
            m = re.search(r'<img src="([^"]+)"', html)
            if m:
                img = f'<enclosure url="{m.group(1)}" type="image/png" length="0"/>'
        cont = f"<content:encoded><![CDATA[{html.replace(']]>', ']]&gt;')}]]></content:encoded>" if html else ""
        return (f"<item><title>{esc(t)}</title><link>{esc(base)}/{esc(u)}</link><guid isPermaLink=\"true\">{esc(base)}/{esc(u)}</guid>"
                f"<description>{esc(d)}</description>{cont}{img}<pubDate>{rfc(dt)}</pubDate></item>")
    body = "".join(item(*x) for x in items)
    last = rfc(items[0][3]) if items else rfc("")
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel>'
            f"<title>{esc(c['name'])}</title><link>{esc(base)}/</link><description>영양제 성분별 식약처 기능성·섭취량·주의사항 가이드와 논문 정리</description>"
            f'<language>ko</language><lastBuildDate>{last}</lastBuildDate><atom:link href="{esc(base)}/rss.xml" rel="self" type="application/rss+xml"/>'
            + body + "</channel></rss>")


def page(c: dict, cat: dict, title: str, body: str, path: str, desc: str, on: str = "", noindex: bool = False, ld: list | None = None,
         og_title: str | None = None, og_img: str = "home", ads: bool = True, og_type: str = "website", head: str = "", og_wh: tuple = (1200, 630), low_nav: bool = False) -> str:
    depth = path.count("/")
    up = "../" * depth
    base = c["url"].rstrip("/")
    canon = f"{base}/{path}"
    nav = [f'<a href="{up}" class="{"on" if on == "home" else ""}">홈</a>', f'<a href="{up}guide/" class="{"on" if on == "guide" else ""}">성분 가이드</a>',
           f'<a href="{up}shop/" class="{"on" if on == "shop" else ""}">전체 제품</a>']
    if cat.get("has_blog"):
        nav.insert(1, f'<a href="{up}blog/" class="{"on" if on == "blog" else ""}">건강 노트</a>')
    if cat.get("has_research"):
        nav.append(f'<a href="{up}research/" class="{"on" if on == "research" else ""}">논문 정리</a>')
    # 2026-11-29 외부 점검: 성분 10개를 한 줄에 넣다 휴대폰에서 잘림 → 상단은 홈·성분 가이드·논문 정리(·베스트)만, 성분은 가이드 허브·칩에서
    if cat.get("best_shown"):
        nav.append(f'<a href="{up}best/" class="{"on" if on == "best" else ""}">건강식품 베스트</a>')
    v = c.get("verification") or {}
    meta = "".join(f'<meta name="{n}" content="{esc(v[k])}">' for k, n in (("google", "google-site-verification"), ("naver", "naver-site-verification"), ("bing", "msvalidate.01")) if v.get(k))
    ad = c.get("adsense") or {}
    adsense_head = (f'<meta name="google-adsense-account" content="{esc(ad["client"])}"><script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(ad["client"])}" crossorigin="anonymous"></script>'
                    if ad.get("client") and not noindex and ads else "")  # 12-01: 구매 페이지(홈·가이드)는 광고 끔(아래 앵커 광고가 버튼을 가림·구매 집중)
    robots = '<meta name="robots" content="noindex,follow">' if noindex else '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">'
    lds = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in (ld or []))
    upd = esc(cat.get("updated") or "")
    sub = (f'<div class="wrap sub"><nav class="gn" aria-label="메뉴">{"".join(nav)}</nav><form class="hs" action="{up}search/" role="search">'
           '<input name="q" type="search" placeholder="제품·성분·논문 검색" aria-label="검색"></form></div>')
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}">{robots}<link rel="canonical" href="{esc(canon)}">
<meta property="og:type" content="{esc(og_type)}">{head}<meta property="og:site_name" content="{esc(c['name'])}"><meta property="og:title" content="{esc(og_title or title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{esc(canon)}"><meta property="og:locale" content="ko_KR"><meta property="og:image" content="{esc(base)}/og/{og_img}.png?v=2"><meta property="og:image:width" content="{og_wh[0]}"><meta property="og:image:height" content="{og_wh[1]}"><meta name="twitter:card" content="summary_large_image">
<meta name="color-scheme" content="light only"><meta name="theme-color" content="#FFFFFF">{meta}<link rel="alternate" type="application/rss+xml" title="김박사 건강몰" href="/rss.xml"><link rel="manifest" href="/manifest.webmanifest"><link rel="apple-touch-icon" href="/og/icon-192.png"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="건강몰">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23141414'/%3E%3Ctext x='32' y='44' font-size='32' text-anchor='middle' font-family='sans-serif' font-weight='800' fill='%23fff'%3E건%3C/text%3E%3C/svg%3E">
<style>{CSS}</style>{lds}{adsense_head}</head><body>
<header><div class="wrap"><div class="top"><a class="logo" href="{up}">{EMBLEM.format(px=30)}김박사 <span>건강몰</span></a><span class="tag">{esc(c['tagline'])}</span></div>
</div></header>{"" if low_nav else sub}
<style>/* 12-02 운영자 "가독성 개선": 위에 붙는 머리말은 로고 줄만, 메뉴·검색은 함께 스크롤 */
.sub{{padding-top:8px}}.sub .gn{{margin:0}}.hs{{margin:8px 0 4px}}.hs input{{width:100%;box-sizing:border-box;font-size:15px;padding:9px 12px;border:1px solid #ccc;border-radius:12px;background:var(--soft)}}</style>
<main class="wrap"><p class="disc">{esc(DISCLOSURE)}</p>
{body}</main>{sub if low_nav else ""}
<footer><div class="wrap"><p>{esc(DISCLOSURE)} 성분 가이드는 식약처가 인정한 기능성 문구와 공개된 섭취 시 주의사항을 옮겨 정리한 일반 정보이며, 의학적 진단·상담을 대신하지 않습니다. 질환이 있거나 의약품을 복용 중이라면 의사·약사와 먼저 상담하세요.
상품 목록은 쿠팡 검색·베스트 결과를 자동으로 가져온 것으로 추천·보증이 아니며, 건강기능식품 여부·함량·가격은 쿠팡 상품 페이지의 표시사항이 기준입니다{f" · 상품 갱신 {upd}(한국 시각)" if upd else ""}.</p>
<p><a href="{SITE}">김박사 월드</a> · <a href="{MALL}">김박사 몰(장보기)</a> · <a href="{YT}">유튜브 김박사 건강월드</a> · <a href="{up}about/">김박사 건강몰 소개</a></p></div></footer>{mall_track.snippet("health", [x["code"] for x in c.get("profiles") or []], c.get("profile_map") or {})}{PF_JS}{APP_JS}{UI_CSS}<script>window.HMG={json.dumps({g["slug"]: g["name"] for g in c.get("guides") or []}, ensure_ascii=False)};window.HMF={json.dumps(FOCUS, ensure_ascii=False)}</script>{UI_JS}</body></html>"""


def ad_slot(c: dict) -> str:
    """애드센스 인아티클 한 개(번호가 있을 때) → 없으면 애드핏 단위(번호가 있을 때) → 없으면 빈칸. 쿠팡 상품 줄과 붙지 않는 자리(주의사항 뒤)."""
    ad = c.get("adsense") or {}
    if ad.get("client") and ad.get("slot_in_article"):
        return (f'<div class="adbox"><ins class="adsbygoogle" style="display:block;text-align:center" data-ad-layout="in-article" data-ad-format="fluid" '
                f'data-ad-client="{esc(ad["client"])}" data-ad-slot="{esc(ad["slot_in_article"])}"></ins><script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></div>')
    if c.get("adfit_unit"):
        return (f'<div class="adbox"><ins class="kakao_ad_area" style="display:none;" data-ad-unit="{esc(c["adfit_unit"])}" data-ad-width="320" data-ad-height="100"></ins>'
                '<script async src="//t1.daumcdn.net/kas/static/ba.min.js"></script></div>')
    return ""


def gname(c: dict, slug: str) -> str:
    return next((g["name"] for g in c.get("guides") or [] if g["slug"] == slug), slug)


def profile_box(c: dict, g: dict) -> str:
    """시청자 프로필 상자(운영자 2026-11-24). 이 가이드를 쓰는 프로필마다 하나씩 만들고, 화면이 <html data-pf> 에 맞는 것만 보인다
    (영상 프로필이 없으면 성분 기본 프로필). 확인 순서 3단계 → 1분 자가 점검(약·음식·고르는 기준 → 정렬·거르기) → 같은 관심의 다음 가이드.
    상품 링크와 떨어진 위쪽 자리, 질병 효능 문장 없음(banned 검사)."""
    dflt = (c.get("guide_profile") or {}).get(g["slug"])
    out = []
    for pr in c.get("profiles") or []:
        if g["slug"] not in pr.get("guides", []) and pr["code"] != dflt:
            continue
        code = pr["code"]
        steps = "".join(f"<li>{esc(x)}</li>" for x in pr.get("steps") or [])
        nxt = "".join(f'<a class="{"cur" if s == g["slug"] else ""}" href="../{s}/" onclick="hmEv&&hmEv(\'pf-next\')">{esc(gname(c, s))}</a>' for s in pr.get("guides") or [])
        q = (f'<div class="pq" data-food="{esc(pr.get("food", "음식"))}"><p>1분 자가 점검 ① 지금 드시는 약이 있나요?</p><button data-q="1" data-a="y">예</button><button data-q="1" data-a="n">아니요</button>'
             f'<p>② {esc(pr.get("food", "음식"))}{"을" if (ord(pr.get("food", "음식")[-1]) - 0xAC00) % 28 else "를"} 자주 드시나요?</p><button data-q="2" data-a="y">예</button><button data-q="2" data-a="n">아니요</button>'
             '<p>③ 고를 때 가장 중요한 것은?</p><button data-q="3" data-a="dose">기준에 맞는 함량</button><button data-q="3" data-a="unit">1알당 값</button><button data-q="3" data-a="fast">빠른 배송</button>'
             '<div class="res"></div></div>')
        attr = ' data-def="1"' if code == dflt else " hidden"
        # 수요-공급 연결(운영자 2026-11-24 "어떤 조건·상황의 사람에게 어떤 조건·특성의 제품이 연결되는지"): 이런 분 → 고를 조건
        others = [o["name"] for o in c.get("guides") or [] if o["slug"] != g["slug"]]
        mine = lambda m: g["name"] in m["who"] + m["pick"] or not any(n in m["who"] + m["pick"] for n in others)  # 다른 성분만 말하는 줄은 그 가이드로(2026-11-26)
        mrows = "".join(f'<tr><td>{esc(m["who"])}</td><td>{esc(m["pick"])}</td></tr>' for m in pr.get("match") or [] if mine(m))
        mt = (f'<table class="pm"><thead><tr><th>이런 분이라면</th><th>이런 조건의 제품</th></tr></thead><tbody>{mrows}</tbody></table>') if mrows else ""
        out.append(f'<section class="pf" data-pf="{code}"{attr}><p class="pk" data-n="{esc(pr["name"])}">{esc(pr["name"])}에 관심 있다면</p>'
                   f'<h2>이 순서로 확인하세요</h2><ol>{steps}</ol>{mt}{q}<nav class="pn">같은 관심의 가이드 {nxt}</nav></section>')
    return "".join(out)


def profile_next(c: dict, g: dict) -> str:
    """진열 아래 '같은 관심의 다음 가이드' 한 줄(체류 늘리기). 프로필마다 하나, 화면이 맞는 것만 보인다."""
    dflt = (c.get("guide_profile") or {}).get(g["slug"])
    out = []
    for pr in c.get("profiles") or []:
        gs = pr.get("guides") or []
        if g["slug"] not in gs and pr["code"] != dflt:
            continue
        rest = [s for s in gs if s != g["slug"]]
        if not rest:
            continue
        i = (gs.index(g["slug"]) + 1) % len(gs) if g["slug"] in gs else 0
        nx = gs[i] if gs[i] != g["slug"] else rest[0]
        attr = ' data-def="1"' if pr["code"] == dflt else " hidden"
        out.append(f'<p class="pnext" data-pf="{pr["code"]}"{attr}>{esc(pr["name"])}, 다음으로 볼 것: '
                   f'<a href="../{nx}/" onclick="hmEv&&hmEv(\'pf-next2\')">{esc(gname(c, nx))} 고르는 법 ›</a></p>')
    return "".join(out)


# 11-30 운영자 "건강몰 앱 설치 기능도 추가": 홈 화면 설치(웹앱). 안드로이드·데스크톱 크롬은 설치 창, 아이폰 사파리는 '공유 → 홈 화면에 추가' 안내.
# 이미 설치해 연 화면(standalone)·한 번 닫은 사람(localStorage hm_app_x)에게는 버튼을 안 보인다. 서비스 워커는 오프라인 안내용(HTML 은 항상 새로).
# 12-14 수익성 평가 ③: 앱 안 브라우저(Threads 등)에서 3초 뒤 뜨는 '크롬으로 열기' 상자가 /p/ 첫 화면 제품을 가림(7일 세션 243 중 219번 뜸, 크롬 열기 2·설치 1) → /p/ 에서는 띄우지 않음
APP_JS = r"""<style>#hmapp{position:fixed;left:10px;right:10px;top:10px;z-index:2147483647;max-width:520px;margin:0 auto;background:#141414;color:#fff;border-radius:14px;padding:10px 12px;display:flex;gap:10px;align-items:center;box-shadow:0 8px 24px rgba(0,0,0,.3);font-size:15px;line-height:1.4}
#hmapp[hidden]{display:none!important}#hmapp button{touch-action:manipulation;cursor:pointer;-webkit-tap-highlight-color:transparent}
#hmapp-b{background:#00704A;color:#fff;border:0;border-radius:10px;padding:10px 14px;font-weight:800;font-size:15px;white-space:nowrap}
#hmapp-x{background:none;border:0;color:#ddd;font-size:24px;line-height:1;padding:8px 10px;min-width:44px;min-height:44px}</style>
<div id="hmapp" hidden role="dialog" aria-label="앱 설치"><img src="/og/icon-192.png" width="36" height="36" alt="" style="border-radius:8px;flex:none"><span id="hmapp-t" style="flex:1">김박사 건강몰을 앱처럼 홈 화면에 두기</span>
<button id="hmapp-b" type="button">설치</button><button id="hmapp-x" type="button" aria-label="닫기">×</button></div>
<script>(function(){try{
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(function(){});
var S=(window.matchMedia&&matchMedia('(display-mode: standalone)').matches)||navigator.standalone;if(S)return;
var ls=function(k,v){try{return v===undefined?localStorage.getItem(k):localStorage.setItem(k,v)}catch(e){return null}};
var box=document.getElementById('hmapp'),b=document.getElementById('hmapp-b'),x=document.getElementById('hmapp-x'),t=document.getElementById('hmapp-t'),E=window.hmEv||function(){},ev=null;
var ua=navigator.userAgent||'',ios=/iPhone|iPad|iPod/.test(ua),and=/Android/.test(ua),inapp=/KAKAOTALK|Instagram|FBAN|FBAV|Barcelona|NAVER|Line\/|DaumApps|everytimeApp|; wv\)/.test(ua);
function show(m){if(ls('hm_app_x'))return;box.hidden=false;E(m)}
function hide(){box.hidden=true}
function on(el,f){el.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();f()})}
on(x,function(){hide();ls('hm_app_x','1');E('app-close')});
// 12-01 운영자 "앱 설치 버튼 안돼 / 꺼지는 버튼도 안 눌려": 아래쪽에 두면 광고(앵커)에 가려 눌리지 않음 → 위쪽·최상단 레이어, 버튼 터치 영역 44px
// 카톡·인스타·Threads 안의 브라우저는 설치를 못 함 → 크롬/사파리로 열기 안내
on(b,function(){
 if(ev){ev.prompt();ev.userChoice.then(function(r){E(r&&r.outcome==='accepted'?'app-install':'app-dismiss');hide();ev=null});return}
 if(inapp&&and){E('app-open-chrome');location.href='intent://'+location.host+location.pathname+location.search+'#Intent;scheme=https;package=com.android.chrome;end';return}
 if(inapp&&ios){t.textContent='오른쪽 위 ⋯ 또는 공유 → \'Safari로 열기\' 후 홈 화면에 추가하세요';b.hidden=true;E('app-inapp-ios');return}
 if(ios){t.textContent='아래 공유 버튼(□↑) → \'홈 화면에 추가\'를 누르세요';b.hidden=true;E('app-ios');return}
 t.textContent='브라우저 메뉴(⋮) → \'앱 설치\' 또는 \'홈 화면에 추가\'를 누르세요';b.hidden=true;E('app-menu')});
window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();ev=e;b.hidden=false;t.textContent='김박사 건강몰을 앱처럼 홈 화면에 두기';show('app-show')});
window.addEventListener('appinstalled',function(){hide();E('app-installed')});
if(inapp&&location.pathname.indexOf('/p/')===0){}else if(inapp){t.textContent=and?'크롬에서 열면 앱으로 설치할 수 있어요':'사파리에서 열면 홈 화면에 둘 수 있어요';b.textContent=and?'크롬으로 열기':'방법 보기';setTimeout(function(){show('app-show-inapp')},3000)}
else if(ios){setTimeout(function(){show('app-show-ios')},3000)}
else if(and){setTimeout(function(){if(!ev)show('app-show-menu')},6000)}
}catch(e){}})();</script>"""

PF_JS = r"""<script>(function(){try{var pf=document.documentElement.getAttribute('data-pf')||'-',E=window.hmEv||function(){};
var bx=document.querySelectorAll('[data-pf]:not(html)'),has=0;bx.forEach(function(b){if(b.getAttribute('data-pf')===pf)has=1});
if(has)bx.forEach(function(b){b.hidden=b.getAttribute('data-pf')!==pf;if(!b.hidden&&b.classList.contains('pf')){var k=b.querySelector('.pk');if(k)k.textContent='영상에서 오셨네요 · '+k.getAttribute('data-n')}});
var grid=document.querySelector('#items ~ .grid'),cards=grid?[].slice.call(grid.children):[];
function sortBy(m){if(!grid)return;cards.forEach(function(c){c.classList.toggle('hide',m==='fast'&&c.getAttribute('data-rk')!=='1')});
var l=cards.slice();if(m==='unit')l.sort(function(a,b){var x=+a.getAttribute('data-per')||1e9,y=+b.getAttribute('data-per')||1e9;return x-y});
l.forEach(function(c){grid.appendChild(c)});document.querySelectorAll('.sortbar button').forEach(function(b){b.classList.toggle('on',b.getAttribute('data-m')===m)})}
document.querySelectorAll('.sortbar button').forEach(function(b){b.addEventListener('click',function(){var m=b.getAttribute('data-m');sortBy(m);E('sort-'+m)})});
document.querySelectorAll('.pq').forEach(function(q){var A={},r=q.querySelector('.res'),food=q.getAttribute('data-food');
q.querySelectorAll('button').forEach(function(b){b.addEventListener('click',function(){var n=b.getAttribute('data-q'),a=b.getAttribute('data-a');A[n]=a;
q.querySelectorAll('button[data-q="'+n+'"]').forEach(function(x){x.classList.toggle('on',x===b)});E('q'+n+'-'+a);
var t=[];if(A[1]==='y')t.push('드시는 약이 있다면 <a href="#cautions">섭취 시 주의사항</a>을 먼저 보고 의사·약사와 상담하세요.');
if(A[2]==='y')t.push(food+'(으)로 들어오는 양이 있으니, 함께 생각해 1일 섭취량 기준 범위 안에서 고르세요.');if(A[2]==='n')t.push('음식으로 들어오는 양이 적다면, 먼저 식단을 늘려 보고 보충은 1일 섭취량 기준 범위 안인지 확인하세요.');
if(A[3]){sortBy(A[3]==='dose'?'base':A[3]);t.push(A[3]==='dose'?'<a href="#fn">식약처 기준 표</a>의 1일 섭취량과 상품 표시사항의 함량을 비교하세요.':A[3]==='unit'?'아래 제품을 1알당 값이 낮은 순으로 바꿔 두었습니다.':'아래 제품을 로켓배송만 남겨 두었습니다.');if(A[3]!=='dose'){var it=document.getElementById('items');if(it)setTimeout(function(){it.scrollIntoView({behavior:'smooth'})},600)}
t.push('<a class="btn" href="#items">제품 비교 보기 ↓</a>')}
if(A[1]&&A[2]&&A[3]&&!q.dataset.done){q.dataset.done=1;E('quiz-done')}r.innerHTML=t.join('<br>');r.classList.toggle('on',t.length>0)})})});
}catch(e){}})();</script>"""



def compare_box(c: dict, g: dict) -> str:
    """라벨 검산 비교표(11-30 제미나이 사업 점검 MVP: 마그네슘·유산균·오메가3 × 5개, 쿠팡 자동 진열보다 '방문할 이유').
    health.yaml guides[].compare = {date: 'YYYY-MM-DD', rows: [{name, kind(국내 건기식|해외직구), form, meets(충족|미달|참고), daily, memo, url}]}.
    뒷면 표시사항·산술값만 — 효능·순위·추천 낱말 없음(check() 의 banned 가 본문 전체를 본다). 비어 있으면 아무것도 안 그린다."""
    cp = g.get("compare") or {}
    rows = cp.get("rows") or []
    if not rows:
        return ""
    tr = "".join(
        f'<tr><td>{esc(r["name"])}<br><small>{esc(r.get("kind", ""))}</small></td><td>{esc(r.get("form", ""))}</td>'
        f'<td>{esc(r.get("meets", ""))}</td><td>{esc(r.get("daily", ""))}</td><td>{esc(r.get("memo", ""))}</td>'
        f'<td>{f"""<a href="{esc(r["url"])}" rel="sponsored nofollow noopener" target="_blank" data-sub="c-{g["slug"]}">쿠팡 보기</a>""" if r.get("url") else ""}</td></tr>'
        for r in rows)
    return (f'<h2 id="compare">뒷면 표시사항 비교표 <small>{esc(cp.get("date", ""))} 기준</small><span class="ad">광고</span></h2>'
            '<p class="note">제품 뒷면 표시사항을 옮겨 적고 산술로 나눈 객관적 수치 비교이며, 추천·보증이 아닙니다. 가격은 기준일 값이라 바뀔 수 있습니다. '
            '쿠팡 링크는 쿠팡 파트너스 활동의 일환으로 수수료를 제공받습니다.</p>'
            '<div class="tw"><table class="cmp"><thead><tr><th>제품</th><th>핵심 원료·형태</th><th>식약처 1일 기준</th><th>1일 참고 비용</th><th>뒷면 메모</th><th>확인</th></tr></thead>'
            f'<tbody>{tr}</tbody></table></div>')

# ---------- 전체 제품(12-02 운영자 "제품 하나도 안 늘었는데") ----------
# 운영자가 모아 둔 쿠팡 파트너스 링크 목록(v159 → health/shop.json)을 분류별로 진열한다. 이름·브랜드·제형만, 효능 문구 없음.
SHOP = Path(__file__).resolve().parent.parent / "health/shop.json"


IMGS = Path(__file__).resolve().parent.parent / "health/shop_images.json"


def load_imgs() -> dict:
    try:
        return {k: v for k, v in json.loads(IMGS.read_text(encoding="utf-8")).items() if v.get("image")}
    except Exception:
        return {}


def with_img(p: dict, im: dict) -> dict:
    """12-02 운영자 "제품 이미지 찾아서 넣어": 목록 제품에 쿠팡 검색에서 찾은 같은 제품의 사진·가격을 붙인다(링크는 그대로)."""
    x = im.get(p.get("url"))
    return {**p, "image": x["image"], "price": x.get("price") or 0, "rocket": x.get("rocket", False)} if x and not p.get("image") else p


def load_shop(path: Path = SHOP) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"groups": []}
    im = load_imgs()
    for g in d.get("groups") or []:
        for i in g["ingredients"]:
            i["items"] = [with_img(p, im) for p in i["items"]]
    return d


def shop_card(p: dict) -> str:
    if p.get("image"):
        return card(p)
    sub = " · ".join(x for x in (p.get("brand"), p.get("form")) if x)
    # 12-08 운영자 "너무 시각적으로 구려": 사진 없는 카드가 옆 카드와 높이가 안 맞고 위가 텅 비었음 → 사진 자리에 브랜드 이름
    bn = brand_of(p)
    return (f'<a class="card sc" data-br="{esc(bn)}" href="{esc(p["url"])}" rel="sponsored nofollow noopener" target="_blank">'
            f'<div class="im ph"><span>{esc(bn if bn != "기타" else (p.get("form") or "제품"))}</span></div><div class="b"><div class="n">{esc(p["name"])}</div>{f"<div class=sb>{esc(sub)}</div>" if sub else ""}<div class="go">쿠팡 가격·성분표 ›</div></div></a>')


SHOP_CSS = ("<style>.row,h2.sec,section.ing{scroll-margin-top:84px}.sc .b{padding:12px}.im.ph{background:var(--soft)}.im.ph span{font-size:15px;font-weight:800;color:var(--muted);text-align:center;padding:0 10px}.sc .n{padding-right:38px}.sc .sb{font-size:12px;color:var(--muted);margin:4px 0}.sg{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}"
            ".sg a{display:block;padding:14px;border-radius:14px;background:var(--soft);text-decoration:none;color:inherit}.sg b{display:block;font-size:16px}.sg small{color:var(--muted)}"
            ".ing h3{font-size:16px;margin:18px 0 6px}.ing h3 small{font-weight:500;color:var(--muted);font-size:12px;margin-left:6px}</style>")


def shop_for_guide(shop: dict, g: dict) -> list[dict]:
    """가이드 성분과 이름·별칭이 맞는 목록 제품(같은 링크는 한 번)."""
    ms = [m.lower() for m in (g.get("match") or [g.get("name", "")]) if m]
    out, seen = [], set()
    for grp in shop.get("groups") or []:
        for ing in grp["ingredients"]:
            hay = " ".join([ing["name"], *ing.get("aliases", [])]).lower()
            if any(m in hay for m in ms):
                for p in ing["items"]:
                    if p["url"] not in seen:
                        seen.add(p["url"]); out.append(p)
    return out


def shop_pages(c: dict, cat: dict, w, lastmod: dict, today: str) -> int:
    shop = load_shop()
    gs = shop.get("groups") or []
    if not gs:
        return 0
    disc = '<p class="note">김박사가 모아 둔 쿠팡 목록이며 추천·보증이 아닙니다(해외 직구 포함 — 국내 건강기능식품 표시가 없을 수 있음). 함량·섭취량은 상품 페이지 표시사항에서 확인하세요.</p>'
    n_all = len({p["url"] for g in gs for i in g["ingredients"] for p in i["items"]})
    tiles = '<div class="sg">' + "".join(
        f'<a href="{g["slug"]}/"><b>{esc(g["name"])}</b><small>성분 {len(g["ingredients"])}종 · 제품 {sum(len(i["items"]) for i in g["ingredients"])}개</small></a>' for g in gs) + "</div>"
    w("shop/index.html", page(c, cat, f"영양제 전체 제품 | {c['name']}", f'<p class="crumb"><a href="../">홈</a> › 전체 제품</p><h1 class="t">영양제 전체 제품<span class="ad">광고</span></h1>'
                              f'<p class="lead">분류 {len(gs)}개 · 제품 {n_all}개. 분류를 고르면 성분별로 모아 보여 드립니다.</p>{disc}{tiles}{SHOP_CSS}',
                              "shop/", f"비타민·미네랄·장 건강·눈·혈관·관절 등 영양제 {n_all}개를 분류·성분별로 모았습니다.", "shop"))
    lastmod["shop/"] = today
    for g in gs:
        chips = '<nav class="chips">' + "".join(f'<a href="#i{k}">{esc(i["name"])}</a>' for k, i in enumerate(g["ingredients"])) + "</nav>"
        secs = "".join(f'<section class="ing" id="i{k}"><h3>{esc(i["name"])}<small>{esc(", ".join(i.get("aliases", [])[:3]))}</small></h3>'
                       f'<div class="grid" data-sub="s-{g["slug"]}">{"".join(shop_card(p) for p in i["items"])}</div></section>' for k, i in enumerate(g["ingredients"]))
        other = '<h2>다른 분류</h2><nav class="chips">' + "".join(f'<a href="../{o["slug"]}/">{esc(o["name"])}</a>' for o in gs if o["slug"] != g["slug"]) + "</nav>"
        w(f"shop/{g['slug']}/index.html", page(c, cat, f"{g['name']} 영양제 제품 | {c['name']}",
                                              f'<p class="crumb"><a href="../../">홈</a> › <a href="../">전체 제품</a> › {esc(g["name"])}</p><h1 class="t">{esc(g["name"])} 영양제<span class="ad">광고</span></h1>{disc}{chips}{secs}{other}{SHOP_CSS}',
                                              f"shop/{g['slug']}/", f"{g['name']} 영양제 제품을 성분별로 모았습니다.", "shop"))
        lastmod[f"shop/{g['slug']}/"] = today
    return n_all


# ---------- 글 맞춤 제품(12-02 운영자 "딱 그 포스트에서 말한 맥락의 제품들이 나오면 좋겠어") ----------
PICKS = Path(__file__).resolve().parent.parent / "health/post_picks.json"
# 12-02 운영자 "그래도 포스트에서 얘기한 맥락과 기준들과 그에 맞는 제품들을 찾아볼 수 있게": 글 맞춤 페이지를 홈 고민 칸·홈 목록·/p/ 목록에서 찾게.
# 12-03 운영자 "괜찮은거 같으면 몰에 추가하고 알아서 올려" + "운동기구 건강보조기구 의료보조기구 등등도 정규 제작에": 기구 글(post_picks kind=tool)은 '운동·건강 도구' 칸 — 영양제 고민 칸과 따로.
# 12-03 운영자 "화장품류 유아및 성인용 두뇌발달 장난감 및 교구 등 건강과 관련된 모든 제품군으로 확정": 영양제 밖 제품 글은 kind 로 칸을 정함
KIND_TILE = {"tool": "exercise", "beauty": "beauty", "toy": "toy", "food": "food", "life": "life", "study": "study"}  # 12-03 "식품류로도 확장": food
KIND_NOTE = {"exercise": "아픈 곳이 있거나 병원에 다니신다면 운동 전에 의사와 상의하세요.",
             "beauty": "피부에 이상이 생기면 쓰지 마시고, 피부에 병이 있으시면 전문가와 상의하세요.",
             "food": "일반 식품입니다. 드시는 약이 있거나 식사 조절 중이시면 의사와 상의하세요.",
             "life": "생활 속 도구입니다. 아픈 곳이 있거나 병원에 다니신다면 의사와 상의하세요.",
             "study": "공부 방법을 다룬 연구 결과입니다. 결과는 사람마다 다를 수 있습니다.",
             "toy": "아이 나이에 맞는 사용 연령과 KC 인증 표시가 있는 제품을 고르시고, 36개월 미만 아이에게는 작은 부품이 없는 것을 고르세요."}
KIND_LAB = {"tool": ("exercise", "운동·건강 도구"), "beauty": ("beauty", "피부·화장품"), "toy": ("toy", "놀이·교구"), "food": ("food", "식품·먹거리"), "life": ("life", "생활용품·습관"), "study": ("study", "교육·학습")}
POST_TILE = [(r"^band-|pedometer|foam-?roll", "exercise"), (r"lutein|zeaxanthin|areds|eye", "eye"), (r"omega3|coq10|fish", "heart"), (r"probiotic|gut", "gut"),
             (r"glucosamine|curcumin|collagen|vitd|ca-fe-mg|calcium|joint", "joint"), (r"milk-thistle|liver", "liver"),
             (r"vitamin-c|vitc", "vitamins"), (r"magnesium|mg-", "minerals"), (r"theanine|sleep|gaba", "brain"),
             (r"sawpalmetto|saw-palmetto", "men-women"), (r"ginseng|ginsenoside", "aging"), (r"creatine|protein|whey", "protein")]


def post_list() -> list[tuple[str, dict, str]]:
    """글 맞춤 페이지 목록(최신 먼저): (slug, 기록, 홈 고민 칸)."""
    try:
        picks = json.loads(PICKS.read_text(encoding="utf-8"))
    except Exception:
        return []
    out = []
    for slug, d in picks.items():
        if re.fullmatch(r"[a-z0-9-]{3,60}", slug) and d.get("items"):
            out.append((slug, d, KIND_TILE.get(d.get("kind")) or next((t for rx, t in POST_TILE if re.search(rx, slug)), "")))
    return out[::-1]


def find_words(slug: str, d: dict) -> str:
    """찾기 상자가 맞춰 볼 말: 제목·찾는 말(q)·kw·미리보기 그림 두 줄·기준·한 줄 기준."""
    ws = [d.get("title", ""), d.get("q", ""), d.get("kw", ""), d.get("point", ""), *(d.get("og") or []),
          *(f'{c.get("k", "")} {c.get("v", "")}' for c in d.get("crit") or [])]
    return " ".join(w for w in ws if w)


def find_q(d: dict) -> str:
    """영상·릴스에서 '프로필 링크 → 김박사 몰에서 ○○ 검색'으로 안내할 말(post_picks q, 없으면 미리보기 그림 첫 줄·kw)."""
    return d.get("q") or (d.get("og") or [""])[0] or d.get("kw") or d.get("title", "").split(",")[0]


# 12-03 운영자 "쇼츠나 릴스처럼 링크 안 눌리는 경우엔 바이오 링크로 유도하고 거기서 뭘 검색해야 방금 본 케이스를 찾을 수 있는지 안내":
# 홈 맨 위 찾기 상자 — 글 맞춤 페이지·성분 가이드를 단어로 찾음(띄어쓰기·대소문자 무시, ?q= 로 바로 찾기)
# 2027-01-02 운영자 "알아서 처리"(대문 "글·영상에서 본 제품" 칸 승인): 영상·네이버·인스타에서 대문으로 온 분이 찾기 전에 바로 누르는 칸.
# health/seen.json 을 새 영상이 나갈 때 고친다(앞이 최신, 8개까지).
def seen_box(posts) -> str:
    f = ROOT / "health/seen.json"
    dd = {s_ for s_, _, _ in posts}
    xs = [x for x in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else []) if x["slug"] in dd][:8]
    if not xs:
        return ""
    return ('<section class="sn" id="seen"><h2>글·영상에서 본 제품</h2><div class="sng">'
            + "".join(f'<a href="p/{x["slug"]}/">{esc(x["label"])}<small>제품 보기</small></a>' for x in xs)
            + '</div><style>.sn{margin:14px 0 6px}.sn h2{margin:0 0 8px;font-size:19px}.sng{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}'
              '@media(min-width:720px){.sng{grid-template-columns:repeat(4,minmax(0,1fr))}}'
              '.sng a{display:block;padding:11px 12px;border-radius:12px;border:1.5px solid #00704A;background:#fff;color:#141414;text-decoration:none;font-weight:800;font-size:15px;line-height:1.35;word-break:keep-all}'
              '.sng small{display:block;margin-top:3px;font-weight:600;font-size:13px;color:#00704A}</style></section>')


def find_box(posts, guides) -> str:
    ix = [{"t": d["title"], "w": find_words(s_, d), "u": f"p/{s_}/", "n": len(d["items"])} for s_, d, _ in posts]
    ix += [{"t": f'{g["name"]} 성분 가이드', "w": g["name"] + " " + str(g.get("aka") or ""), "u": f'guide/{g["slug"]}/', "n": 0} for g in guides if g.get("slug") and g.get("name")]
    return ('<section class="fd" id="find"><h2>영상·글에서 보신 제품 찾기</h2><p class="fs">영상에서 말씀드린 단어를 넣으시면 그 기준대로 정리한 페이지가 나옵니다.</p>'
            '<form class="fdf" role="search" onsubmit="return false"><input id="fdq" type="search" placeholder="예: 글루타치온, 만보기, 선크림" aria-label="찾을 단어" enterkeyhint="search" autocomplete="off"></form>'
            '<ol class="fdr" id="fdr" aria-live="polite"></ol>'
            f'<script type="application/json" id="fdix">{json.dumps(ix, ensure_ascii=False).replace("</", "<\\/")}</script>'
            '<style>.fd{margin:14px 0 6px;padding:14px 16px;border-radius:16px;border:1.5px solid #d6d6d6;background:#fff}.fd h2{margin:0 0 2px;font-size:19px}'
            '.fs{margin:0 0 8px;color:var(--muted);font-size:13px}.fdf input{width:100%;box-sizing:border-box;font-size:17px;padding:11px 12px;border-radius:10px;border:1.5px solid #888}'
            '.fdr{list-style:none;margin:8px 0 0;padding:0}.fdr li{margin:6px 0}.fdr a{display:block;padding:10px 12px;border-radius:10px;background:var(--soft);text-decoration:none;color:inherit;font-weight:700}'
            '.fdr small{display:block;font-weight:400;color:var(--muted)}</style>'
            '<script>(function(){var ix=JSON.parse(document.getElementById("fdix").textContent),q=document.getElementById("fdq"),r=document.getElementById("fdr");'
            'function n(x){return(x||"").toLowerCase().replace(/[\\s·,()\\-]/g,"")}'
            'function go(){var v=q.value.trim();r.innerHTML="";if(!v)return;var ts=v.split(/\\s+/).map(n).filter(Boolean),hit=ix.filter(function(x){var h=n(x.t+" "+x.w);return ts.every(function(t){return h.indexOf(t)>=0})});'
            'if(!hit.length){r.innerHTML="<li>찾는 페이지가 없습니다. 다른 단어로 넣어 보시거나 아래 고민 칸을 눌러 보세요.</li>";return}'
            'hit.slice(0,8).forEach(function(x){var li=document.createElement("li"),a=document.createElement("a");a.href=x.u;a.textContent=x.t;if(x.n){var s=document.createElement("small");s.textContent="기준에 맞는 제품 "+x.n+"개";a.appendChild(s)}li.appendChild(a);r.appendChild(li)})}'
            'q.addEventListener("input",go);try{var u=new URLSearchParams(location.search).get("q");if(u){q.value=u;go();document.getElementById("find").scrollIntoView()}}catch(e){}})();</script></section>')


def post_link(slug: str, d: dict, up: str = "") -> str:
    ck = [c for c in d.get("crit") or [] if c.get("k") != "연구 조건"][:2]
    return (f'<a class="pk" href="{up}p/{slug}/"><b>{esc(d["title"])}</b><span>{esc(d.get("point", ""))}</span>'
            + (f'<ul>{"".join(f"<li><b>{esc(x["k"])}</b> {esc(x["v"])}</li>" for x in ck)}</ul>' if ck else "") + f'<em>기준에 맞는 제품 {len(d["items"])}개 보기 ›</em></a>')


POST_CSS = ('<style>.pks{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:10px;margin:6px 0 10px}'
            'a.pk{display:block;padding:14px;border-radius:14px;border:1.5px solid #d6d6d6;background:#fff;text-decoration:none;color:inherit}'
            'a.pk b{display:block;font-size:16px;line-height:1.35}a.pk span{display:block;margin-top:4px;font-size:14px;color:#00704A;font-weight:700;line-height:1.45}'
            'a.pk ul li b{display:inline;font-size:13px;margin-right:4px;color:#141414}a.pk ul{margin:6px 0 0;padding-left:18px;font-size:13px;color:var(--muted);line-height:1.5}a.pk em{display:block;margin-top:8px;font-style:normal;font-size:13px;font-weight:800}'
            '.qpp:empty{display:none}.qpp>p{margin:10px 0 4px;font-size:13px;font-weight:800;color:var(--muted)}</style>')


# 12-02 운영자 "공유버튼 만들어줘 외부": 글 맞춤 페이지 공유 — 휴대폰은 기본 공유창(카카오톡·문자·Threads 등), 아니면 링크 복사·Threads·페이스북·X.
# 공유 주소는 utm 을 떼고 utm_source=share 를 붙여 몰 분석에서 공유로 들어온 방문을 따로 센다.
SHARE_CSS = (".shr{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 14px}.shr button,.shr a{flex:none;padding:7px 10px;border-radius:999px;border:1.5px solid #141414;background:#fff;"
             "font-size:13px;font-weight:700;color:#141414;text-decoration:none;cursor:pointer}.shr .s0{background:#141414;color:#fff}.shr .s6{background:#FEE500;border-color:#FEE500;color:#191919}.shr .ok{border-color:#00704A;color:#00704A}")
SHARE_JS = r"""<script>(function(){var E=window.hmEv||function(){};var u=location.origin+location.pathname+'?utm_source=share&utm_medium=web&utm_campaign='+encodeURIComponent((new URLSearchParams(location.search).get('utm_campaign'))||location.pathname.split('/')[2]||'p');
var t=((document.querySelector('.pt')||{}).textContent||document.title).replace(/광고\s*$/,'').trim(),pp=((document.querySelector('.pp')||{}).textContent||'').trim();
document.querySelectorAll('.shr').forEach(function(b){var e=encodeURIComponent;
var nat=function(el){if(navigator.share){navigator.share({title:t,text:(pp||t)+' — 김박사 건강몰',url:u}).catch(function(){})}else{cp(el)}};
var s0=b.querySelector('.s0');if(s0)s0.onclick=function(){E('share','native');nat(this)};
var s1=b.querySelector('.s1');if(s1)s1.onclick=function(){E('share','copy');cp(this)};
var s6=b.querySelector('.s6');if(s6){var K=s6.getAttribute('data-k'),ku=u.replace('utm_medium=web','utm_medium=kakao');
var ld=function(){return new Promise(function(res,rej){var ok=function(){try{if(!Kakao.isInitialized())Kakao.init(K);res(Kakao)}catch(x){rej(x)}};if(window.Kakao&&Kakao.Share)return ok();
var sc=document.createElement('script');sc.src='https://t1.kakaocdn.net/kakao_js_sdk/2.8.3/kakao.min.js';sc.crossOrigin='anonymous';sc.onload=ok;sc.onerror=rej;document.head.appendChild(sc)})};
s6.addEventListener('pointerdown',function(){ld().catch(function(){})},{once:true});
s6.onclick=function(){var el=this;E('share','kakao');ld().then(function(Kk){Kk.Share.sendScrap({requestUrl:ku})}).catch(function(){nat(el)})}}

});
function cp(el){var done=function(){var o=el.textContent;el.textContent='복사했습니다';el.classList.add('ok');setTimeout(function(){el.textContent=o;el.classList.remove('ok')},1800)};
if(navigator.clipboard){navigator.clipboard.writeText(u).then(done,function(){prompt('이 주소를 복사하세요',u)})}else{prompt('이 주소를 복사하세요',u)}}})()</script>"""


KAKAO_KEY = ""  # health.yaml kakao_js_key(공개값, 카카오 개발자 앱 JavaScript 키). main()이 채운다


def share_bar(save: bool = True) -> str:
    """12-15 운영자 "카톡으로 보내기": 키가 있으면 맨 앞에 카카오톡 버튼(SDK는 누를 때만 불러옴, 실패하면 기본 공유창)."""
    kk = f'<button type="button" class="s6" data-k="{esc(KAKAO_KEY)}">카톡으로 보내기</button>' if KAKAO_KEY else ""
    sv = '<button type="button" class="s5">☆ 이 글 저장</button>' if save else ""
    return f'<div class="shr">{kk}{sv}<button type="button" class="s0">공유하기</button><button type="button" class="s1">링크 복사</button></div>'


def brand_rank() -> list[str]:
    """ops tools/hw_brand_rank.py 가 쓰는 전환율 높은 브랜드 순서(이름만)."""
    try:
        return [str(b) for b in json.loads((PICKS.parent / "brand_rank.json").read_text(encoding="utf-8")).get("brands") or []]
    except Exception:
        return []


def order_items(items: list, rank: list | None = None, ok=None) -> list:
    """12-03 운영자 "전환율이 높은 브랜드가 있으면 먼저 올리고 정보가 없을땐 가격 낮은순 노출": 순위 브랜드 → 가격 낮은 순(가격 없는 것 맨 뒤).
    12-08 독립 수익성 평가 반영(운영자 "평가 받고 반영해"): 맨 위 두 칸이 가격·그림 없는 항목·기준 안 맞는 제품이던 것(크레아틴 1번이 알파GPC)
      → ① 가격 있는 것 먼저 ② 1알(1회분)값이 같은 페이지 중앙값의 3배 넘는 판매처는 뒤로 ③ 제품명에 맞는 기준(✓) 많은 순 ④ 그 안에서 전환율 브랜드 ⑤ 1알값·가격 낮은 순."""
    pos = {b: i for i, b in enumerate(brand_rank() if rank is None else rank)}
    up = {id(p): unit_price(p) for p in items}
    us = sorted(v for v in up.values() if v)
    med = us[len(us) // 2] if len(us) >= 3 else None
    def key(p):
        pr = p.get("price") or 0
        u = up[id(p)]
        return (not pr > 0, bool(med and u and u > 3 * med), -len(ok(p)) if ok else 0, pos.get(brand_of(p), len(pos)), u or pr, pr)
    return sorted(items, key=key)


DISC_RX = re.compile(r"쿠팡\s?파트너스|수수료를 제공|일정액의 수수료|https?://")


def liver_note(items) -> str:
    """12-23 독립 검증: 유럽 의약품청 강황 단행본(EMA/HMPC 2018)은 간 질환·담석·담도 막힘이면 권하지 않음(PMC13312837 에 인용), 드물게 간 손상 보고(PMID 36252717·32656820)
    → 강황·커큐민 제품이 있는 화면에는 제품보다 위에 주의 상자."""
    if not any(re.search("커큐민|강황|커큐|터메릭", i.get("name", "")) for i in items):
        return ""
    return ('<div class="lvn" role="note" style="border:2px solid var(--ink);padding:10px 12px;margin:0 0 14px;font-size:14px;line-height:1.55">'
            '<b>드시기 전에 간부터 확인하세요</b><br>드물게 강황·커큐민 보충제를 먹고 간이 상한 사례가 있습니다. 유럽 의약품청은 간 질환이나 담석이 있으면 강황을 권하지 않습니다. '
            '지방간이 있거나 간 수치가 높으면 의사가 괜찮다고 하기 전에는 드시지 마세요. 배가 아프거나 소변이 짙거나 눈이 노래지면 바로 끊고 진료를 받으세요.</div>')


def post_texts(picks: dict, stories: dict) -> dict:
    """12-05 운영자 "쓰레드 랜딩 페이지가 개별 포스트처럼 검색엔진에서 노출되도록 조치해 줘":
    올린 Threads 글(social/threads_health/posted.json 의 body = 원글 + 이어지는 글)을 그 글이 링크한 맞춤 페이지별로 모은다.
    반환 {pick slug: [{"slug", "at", "permalink", "paras": [...]}, ...]} — 링크·대가성 문구 줄은 빼고, 최신 글이 앞."""
    try:
        posted = json.loads((ROOT / "social/threads_health/posted.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    out: dict = {}
    for e in posted:
        body = e.get("body") or []
        if not body:
            continue
        m = re.search(r"/p/([a-z0-9-]{3,60})/", "\n".join(body))
        pick = m.group(1) if m else ((stories.get(e.get("slug")) or {}).get("pick") or (e.get("slug") if e.get("slug") in picks else None))
        if pick not in picks:
            continue
        paras = []
        for part in body:
            for ln in part.split("\n"):
                ln = re.sub(r"\s*https?://\S+", "", ln).strip().rstrip(":").strip()
                if ln and not DISC_RX.search(ln) and not re.fullmatch(r"[\W\d]*", ln) and not re.search(r"모아 둔 곳|모아 뒀습니다|모아 두었습니다|표시해 둔 곳", ln):
                    paras.append(ln)
        if len("".join(paras)) >= 200:
            out.setdefault(pick, []).append({"slug": e.get("slug"), "at": (e.get("at") or "")[:10], "permalink": e.get("permalink"), "paras": paras})
    for v in out.values():
        v.sort(key=lambda x: x["at"], reverse=True)
    return out


def loose_rx(rx: str) -> bool:
    """제품명에 단위 붙은 숫자만 있으면 맞는 규칙인가(예 [0-9.,]+ ?(mg|g)). 12-24 조사: '하루 730mg' 기준 옆에서 500mg 제품이 ✓를 받았음
    → 이런 기준은 ✓가 아니라 '제품명 표기 500mg'으로만 적는다. 엉뚱한 수 셋 가운데 둘이 맞으면 아무 숫자나 받는 규칙."""
    return any(sum(bool(re.search(rx, f"{n}{sp}{u}", re.I)) for n in ("7", "913", "4871")) >= 2 for sp in ("", " ")
               for u in ("mg", "g", "kg", "mcg", "ug", "µg", "㎍", "iu", "ml", "억", "정", "알", "캡슐", "포", "개", "cm", "%", "lb", "oz"))


def note_top(note: str) -> tuple[str, bool]:
    """첫 화면에 둘 주의: 먹으면 안 되는 사람·상의할 사람 문장은 모두 남긴다. (위에 둘 글, 줄였는지)"""
    ss = [s.strip() for s in re.split(r"(?<=[.!])\s+", note.strip()) if s.strip()]
    if len(note) <= 80 or len(ss) < 2:
        return note, False
    keep = [s for s in ss if re.search(r"마세요|마십시오|피하|금물|안 됩니다|상의|상담|의사|약사|병원|진료|응급|구급차|119", s)] or ss[:1]
    return " ".join(keep), len(keep) < len(ss)


def post_pages(c: dict, cat: dict, w, lastmod: dict | None = None) -> int:
    try:
        picks = json.loads(PICKS.read_text(encoding="utf-8"))
    except Exception:
        return 0
    try:
        stories = json.loads((PICKS.parent / "post_stories.json").read_text(encoding="utf-8"))
    except Exception:
        stories = {}
    texts = post_texts(picks, stories)
    base = c["url"].rstrip("/")
    org = {"@type": "Organization", "name": c["name"], "url": base + "/"}
    today = dt.datetime.now(KST).date().isoformat()
    n = 0
    for slug, d in picks.items():
        if not re.fullmatch(r"[a-z0-9-]{3,60}", slug) or not d.get("items"):
            continue
        # 12-03 운영자 "글에서 말한 기준이 명확하게 써있었으면. 뭘 보라느니 이런 소리 말고. 직접 보기가 귀찮으니 내가 필요한 거 아니야":
        # '통 뒷면에서 볼 것' 숙제 대신 정해진 기준값(항목 · 값)을 적고, 제품 이름으로 확인되는 기준은 제품마다 ✓ 배지로 단다(많이 맞는 제품이 위).
        crit = [c for c in d.get("crit") or [] if c.get("k") and c.get("v")]
        crows = "".join(f'<div><dt>{esc(c["k"])}</dt><dd>{esc(c["v"])}</dd></div>' for c in crit)
        def _hits(p_):  # (맞은 글자, ✓를 달아도 되는지) — 아무 숫자나 받는 기준은 제품명에 적힌 값만 옮겨 적는다
            nm = p_.get("name", ""); out = []
            for c in crit:
                m = c.get("rx") and re.search(c["rx"], nm, re.I)
                if not m:
                    continue
                k = m.group(0).strip()
                if loose_rx(c["rx"]):
                    n_ = re.search(r"\d[\d,.]*\s*" + re.escape(k), nm) if not re.search(r"\d", k) else None
                    k = n_.group(0) if n_ else k
                    if re.search(r"\d", k):
                        out.append((k, False)); continue
                    if re.fullmatch(r"(?i)[a-zµμ㎍㎎%억]{1,3}", k):
                        continue
                out.append((k, True))
            return list(dict.fromkeys(out))
        def _ok(p_):
            return [k for k, y in _hits(p_) if y]
        _im = load_imgs(); _seen = set(); _its = []
        for p_ in d["items"]:  # 12-02 같은 제품이 판매처만 달라 두 번 나오던 것(쏜리서치 메틸코발라민) — 이름 앞부분이 같으면 하나만
            k_ = re.sub(r"[\s,·]+", "", p_.get("name", "").split(",")[0]).lower()
            if k_ not in _seen:
                _seen.add(k_); _its.append(with_img(p_, _im))
        # 12-15 독립 평가: 가격·사진 없는 카드가 절반인 페이지 클릭 5~8%(가격 있는 페이지 20%) → 가격 있는 제품이 4개 이상이면 가격·사진 없는 카드는 빼고 보임
        if sum(1 for p_ in _its if p_.get("price")) >= 4:
            _its = [p_ for p_ in _its if p_.get("price") or p_.get("image")]
        if d.get("order") != "fixed":  # 12-09 운영자 "제품 목록 만들때도 변형 소프트맥스로 매번 추출하고 고정해": ops hw_post_picks.py 가 뽑은 순서를 그대로(보충분은 뒤에)
            _its = order_items(_its, ok=_ok)  # 12-08: 가격 있는 것 → 비싼 판매처 뒤로 → 기준 맞는 수 → 전환율 브랜드 → 1알값 낮은 순
        d = {**d, "items": _its}
        def _badged(p_):
            h = card(p_) if p_.get("image") else shop_card(p_)
            bs = "".join(f"<span>✓ {esc(k)}</span>" if y else f'<span class="nm">제품명 표기 {esc(k)}</span>' for k, y in _hits(p_))
            return h.replace('<div class="n">', f'<div class="cb">{bs}</div><div class="n">', 1) if bs else h
        grid = "".join(_badged(p) for p in d["items"])
        more = (f'<p class="cta"><a href="../../guide/{esc(d["guide"])}/">이 성분 고르는 법 전체 보기 ›</a></p>' if d.get("guide") else
                f'<p class="cta"><a href="../#t-{KIND_LAB[d["kind"]][0]}">{KIND_LAB[d["kind"]][1]} 전체 보기 ›</a></p>' if d.get("kind") in KIND_LAB else '<p class="cta"><a href="../../shop/">영양제 전체 제품 보기 ›</a></p>') + '<p class="cta"><a href="../">다른 글의 기준도 보기 ›</a></p>'
        # 12-02 운영자 "글 링크와 요지가 더 잘 드러나게, 지금은 뭔 소린지 모르겠어": 맨 위에 그 글의 요지(질문·연구·결과·그래서)와 Threads 원글 링크.
        # 같은 페이지로 오는 글이 여럿이면(utm_campaign = 글 이름) 브라우저에서 그 글의 요지로 바꿔 보여 준다.
        sts = sorted([(k, v) for k, v in stories.items() if v.get("pick") == slug or slug in (v.get("also") or [])], key=lambda kv: kv[0] != slug)
        sbox = ""
        if sts:
            def _sb(v):
                return (f'<p class="sq">{esc(v.get("q", ""))}</p><dl class="sd"><dt>무슨 연구</dt><dd>{esc(v.get("study", ""))}</dd>'
                        f'<dt>무엇이 나왔나</dt><dd>{esc(v.get("result", ""))}</dd></dl>'
                        + (f'<a class="sl" href="{esc(v["permalink"])}" target="_blank" rel="noopener">Threads에서 글 전체 읽기 ›</a>' if v.get("permalink") else ""))
            sbox = (f'<section class="sbox" id="sbox"><p class="pl">이 글의 요지</p>{_sb(sts[0][1])}</section>'
                    + '<script>(function(){var S=' + json.dumps({k: _sb(v) for k, v in sts}, ensure_ascii=False).replace("</", "<\\/")
                    + ',q=new URLSearchParams(location.search),c=q.get("utm_campaign")||(q.has("t")?location.pathname.split("/")[2]:"");if(c&&S[c]){document.querySelector("#sbox").innerHTML=\'<p class="pl">이 글의 요지</p>\'+S[c]}})()</script>')
        tx = texts.get(slug) or []
        tx = sorted(tx, key=lambda t: t["slug"] != slug)  # 이 페이지 이름과 같은 글이 있으면 그 글이 먼저
        ptxt = ""
        if tx:
            t0 = tx[0]
            ptxt = (f'<article class="ptxt"><h2 class="ph">글 전문</h2>'
                    + (f'<p class="pd">{esc(t0["at"])} Threads에 올린 글</p>' if t0["at"] else "")
                    + "".join(f"<p>{esc(x)}</p>" for x in t0["paras"])
                    + (f'<p><a href="{esc(t0["permalink"])}" target="_blank" rel="noopener">Threads에서 원글 보기 ›</a></p>' if t0.get("permalink") else "")
                    + (f'<p><a href="../../blog/{esc(t0["slug"])}/">{BLOG_NAME}에서 그림과 함께 읽기 ›</a></p>' if re.fullmatch(r"[a-z0-9-]{3,80}", t0.get("slug") or "") else "")
                    + '</article><style>.ptxt{margin:26px 0 6px;padding:0}.ptxt .ph{margin-bottom:10px}.ptxt p{margin:0 0 10px;font-size:15px;line-height:1.7}.ptxt .pd{font-size:12px;color:var(--muted)}</style>')
        # 12-08 운영자 "공유 됐을때는 처음 본 사람도 이해할수 있게 맥락이 잘 설명돼야": 여러 글이 같은 페이지를 쓰면 다른 글 첫 줄이
        #   제목·설명에 붙었음(MCT 페이지에 저탄고지 LDL 글) → 이 페이지 이름과 같은 글만 쓰고, 없으면 페이지 기준(point)으로
        sv = dict(sts).get(slug, {}) if sts else {}
        first = tx[0]["paras"] if tx and tx[0]["slug"] == slug else []
        hl = (sv.get("q") or (first[0] if first else "") or d["title"]).strip().rstrip(".")
        lead = " ".join(x.strip().rstrip(".") + "." for x in [(first[1] if len(first) > 1 else sv.get("study", "")), d.get("point", "")] if x)
        desc = (lead[:150] + "…") if len(lead) > 152 else (lead or d["point"])
        title = f"{hl} | {d['title']}"
        if len(title) > 72 or hl == d["title"]:  # 12-08 같은 말 두 번(제목 | 제목) 막기
            title = f"{hl} | {c['name']}"
        indexable = False  # 12-11: 검색 색인은 /blog/ 글이 맡음(이 페이지는 Threads·영상에서 오는 랜딩)
        pub = (tx[-1]["at"] if tx else "") or today
        mod = (tx[0]["at"] if tx else "") or today
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": hl[:110], "description": desc, "inLanguage": "ko-KR",
               "datePublished": pub, "dateModified": max(mod, pub), "author": org, "publisher": org,
               "image": f"{base}/og/{'p-' + slug if (PICKS.parent / f'og/p-{slug}.png').exists() else 'home'}.png", "mainEntityOfPage": f"{base}/p/{slug}/"},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "홈", "item": base + "/"},
                  {"@type": "ListItem", "position": 2, "name": "글 기준으로 고르기", "item": base + "/p/"},
                  {"@type": "ListItem", "position": 3, "name": d["title"], "item": f"{base}/p/{slug}/"}]}] if indexable else None
        if indexable and lastmod is not None:
            lastmod[f"p/{slug}/"] = max(mod, pub)
        # 12-08 독립 평가: 휴대폰 첫 화면(844px)에 제품이 0개였음 → 아래 고정 버튼
        # 12-08 운영자 "너무 시각적으로 구려": 위 공유 단추·초록 큰 버튼 두 개·둥근 회색 상자·검은 테두리 카드가 섞여 있었음
        #   → 사이트 본보기(흰 바탕·검은 굵은 선·각진 모서리)로 맞춤. 순서: 제목 → 기준 → 제품 → 요지·글 전문. 버튼은 아래 고정 하나만.
        # 12-15 운영자 "상품 페이지 문구도 편의성 중심으로"(검증 반영: '미리 맞춰 본'은 과장이라 '표시해 둔')
        nt, cut = note_top(d.get("note") or "")
        body = (f'<a class="pstk" href="#picks" id="pstick">제품 {len(d["items"])}개 바로 보기 ↓</a>'
                f'<p class="pk0">Threads 글에서 말씀드린 기준</p>'
                f'<h1 class="pt">{esc(d["title"])} <span class="ad">광고</span></h1>'
                # 12-15 운영자 "랜딩페이지 전환성 평가받아서 반영"(독립 평가: 휴대폰 첫 화면에 제품 이름·가격 0개 — 요지 문단이 약 190px 차지) → 요지는 제품 아래로, 위에는 기준 줄만
                f'<div class="pbox">'
                + (f'<dl class="pc">{crows}</dl>' if crows else f'<p class="pp">{esc(d["point"])}</p>')
                + (f'<p class="pn">{esc(nt)}' + (' <a href="#pnote">자세한 주의 ↓</a>' if cut else "") + '</p>' if nt else "") + '</div>'
                + liver_note(d["items"]) +
                f'<h2 class="ph" id="picks">기준을 표시해 둔 제품 {len(d["items"])}개</h2>'
                f'<div class="grid" id="pgrid" data-sub="p-{slug}">{grid}</div>'
                + f'<p class="note">✓는 제품명에서 확인한 기준입니다. 숫자는 제품명에 적힌 그대로이며, {"연구에 쓴 제품과는 다릅니다" if d.get("kind") == "tool" else "연구에서 먹은 양과 다를 수 있습니다"}.</p>'
                + (f'<div class="pnote" id="pnote"><b>{d.get("verb") or ("드시기" if re.search("드시|드세|먹", d["note"]) else "쓰시기")} 전 주의할 점</b><p>{esc(d["note"])}</p></div>' if cut else "")
                + (f'<p class="pp pp2">{esc(d["point"])}</p>' if crows else "")
                + '<script>(function(){var s=document.getElementById("pstick"),g=document.getElementById("pgrid");if(!s||!g||!window.IntersectionObserver)return;'
                'new IntersectionObserver(function(e){s.classList.toggle("off",e[0].isIntersecting||e[0].boundingClientRect.top<0)}).observe(g)})()</script>'
                '<p class="note">쿠팡 검색 결과·김박사 목록이며 추천·보증이 아닙니다. 함량·가격은 판매 페이지 기준이라 바뀔 수 있습니다.</p>'
                + sbox
                + ptxt +
                f'<p class="pl" style="margin-top:14px">같은 고민을 하시는 분께 이 목록을 보내 주세요</p>{share_bar()}{SHARE_JS}'
                + cm_box(f"p-{slug}") +
                f'{more}{SHOP_CSS}'
                '<style>.pk0{margin:18px 0 6px;font-size:13px;font-weight:700;color:var(--muted)}.pt{font-size:20px;line-height:1.3;margin:0 0 10px}.pt .ad{font-size:11px;font-weight:700;color:var(--muted);border:1px solid #bbb;border-radius:2px;padding:1px 5px;vertical-align:middle;letter-spacing:0}.pbox{border-top:3px solid var(--ink);padding:12px 0 0;margin:0 0 26px}.pl{margin:0 0 6px;font-size:13px;font-weight:800;color:var(--muted)}.pp{margin:0 0 12px;font-size:17px;line-height:1.6;font-weight:700;color:var(--ink)}.pc{margin:0;border-bottom:1px solid var(--ink)}.pc div{display:flex;gap:12px;padding:9px 0;border-top:1px solid #d9d9d9}.pc dt{flex:none;width:5.5em;font-size:13px;font-weight:700;color:var(--muted);padding-top:2px}.pc dd{margin:0;font-size:15px;font-weight:800;line-height:1.5}.pp2{margin:16px 0 0;font-size:15px;font-weight:600}.pn{margin:8px 0 0;font-size:13px;color:var(--muted)}.ph{font-size:19px;margin:0 0 12px;padding-top:10px;border-top:3px solid var(--ink);scroll-margin-top:84px}.ph small{display:block;font-size:12px;font-weight:600;color:var(--muted);margin-top:2px;letter-spacing:0}.cb{display:flex;flex-wrap:wrap;gap:4px;margin:0 0 4px}.cb span{font-size:11px;font-weight:800;color:#00704A;background:#E6F4EE;border-radius:2px;padding:2px 6px}.pn a{display:inline!important;padding:0!important;background:none!important;border:0!important;color:var(--accent)!important;font-weight:700;white-space:nowrap}.cb .nm{color:#555;background:#F1F1F1;font-weight:700}.disc{font-size:15px;font-weight:700;color:var(--ink);line-height:1.45}#pgrid .card .im{aspect-ratio:auto;height:120px}.pnote{margin:16px 0 0;padding:12px 14px;border:1px solid var(--ink);scroll-margin-top:84px}.pnote b{font-size:15px}.pnote p{margin:6px 0 0;font-size:15px;line-height:1.6}' + SHARE_CSS + '.shr button,.shr a{border-width:1px;border-radius:2px}.sbox{padding:14px 16px;border:1px solid var(--ink);margin:22px 0 6px;background:#fff}.sq{margin:0 0 10px;font-size:17px;font-weight:800;line-height:1.5}.sd{margin:0}.sd dt{font-size:12px;font-weight:800;color:var(--muted);margin-top:8px}.sd dd{margin:2px 0 0;font-size:15px;line-height:1.6}.sl{display:inline-block;margin-top:10px;font-size:14px;font-weight:700;color:var(--accent)!important}.pstk{display:none}@media(max-width:640px){.pstk{display:block;position:fixed;left:50%;transform:translateX(-50%);bottom:calc(14px + env(safe-area-inset-bottom));z-index:9;padding:10px 20px;border-radius:2px;background:var(--ink);color:#fff!important;font-size:15px;font-weight:800;text-decoration:none;white-space:nowrap;box-shadow:0 4px 14px rgba(0,0,0,.22);transition:opacity .2s}.pstk.off{opacity:0;pointer-events:none}}</style>')
        _og = f"p-{slug}" if (PICKS.parent / f"og/p-{slug}.png").exists() else "home"  # 12-02 글마다 자기 미리보기 그림
        w(f"p/{slug}/index.html", page(c, cat, title, body, f"p/{slug}/", desc, "", noindex=not indexable, ld=ld, og_img=_og, og_title=f"{d['title']} | {c['name']}", low_nav=True))
        n += 1
    return n


# ---------- 건강 노트(블로그) ----------
# 12-11 운영자 "검색을 통해 들어오는 페이지가 너무 그냥 제품 카탈로그야. 다른 퍼널에서 오는 랜딩 페이지랑은 분리가 되어야 할거 같아.
#   고객들이 네이버 블로그랑 비슷한 경험을 할수 있도록 분리된 블로그 포스트 페이지로 검색 노출이 될수 있게 해줘. 뒤에 제품 목록도 자연스럽게 연결하고":
#   올린 글 하나 = /blog/<글 이름>/ 한 편(글이 먼저, 끝에 '글에 나온 기준으로 고른 제품' 몇 개와 전체 목록 링크).
#   검색 색인·사이트맵·RSS는 이 글들이 맡고, /p/ 맞춤 페이지는 Threads·영상에서 오는 사람용 랜딩으로 남긴다(noindex).
TILE_LAB = {"eye": "눈", "heart": "혈관·혈행", "gut": "장·소화", "joint": "관절·뼈", "liver": "간 건강", "vitamins": "기본 비타민", "minerals": "미네랄",
            "brain": "수면·스트레스", "men-women": "남성·여성", "aging": "피로·면역·노화", "protein": "운동·단백질", "exercise": "운동·건강 도구", "beauty": "피부·화장품",
            "toy": "놀이·교구", "food": "식품·먹거리", "life": "생활용품·습관", "study": "교육·학습", "": "그 밖의 글"}
BLOG_NAME = "김박사 건강 노트"
SM_IMG: dict = {}  # 사이트맵 그림(image:image) — 경로 → 그림 주소


def load_notes() -> dict:
    """health/notes.json — 검색용 글. {slug: {pick, at, title, hl, kick, tags, body: ["문단" | "## 소제목" | "[표]"], table: {head, rows}, refs: [PMID], links: [[글자, 글 slug]]}}"""
    try:
        d = json.loads((PICKS.parent / "notes.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    for s, n in d.items():
        if not re.fullmatch(r"[a-z0-9-]{3,80}", s) or any(not n.get(k) for k in ("pick", "at", "title", "hl", "kick", "body", "refs")):
            raise SystemExit(f"✗ notes.json {s}: 빠진 칸이 있음")
    return d


def note_body(n: dict, slugs: set) -> list[str]:
    """검색용 글 본문: 소제목·비교표·문단, 끝에 관련 글과 참고한 논문."""
    out = []
    for x in n["body"]:
        if x.startswith("## "):
            out.append(f'<h2 class="bh">{esc(x[3:])}</h2>')
        elif x == "[표]":
            tb = n["table"]
            out.append('<div class="ntb"><table><thead><tr>' + "".join(f'<th scope="col">{esc(h)}</th>' for h in tb["head"]) + '</tr></thead><tbody>'
                       + "".join("<tr>" + "".join((f'<th scope="row">{esc(v)}</th>' if i == 0 else f"<td>{esc(v)}</td>") for i, v in enumerate(row)) + "</tr>" for row in tb["rows"]) + "</tbody></table></div>")
        else:
            out.append(f"<p>{blog_lines(x)}</p>")
    ls = [(a, s) for a, s in n.get("links") or [] if s in slugs]
    if ls:
        out.append('<h2 class="bh">하나씩 자세히 읽기</h2><ul class="nls">' + "".join(f'<li><a href="../{esc(s)}/">{esc(a)}</a></li>' for a, s in ls) + "</ul>")
    out.append('<h2 class="bh">참고한 논문</h2><p class="nrf">' + " · ".join(f'<a href="https://pubmed.ncbi.nlm.nih.gov/{int(x)}/" target="_blank" rel="noopener">PubMed {int(x)}</a>' for x in n["refs"]) + "</p>")
    out.append('<style>.ntb{overflow-x:auto;margin:0 0 1.3em}.ntb table{width:100%;border-collapse:collapse;word-break:keep-all;overflow-wrap:anywhere;font-size:15px;line-height:1.5}.ntb th,.ntb td{padding:10px 6px 10px 0;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}'
               '.ntb thead th{font-size:13px;color:var(--muted);border-bottom:2px solid var(--ink)}.ntb tbody th{font-weight:800}.nls{margin:0 0 1.2em;padding-left:1.1em}.nrf{font-size:14px}</style>')
    return out


def blog_posts() -> list[dict]:
    """올린 글마다 한 편(최신 먼저): {slug, pick, at, mod, permalink, paras, hl, story, tile}. 같은 글을 다시 올린 것은 하나로(처음 올린 날 = 발행일)."""
    try:
        picks = json.loads(PICKS.read_text(encoding="utf-8"))
    except Exception:
        return []
    try:
        stories = json.loads((PICKS.parent / "post_stories.json").read_text(encoding="utf-8"))
    except Exception:
        stories = {}
    tiles = {s: t for s, _, t in post_list()}
    try:
        ptags = json.loads((PICKS.parent / "post_tags.json").read_text(encoding="utf-8"))
    except Exception:
        ptags = {}
    by: dict = {}
    for pick, xs in post_texts(picks, stories).items():
        for t in xs:
            s = t.get("slug") or ""
            if not re.fullmatch(r"[a-z0-9-]{3,80}", s):
                continue
            o = by.get(s)
            if o:
                o["at"], o["mod"] = min(o["at"] or t["at"], t["at"] or o["at"]), max(o["mod"], t["at"])
                continue
            st = stories.get(s) or {}
            paras = list(t["paras"])
            hl = (st.get("q") or "").strip()
            if not hl:
                hl = paras.pop(0).strip() if len(paras) > 1 else picks[pick]["title"]
            og = [x.strip() for x in (picks[pick].get("og") or [])[:2] if x and x.strip()]
            kick = " · ".join(og) if og else picks[pick]["title"].split(",")[0]
            tg = (ptags.get(s) or {}).get("tags") or {}
            tags = list(dict.fromkeys(x for dim in ("성분·제품", "고민", "대상") for x in tg.get(dim) or [] if x and "확인" not in x and x != "일반"))[:8]
            by[s] = {"guide": picks[pick].get("guide"), "tags": tags, "title": picks[pick]["title"], "kick": kick, "slug": s, "pick": pick, "at": t["at"], "mod": t["at"], "permalink": t.get("permalink"), "paras": paras,
                     "hl": hl, "story": st, "tile": tiles.get(pick, "")}
    for s, n in load_notes().items():  # 12-25 검색용 글(화·금 1편): Threads 글과 별개로 쓴 글
        pick = n["pick"]
        if s in by or pick not in picks:
            continue
        by[s] = {"guide": picks[pick].get("guide"), "tags": n.get("tags") or [], "title": n["title"], "kick": n["kick"], "slug": s, "pick": pick, "at": n["at"], "mod": n.get("mod") or n["at"],
                 "permalink": None, "paras": [x for x in n["body"] if not re.match(r"(## |\[표\])", x)], "hl": n["hl"], "story": {}, "tile": n.get("tile") or tiles.get(pick, ""), "note": n}
    for x in by.values():
        x["tile"] = blog_cat(x["tile"], f'{x["hl"]} {x["kick"]}\n{x["title"]} {" ".join(x["tags"])}')
    return sorted(by.values(), key=lambda x: (x["at"], x["slug"]), reverse=True)


def blog_html_body(base: str, p: dict) -> str:
    """RSS(네이버) 본문: 그림 + 글 전체 + 글 주소."""
    b_ = "b-" + p["pick"] if (PICKS.parent / f"og/b-{p['pick']}.png").exists() else "p-" + p["pick"]
    return (f'<p><img src="{esc(rss_img(base, b_))}" alt="{esc(p["hl"])}" width="1200" height="{900 if b_.startswith("b-") else 630}"></p>'
            + "".join(f"<p>{esc(x)}</p>" for x in p["paras"]) + f'<p><a href="{esc(base)}/blog/{esc(p["slug"])}/">김박사 건강 노트에서 읽기</a></p>')


# 2027-01-02 운영자 "페이지 건강노트를 좀더 네이버 블로그와 유사하게": 대문·프로필·카테고리(글 수)·번호 쪽 목록,
#   글은 카테고리 → 제목 → 프로필 줄 → 짧은 줄 본문 사이에 그림·인용구·소제목 → 태그 → 제품 → 댓글 → 이 카테고리의 다른 글.
#   네이버 이름·로고·이웃추가 같은 없는 기능은 흉내 내지 않는다.
BLOG_CATS = {"sugar": ("혈당·당뇨", r"혈당|당뇨|당화|메트포르민"), "heart": ("", r"혈압|콜레스테롤|LDL|중성지방|혈관|혈전|심장"), "liver": ("", r"지방간|간 수치|간수치"),
             "gut": ("", r"변비|설사|장 |화장실|소화|속쓰림|위염|위산|역류|배변|더부룩"), "joint": ("", r"무릎|관절|뼈|골다공|골감소|허리|손가락|어깨"),
             "beauty": ("", r"피부|주름|머리카락|탈모|두피|비듬|손톱|발톱|기미|여드름|각질|발뒤꿈치|선크림|잇몸|치약|입안|이가 시"),
             "men-women": ("", r"갱년기|생리|폐경|안면홍조|전립선|여성|다낭"), "brain": ("", r"잠|수면|스트레스|두통|편두통|불안"),
             "aging": ("", r"피로|피곤|기운|빈혈|철분|감기|면역"), "exercise": ("", r"운동|걷기|근력|근육|뱃살|몸무게|체중|허리둘레")}
BLOG_LAB = {"sugar": "혈당·당뇨", **TILE_LAB}


def blog_cat(tile: str, text: str) -> str:
    """제품 분류가 없는 글('그 밖의 글')은 고민 낱말로 카테고리를 정한다."""
    if tile not in ("exercise", "protein") and re.search(BLOG_CATS["sugar"][1], text.split("\n")[0]):
        return "sugar"  # 첫 줄 고민이 혈당이면 성분 분류보다 먼저
    if tile == "joint" and re.search(r"피부|주름|얼굴|손톱|머리카락", text.split("\n")[0]):
        return "beauty"
    if tile:
        return tile
    return next((k for k, (_, rx) in BLOG_CATS.items() if re.search(rx, text)), "")


_NV_PICS: dict | None = None


def nv_pics() -> dict:
    """블로거에 올린 네이버풍 글의 그림: {맞춤 페이지 이름: [(주소, 설명)]} — 같은 제품 페이지로 가는 글끼리 짝."""
    global _NV_PICS
    if _NV_PICS is None:
        _NV_PICS = {}
        for f in sorted((PICKS.parent.parent / "social/blogger_health/posted").glob("nv-*.html")):
            t = f.read_text(encoding="utf-8")
            pk = re.search(r"health\.drkimworld\.com/p/([a-z0-9-]+)", t)
            im = re.findall(r'<img src="(https://drkimworld\.com/static/social/health/blog/[^"]+)" alt="([^"]*)"', t)
            if pk and im:
                _NV_PICS.setdefault(pk.group(1), [(u, html.unescape(x)) for u, x in im])
    return _NV_PICS


def _bi(x: str) -> set:
    x = re.sub(r"[^0-9A-Za-z가-힣]", "", x)
    return {x[i:i + 2] for i in range(len(x) - 1)}


def blog_lines(x: str) -> str:
    """한 문장을 한 줄 묶음으로(네이버 블로그처럼 문장마다 줄을 바꿈)."""
    return "<br>".join(esc(y) for y in re.split(r"(?<=[가-힣]\.)\s+", x.strip()) if y)


def blog_img(u: str, alt: str) -> str:
    return f'<figure class="bpic"><img src="{esc(u)}" alt="{esc(alt)}" loading="lazy" width="1080" height="1080"></figure>'


def blog_body(p: dict, fg: dict | None) -> str:
    """Threads 글을 블로그 글로: 인용구·소제목·기준 상자·그림을 문단 사이에. 글자는 그대로 둔다."""
    ps, st = p["paras"], p["story"]
    before: dict = {}
    after: dict = {}
    drop, crit = set(), []
    H = lambda x: f'<h2 class="bh">{x}</h2>'
    seen_h = set()

    def head(i, t):
        if t not in seen_h and i not in before:
            seen_h.add(t); before[i] = H(t)
    for i, x in enumerate(ps):
        if re.match(r"· ", x):
            crit.append(x[2:]); drop.add(i)
        elif x.startswith("이 글의 기준을 정리하면") or x.startswith("김박사가 직접 기준을 확인한 제품 목록"):
            drop.add(i)
        elif x.startswith("그래서 이렇게 하시면 됩니다"):
            drop.add(i)
            if i + 1 < len(ps):
                head(i + 1, "이렇게 하시면 됩니다")
        elif i > 1 and re.search(r"연구진이 \d{4}년에 발표한", x):
            head(i, "연구에서는 이랬습니다")
        elif i > 2 and re.match(r"제가 .{2,60}부터 보는 이유는", x):
            head(i, "고를 때 볼 것")
        elif i == len(ps) - 1 and i and "통 뒷면" in x and "고를 때 볼 것" not in seen_h:
            head(i, "통 뒷면에서 볼 것")
    if st.get("study") and st.get("result"):
        before[min(2, len(ps) - 1)] = (H("이 연구 한눈에") + f'<div class="bq2"><p><b>어떤 연구였나</b>{blog_lines(st["study"])}</p><p><b>무엇이 나왔나</b>{blog_lines(st["result"])}</p></div>'
                                       + before.get(min(2, len(ps) - 1), ""))
    live = [i for i in range(len(ps)) if i not in drop]
    if fg:
        d = [re.sub(r"[^0-9.]", "", r.get("s", "")) for r in fg.get("rows") or []]
        at = next((i for i in live if any(y and y in ps[i].replace(",", "") for y in d)), live[min(1, len(live) - 1)] if live else 0)
        after[at] = blog_fig(fg)
    # 그림 자리: 설명에 맞는 부분(원리·연구·방법·고르기·조심) 안에서 글자가 가장 많이 겹치는 문단 뒤. 그 부분에 자리가 없으면 넣지 않는다.
    first = lambda rx, d: next((i for i, x in enumerate(ps) if i > 1 and re.search(rx, x)), d)
    n = len(ps)
    pick_ = first(r"^제가 .{2,60}부터 보는 이유는", first(r"(뒷면|겉면|제품 설명).*확인하세요", n))
    do_ = min(first(r"^그래서 이렇게 하시면 됩니다", pick_), pick_)
    stu = min(first(r"연구진이 \d{4}년에 발표한", 1), do_)
    for u, alt in nv_pics().get(p["pick"], [])[1:]:  # 첫 그림은 대문 그림으로 씀
        if re.search(r"먹기 전에|쓰기 전에|상의할|조심할|살필 분|확인할 분|피할", alt):
            zone, want = range(do_, n), r"상의하세요"
        elif re.search(r"뒷면|겉면|고를 때|고르는|살 때|제품 설명|통에서|봉지|확인할 것$|볼 것$", alt):
            zone, want = range(pick_, n), r"확인하세요"
        elif re.search(r"결과|변화|비교|차이|낮음|낮은|높음|높였|적음|줄어|걸린|쪽|연구|\d%", alt):
            zone, want = range(stu, do_), None
        elif re.search(r"순서|단계|방법|할 일|신호|하는 때|그림|음식", alt) and not re.search(r"붙잡|남는|이어지는|들어오|돌아|내보내는|쌓이", alt):
            zone, want = range(do_, pick_), None
        else:
            zone, want = range(1, stu if stu > 1 else do_), None
        cand = [i for i in zone if i in live and i not in after]
        if cand:
            g = _bi(alt)
            best = max(cand, key=lambda i: (len(g & _bi(ps[i])) + (6 if want and re.search(want, ps[i]) else 0), i if want else -i))
            after[best] = blog_img(u, alt)
    out = []
    for i in live:
        x = ps[i]
        q = re.search(r"저는 .{2,50}부터 봅니다\.$", x) and i < 4
        out.append(before.get(i, "") + (f'<blockquote class="bq">{blog_lines(x)}</blockquote>' if q else f"<p>{blog_lines(x)}</p>") + after.get(i, ""))
    if crit:
        out.append(H("이 글의 기준") + '<ul class="bcx">' + "".join(f"<li>{esc(x)}</li>" for x in crit) + "</ul>")
    return "".join(out)


def blog_item(p: dict, up: str) -> str:
    ex = " ".join(p["paras"][:2])
    ex = ex[:90] + "…" if len(ex) > 92 else ex
    og = (PICKS.parent / f"og/b-{p['pick']}.png").exists()
    nv = nv_pics().get(p["pick"])
    src = f"{up}og/b-{p['pick']}.png" if og else nv[0][0] if nv else ""  # 작게 보이는 자리라 글씨가 큰 그림 먼저
    return (f'<a class="bi" href="{up}blog/{p["slug"]}/"><span class="bt"><b>{esc(p["hl"])}</b><span>{esc(ex)}</span>'
            f'<small>{esc(BLOG_LAB.get(p["tile"], ""))} · {esc(p["at"].replace("-", ". "))}.</small></span>'
            + (f'<img src="{esc(src)}" alt="" loading="lazy" width="92" height="92">' if src else "") + "</a>")


def blog_home(up: str, n: int, sub: str = "") -> str:
    """블로그 대문: 이름이 얹힌 머리 그림 자리 + 프로필."""
    return (f'<div class="bcv"><p class="bcrumb"><a href="{up or "./"}">건강몰 홈</a></p><{"p" if sub else "h1"} class="bnm"><a href="{up}blog/">{BLOG_NAME}</a></{"p" if sub else "h1"}>'
            f'<p class="bds">영양제와 건강 연구를 한 편씩 쉽게 풀어 씁니다</p></div>'
            f'<div class="bpf"><i>김</i><span><b>김박사</b>글 {n}편</span><a href="{up}about/">소개 보기</a></div>')


def blog_catbox(posts: list, tabs: list, on: str | None, up: str) -> str:
    cnt = {k: sum(1 for x in posts if x["tile"] == k) for k in tabs}
    return ('<details class="bcat"><summary>' + (esc(BLOG_LAB[on]) if on is not None else "전체 글") + '<span>카테고리</span></summary><nav aria-label="카테고리">'
            + f'<a href="{up}blog/"{"" if on is not None else " class=\"on\""}>전체 글 <em>{len(posts)}</em></a>'
            + "".join(f'<a href="{up}blog/c/{k or "etc"}/"{" class=\"on\"" if on == k else ""}>{esc(BLOG_LAB[k])} <em>{cnt[k]}</em></a>' for k in tabs) + "</nav></details>")


BLOG_PAGER = r"""<nav class="bpg" aria-label="쪽"></nav><script>(function(){var L=document.querySelector('.blist'),N=document.querySelector('.bpg');if(!L)return;var a=[].slice.call(L.children),P=10,T=Math.ceil(a.length/P);if(T<2)return;
function go(n,mv){n=Math.min(Math.max(n||1,1),T);a.forEach(function(x,i){x.hidden=i<(n-1)*P||i>=n*P});var g=Math.floor((n-1)/5)*5,h='';
if(g)h+='<a href="#p'+g+'" aria-label="앞 쪽들">‹</a>';for(var i=g+1;i<=Math.min(g+5,T);i++)h+='<a href="#p'+i+'"'+(i===n?' class="on" aria-current="page"':'')+'>'+i+'</a>';if(g+5<T)h+='<a href="#p'+(g+6)+'" aria-label="다음 쪽들">›</a>';
N.innerHTML=h;if(mv)document.querySelector('.bcat').scrollIntoView()}
function rd(mv){var m=/^#p(\d+)$/.exec(location.hash);go(m?+m[1]:1,mv)}addEventListener('hashchange',function(){rd(true)});rd(false)})()</script>"""


BLOG_CSS = ('<style>.bart{--bl:#e6e8e7;max-width:680px;margin:0 auto}.bart a{color:inherit}.bcrumb{margin:0;font-size:13px}.bart .bcrumb a{text-decoration:none}'
            '.bcv{margin:12px -16px 0;padding:14px 16px 44px;background:var(--accent);color:#fff}.bcv .bnm{margin:38px 0 6px;font-size:27px;line-height:1.3;font-weight:800;letter-spacing:-.4px;color:#fff}.bcv .bnm a{text-decoration:none}.bcv .bds{margin:0;font-size:14px;color:#fff}'
            '.bpf{display:flex;align-items:center;gap:12px;padding:0 0 18px;font-size:13px;color:var(--muted)}.bpf i,.bby i{flex:none;border-radius:50%;background:var(--ink);color:#fff;font-style:normal;font-weight:800;display:grid;place-items:center}'
            '.bpf i{width:64px;height:64px;font-size:24px;margin-top:-26px;border:3px solid #fff}.bpf span{flex:1;padding-top:10px}.bpf b{display:block;font-size:16px;color:var(--ink)}.bpf a{margin-top:10px;padding:8px 13px;border:1px solid #cfd3d1;border-radius:4px;font-size:13px;font-weight:700;text-decoration:none;color:var(--ink)}'
            '.bcat{border-top:8px solid #f2f4f3;border-bottom:1px solid var(--bl)}.bcat summary{display:flex;justify-content:space-between;align-items:center;padding:15px 0;font-size:16px;font-weight:800;cursor:pointer;list-style:none}.bcat summary::-webkit-details-marker{display:none}'
            '.bcat summary span{font-size:13px;font-weight:400;color:var(--muted)}.bcat summary span:after{content:"";display:inline-block;width:6px;height:6px;margin:0 3px 3px 8px;border:solid var(--muted);border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}.bcat[open] summary span:after{transform:rotate(225deg);margin-bottom:-1px}'
            '.bcat nav{padding:0 0 12px;columns:2;column-gap:20px}.bcat nav a{display:block;padding:9px 0;font-size:15px;text-decoration:none;break-inside:avoid}.bcat nav a.on{font-weight:800;color:var(--accent)}.bcat em{font-style:normal;font-size:13px;color:var(--muted)}'
            'a.bi{display:flex;gap:16px;align-items:flex-start;padding:19px 0;border-bottom:1px solid var(--bl);text-decoration:none;color:inherit}a.bi[hidden]{display:none}a.bi .bt{flex:1;min-width:0}'
            'a.bi b{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;font-size:16px;line-height:1.45;word-break:keep-all}a.bi span span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;margin-top:5px;font-size:14px;line-height:1.55;color:var(--muted)}'
            'a.bi small{display:block;margin-top:8px;font-size:12px;color:var(--muted)}a.bi img{flex:none;width:92px;height:92px;object-fit:cover;border-radius:6px}'
            '.bpg{display:flex;justify-content:center;gap:4px;padding:22px 0 10px}.bpg a{min-width:40px;height:40px;display:grid;place-items:center;border-radius:4px;font-size:15px;text-decoration:none}.bpg a.on{font-weight:800;color:var(--accent);border:1px solid var(--accent)}'
            '.bart .bk{margin:26px 0 0;font-size:14px;font-weight:700}.bart .bk a{color:var(--accent);text-decoration:none}.bart .btt{font-size:26px;line-height:1.42;margin:8px 0 22px;letter-spacing:-.4px;word-break:keep-all;text-wrap:balance}'
            '.bby{display:flex;align-items:center;gap:10px;padding:0 0 18px;border-bottom:1px solid var(--bl);font-size:13px;color:var(--muted)}.bby i{width:38px;height:38px}.bby b{display:block;color:var(--ink);font-size:14px}'
            '.bimg,.bpic{margin:30px 0}.bimg img,.bpic img{display:block;width:100%;height:auto}'
            '.btx{margin:34px 0 0;font-size:17px;line-height:1.95;word-break:keep-all}.btx>p{margin:0 0 1.75em;text-wrap:pretty}'
            '.btx .bh{font-size:22px;line-height:1.45;margin:58px 0 22px;padding:0;border:0}'
            '.btx .bq{margin:44px 0;padding:0 10px;text-align:center;font-size:19px;line-height:1.75;font-weight:700;border:0;background:none;text-wrap:balance}.btx .bq:before,.btx .bq:after{display:block;font-family:Georgia,serif;font-size:46px;line-height:1;height:30px;color:#b4bab7;font-weight:400}.btx .bq:before{content:"\\201C"}.btx .bq:after{content:"\\201D";margin-top:12px}'
            '.bq2{margin:0 0 34px;padding:2px 0 2px 18px;border-left:4px solid var(--accent)}.bq2 p{margin:0 0 14px;font-size:16px;line-height:1.85}.bq2 b{display:block;font-size:14px;color:var(--muted)}'
            '.bcx{margin:0 0 34px;padding:18px 20px;list-style:none;border:1px solid #cfd3d1}.bcx li{margin:0;padding:3px 0;font-size:16px;line-height:1.7}'
            '.btag{display:flex;flex-wrap:wrap;gap:4px 12px;margin:34px 0 0}.btag a{font-size:15px;color:var(--accent);text-decoration:none}.bsrc{font-size:13px;color:var(--muted);margin:18px 0 0}'
            '.bend{margin:44px 0 0;padding:26px 0 0;border-top:8px solid #f2f4f3}.bend .bl{margin:0 0 6px;font-size:16px;line-height:1.7}'
            '.bend h2{font-size:20px;margin:18px 0 10px}.bend h2 .ad{font-size:11px;font-weight:700;color:var(--muted);border:1px solid #bbb;border-radius:2px;padding:1px 5px;vertical-align:middle;margin-left:6px}'
            '.bcr{margin:0 0 14px;padding:0;list-style:none;border-bottom:1px solid var(--bl)}.bcr li{display:flex;gap:12px;padding:8px 0;border-top:1px solid var(--bl);font-size:15px}.bcr li b{flex:none;width:5.5em;font-size:13px;color:var(--muted);padding-top:2px}'
            '.ball{display:block;margin:14px 0 6px;padding:14px;text-align:center;border:2px solid var(--ink);font-weight:800;font-size:16px;text-decoration:none;color:var(--ink)}'
            '.bmore{margin:44px 0 0;padding:24px 0 0;border-top:8px solid #f2f4f3}.bmore h2{font-size:17px;margin:0 0 8px;padding:0;border:0}.bmore h2 a{text-decoration:none;color:var(--accent)}'
            '.bol{margin:0;padding:0;list-style:none}.bol li{display:flex;gap:14px;align-items:baseline;padding:11px 0;border-bottom:1px solid var(--bl);font-size:15px}.bol a,.bol b{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-decoration:none}.bol b{color:var(--accent)}.bol small{flex:none;font-size:12px;color:var(--muted)}'
            '.bart .bpf.end{margin:44px 0 0;padding:24px 0 0;border-top:8px solid #f2f4f3}.bpf.end i{margin:0;border:0;width:52px;height:52px;font-size:20px}.bpf.end span{padding:0}.bpf.end a{margin:0}'
            '@media(max-width:640px){.bart .btt{font-size:24px}}@media(min-width:641px){.bcv{margin:12px 0 0;padding:16px 28px 52px}.bpf{padding-left:28px}.bpf.end{padding-left:0}.bart .btt{font-size:31px}.btx{font-size:18px}}</style>')


def blog_fig(fg: dict) -> str:
    """12-15 운영자 "포스트에 피겨를 넣어 가독성": 연구 무리별 숫자 막대 하나(health/post_figs.json, 숫자는 facts 초록 그대로)."""
    rows = [r for r in fg.get("rows") or [] if isinstance(r.get("v"), (int, float))]
    if len(rows) < 2:
        return ""
    m = max(abs(r["v"]) for r in rows) or 1
    rr = "".join(f'<div class="fr"><span class="fg">{esc(r["g"])}</span><span class="fb"><i class="{"n" if r["v"] < 0 else ""}" style="width:{max(3, round(abs(r["v"]) / m * 100))}%"></i></span><b class="fv">{esc(r["s"])}</b></div>' for r in rows)
    lab = esc(fg.get("t", "") + ": " + ", ".join(f'{r["g"]} {r["s"]}' for r in rows))
    return (f'<figure class="bfig" role="img" aria-label="{lab}"><figcaption><b>{esc(fg.get("t", ""))}</b>'
            + (f'<span>{esc(fg["n"])}</span>' if fg.get("n") else "") + f'</figcaption>{rr}<p class="fsrc">숫자는 논문 초록에 나온 그대로입니다</p></figure>')


FIG_CSS = (".bfig{margin:22px 0;padding:14px 14px 8px;border:1px solid var(--line);border-radius:4px;background:var(--card,#fff)}"
           ".bfig figcaption{margin:0 0 6px}.bfig figcaption b{display:block;font-size:16px;line-height:1.4}.bfig figcaption span{display:block;font-size:13px;color:var(--muted);margin-top:2px}"
           ".fr{display:grid;grid-template-columns:minmax(5.5em,8.5em) 1fr auto;gap:8px;align-items:center;margin:9px 0}.fg{font-size:13px;font-weight:700;line-height:1.3}"
           ".fb{height:14px;background:#eef0ee;border-radius:0 4px 4px 0;overflow:hidden}.fb i{display:block;height:100%;background:var(--accent);border-radius:0 4px 4px 0}.fb i.n{background:#8a8f8c}"
           ".fv{font-size:14px;font-variant-numeric:tabular-nums;white-space:nowrap}.fsrc{margin:6px 0 0;font-size:12px;color:var(--muted)}")


def blog_pages(c: dict, cat: dict, w, lastmod: dict, feed: list) -> int:
    posts = blog_posts()
    if not posts:
        return 0
    try:
        picks = json.loads(PICKS.read_text(encoding="utf-8"))
    except Exception:
        return 0
    base = c["url"].rstrip("/")
    org = {"@type": "Organization", "name": c["name"], "url": base + "/"}
    _im = load_imgs()
    try:
        figs = json.loads((PICKS.parent / "post_figs.json").read_text(encoding="utf-8"))
    except Exception:
        figs = {}
    hubs = [(x["slug"], x["title"], {s_ for _, s_ in x["note"].get("links") or []}) for x in posts if x.get("note")]
    for p in posts:
        d = picks[p["pick"]]
        st = p["story"]
        crit = [x for x in d.get("crit") or [] if x.get("k") and x.get("v")]
        seen, its = set(), []
        for x in d["items"]:
            k_ = re.sub(r"[\s,·]+", "", x.get("name", "").split(",")[0]).lower()
            if k_ not in seen:
                seen.add(k_); its.append(with_img(x, _im))
        if d.get("order") != "fixed":
            its = order_items(its, ok=lambda q: [1 for x in crit if x.get("rx") and re.search(x["rx"], q.get("name", ""), re.I)])
        top = its[:4]
        sub = ("b-" + p["slug"])[:60]
        lab = BLOG_LAB.get(p["tile"], "")
        og = (PICKS.parent / f"og/p-{p['pick']}.png").exists()
        bimg = f"b-{p['pick']}" if (PICKS.parent / f"og/b-{p['pick']}.png").exists() else (f"p-{p['pick']}" if og else "")  # 12-11 검색 썸네일(4:3, 검색자용)
        fg = figs.get(p["slug"])
        tx = "".join(note_body(p["note"], {x["slug"] for x in posts})) if p.get("note") else blog_body(p, fg)
        nv = nv_pics().get(p["pick"]) if not p.get("note") else None
        same = [x for x in posts if x["tile"] == p["tile"]]
        _i = next(i for i, x in enumerate(same) if x["slug"] == p["slug"])
        _a = max(0, min(_i - 2, len(same) - 5))
        near = same[_a:_a + 5]
        rel = [x for x in posts if x["slug"] != p["slug"] and x["tile"] != p["tile"]][:4]
        to = f'../../p/{p["pick"]}/?utm_source=blog&utm_medium=web&utm_campaign={p["slug"]}'
        body = ('<article class="bart">'
                f'<p class="bcrumb"><a href="../">{BLOG_NAME}</a></p>'
                f'<p class="bk"><a href="../c/{p["tile"] or "etc"}/">{esc(lab)}</a></p><h1 class="btt">{esc(p["hl"])}</h1>'
                f'<div class="bby"><i>김</i><span><b>김박사</b>{esc(p["at"].replace("-", ". "))}.</span></div>'
                + share_bar(save=False)  # 12-15 운영자 "공유는 위에 떠야지": 글 머리(작성자 줄 아래)에도 공유 줄
                + (f'<figure class="bimg"><img src="{esc(nv[0][0])}" alt="{esc(nv[0][1])}" width="1080" height="1080"></figure>' if nv else
                   f'<figure class="bimg"><img src="../../og/{bimg}.png" alt="{esc(p["kick"])} 연구 정리: {esc(p["hl"])}" width="1200" height="{900 if bimg.startswith("b-") else 630}"></figure>' if bimg and not p.get("note") else "")
                + f'<div class="btx">{tx}</div>'
                + "".join(f'<p class="bhub">함께 보기: <a href="../{esc(hs)}/">{esc(ht)} ›</a></p>' for hs, ht, hl_ in hubs if p["slug"] in hl_)  # 12-29 낱글에서 모음 표로
                + (f'<p class="bsrc">처음 올린 곳: <a href="{esc(p["permalink"])}" target="_blank" rel="noopener">김박사 Threads</a></p>' if p.get("permalink") else "")
                + (f'<p class="btag">{"".join(f"<a href=\"../../search/?q={esc(x)}\">#{esc(x)}</a>" for x in p["tags"])}</p>' if p["tags"] else "")
                + '<section class="bend">'
                f'<p class="bl">글에 나온 조건을 맞춘 제품을 찾기 번거로우셨다면, 그 기준과 제품을 아래에 정리해 두었습니다.</p>'
                f'<h2>{esc((p.get("note") or {}).get("shop") or "글에 나온 기준으로 고른 제품")}<span class="ad">광고</span></h2>'
                + (f'<ul class="bcr">{"".join(f"<li><b>{esc(x["k"])}</b>{esc(x["v"])}</li>" for x in crit)}</ul>' if crit else f'<p>{esc(d.get("point", ""))}</p>')
                + liver_note(its)
                + f'<div class="grid" data-sub="{esc(sub)}">{"".join(card(x) if x.get("image") else shop_card(x) for x in top)}</div>'
                + (f'<a class="ball" href="{esc(to)}">기준에 맞는 제품 {len(its)}개 모두 보기 ›</a>' if len(its) > len(top) else f'<a class="ball" href="{esc(to)}">기준 자세히 보기 ›</a>')
                + '<p class="note">쿠팡 검색 결과·김박사 목록이며 추천·보증이 아닙니다. 함량·가격은 판매 페이지 기준이라 바뀔 수 있습니다.</p></section>'
                f'<p class="pl" style="margin-top:22px">이 글이 필요한 분께 보내 주세요</p>{share_bar()}{SHARE_JS}'
                + cm_box(f"b-{p['slug']}")
                + (f'<section class="bmore"><h2><a href="../c/{p["tile"] or "etc"}/">{esc(lab)}</a> 카테고리의 다른 글</h2><ul class="bol">'
                   + "".join("<li>" + (f'<b>{esc(x["hl"])}</b>' if x["slug"] == p["slug"] else f'<a href="../{esc(x["slug"])}/">{esc(x["hl"])}</a>') + f'<small>{esc(x["at"].replace("-", ". "))}.</small></li>' for x in near)
                   + "</ul></section>" if len(near) > 1 else "")
                + (f'<section class="bmore"><h2>{BLOG_NAME}의 다른 글</h2>{"".join(blog_item(x, "../../") for x in rel)}</section>' if rel else "")
                + f'<div class="bpf end"><i>김</i><span><b>김박사</b>글 {len(posts)}편</span><a href="../">블로그 홈</a></div>'
                + '</article>' + SHOP_CSS + '<style>' + SHARE_CSS + FIG_CSS + '.shr button,.shr a{border-width:1px;border-radius:2px}.pl{margin:0 0 6px;font-size:13px;font-weight:800;color:var(--muted)}</style>' + BLOG_CSS)
        lead = (p.get("note") or {}).get("desc") or " ".join(p["paras"][:2])
        desc = lead[:150] + "…" if len(lead) > 152 else lead
        img = f"{base}/og/{bimg or 'home'}.png"
        ld = [{"@context": "https://schema.org", "@type": "BlogPosting", "headline": p["hl"][:110], "description": desc, "inLanguage": "ko-KR",
               "datePublished": p["at"], "dateModified": p["mod"], "author": {"@type": "Person", "name": "김박사", "url": base + "/about/"}, "publisher": org,
               "image": img, "mainEntityOfPage": f"{base}/blog/{p['slug']}/", "articleSection": lab or "건강"},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "홈", "item": base + "/"},
                  {"@type": "ListItem", "position": 2, "name": BLOG_NAME, "item": base + "/blog/"},
                  *([{"@type": "ListItem", "position": 3, "name": lab, "item": f"{base}/blog/c/{p['tile'] or 'etc'}/"}] if lab else []),
                  {"@type": "ListItem", "position": 4 if lab else 3, "name": p["hl"][:60], "item": f"{base}/blog/{p['slug']}/"}]}]
        _pt = p["title"]
        _k0 = p["kick"].split(" · ")[0].strip()
        if _k0 and _pt.startswith("통 뒷면"):  # 12-15 검색어(성분명)가 제목 앞에 오게: '통 뒷면에서 볼 두 가지…' 제목엔 성분명이 없음, 콜론 하나만
            _pt = f"{_k0} 고를 때 " + _pt.replace(": ", ", ", 1)
        title = _pt if p.get("note") else f"{_pt}: {p['hl']}"  # 검색 결과 제목 앞에 성분·조건·고민(네이버는 앞 30자 안팎만 보임)
        if d.get("seo"):  # 12-29 검색 조사: 새 글은 '고민 + 성분 + 하루 양'처럼 실제로 찾는 말로(화면 큰 제목은 그대로)
            title = d["seo"]
        if len(title) > 70:  # 12-15 검증 반영: 통념 첫 줄을 중간에서 자르면 '~고들 합니다'가 빠져 효능 주장처럼 읽힘 → 다 안 들어가면 첫 줄은 빼고(설명란에 온전히)
            title = _pt
        ld[0]["keywords"] = ", ".join(dict.fromkeys([*p["kick"].split(" · "), *p["tags"]]))
        head = (f'<meta property="article:published_time" content="{p["at"]}T09:00:00+09:00"><meta property="article:modified_time" content="{p["mod"]}T09:00:00+09:00">'
                f'<meta property="article:author" content="김박사"><meta property="article:section" content="{esc(lab or "건강")}">'
                + "".join(f'<meta property="article:tag" content="{esc(x)}">' for x in p["tags"]))
        SM_IMG[f"blog/{p['slug']}/"] = img
        w(f"blog/{p['slug']}/index.html", page(c, cat, title, body, f"blog/{p['slug']}/", desc, "blog", ld=ld,
                                                og_img=bimg or "home", og_title=p["hl"], og_type="article", head=head, low_nav=True,
                                                og_wh=(1200, 900) if bimg.startswith("b-") else (1200, 630)))
        lastmod[f"blog/{p['slug']}/"] = p["mod"]
        feed.append((p["hl"], f"blog/{p['slug']}/", desc, p["at"], blog_html_body(base, p)))
    tabs = [k for k in BLOG_LAB if any(x["tile"] == k for x in posts)]
    tabs.sort(key=lambda k: (k == "", -sum(1 for x in posts if x["tile"] == k)))
    ib = ('<div class="bart">' + blog_home("../", len(posts)) + blog_catbox(posts, tabs, None, "../")
          + f'<div class="blist">{"".join(blog_item(x, "../") for x in posts)}</div>{BLOG_PAGER}</div>' + BLOG_CSS)
    for k in tabs:  # 12-11 주제별 모음(검색어 '관절 영양제 연구' 같은 넓은 말을 받는 허브)
        xs = [x for x in posts if x["tile"] == k]
        hp = f"blog/c/{k or 'etc'}/"
        hb_ = ('<div class="bart">' + blog_home("../../../", len(posts), sub=k or "etc") + f'<h1 class="bh1">{esc(BLOG_LAB[k])} 연구 글 {len(xs)}편</h1>'
               + blog_catbox(posts, tabs, k, "../../../") + f'<div class="blist">{"".join(blog_item(x, "../../../") for x in xs)}</div>{BLOG_PAGER}</div>'
               + '<style>.bh1{font-size:19px;margin:0 0 16px}</style>' + BLOG_CSS)
        w(hp + "index.html", page(c, cat, f"{BLOG_LAB[k]} 영양제·건강 연구 글 모음 | {BLOG_NAME}", hb_, hp,
                                  f"{BLOG_LAB[k]} 관련 영양제·식품 연구 {len(xs)}편을 쉽게 풀어 쓴 김박사 건강 노트 글 모음: " + ", ".join(x["title"] for x in xs[:4]), "blog", low_nav=True,
                                  ld=[{"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{BLOG_LAB[k]} 연구 글 모음", "url": f"{base}/{hp}", "inLanguage": "ko-KR",
                                       "hasPart": [{"@type": "BlogPosting", "headline": x["hl"][:110], "url": f"{base}/blog/{x['slug']}/"} for x in xs[:30]]}]))
        lastmod[hp] = max(x["mod"] for x in xs)
    # 12-12 검색 최적화: 목록 페이지에도 구조화 데이터(블로그 + 최근 글 목록 + 이동 경로)
    w("blog/index.html", page(c, cat, f"{BLOG_NAME} | {c['name']}", ib, "blog/", "김박사가 영양제·건강 연구를 한 편씩 쉽게 풀어 쓴 글 모음.", "blog", low_nav=True,
                              ld=[{"@context": "https://schema.org", "@type": "Blog", "name": BLOG_NAME, "url": f"{base}/blog/", "inLanguage": "ko-KR",
                                   "publisher": {"@type": "Organization", "name": "김박사 월드", "url": "https://drkimworld.com/"},
                                   "blogPost": [{"@type": "BlogPosting", "headline": x["hl"][:110], "url": f"{base}/blog/{x['slug']}/", "datePublished": x["at"]} for x in posts[:30]]},
                                  {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                                      {"@type": "ListItem", "position": 1, "name": "홈", "item": base + "/"},
                                      {"@type": "ListItem", "position": 2, "name": BLOG_NAME, "item": base + "/blog/"}]}]))
    lastmod["blog/"] = posts[0]["mod"]
    return len(posts)


# ---------- 통합 검색(12-02 운영자 "통합 검색창도 하나 만들어. 제품이나 논문이나 뭐든지 찾아볼 수 있게") ----------
# 빌드 때 search.json(가이드·논문 질문·논문·성분·분류·글 맞춤·제품)을 만들고, /search/ 페이지가 브라우저에서 찾는다(서버 없음).
SEARCH_JS = r"""<script>(function(){var q=new URLSearchParams(location.search).get('q')||'',inp=document.getElementById('sq'),out=document.getElementById('sr');if(inp)inp.value=q;
function nz(s){return (s||'').toLowerCase().replace(/\s+/g,'')}
var T={g:'성분 가이드',r:'논문 정리',pp:'논문',i:'성분',c:'분류',p:'글 맞춤 제품',x:'제품'},O=['g','i','r','p','c','pp','x'];
function run(){var v=(inp&&inp.value||'').trim();if(!v){out.innerHTML='<p class=note>성분 이름, 제품 이름, 궁금한 질문(예: 마그네슘 흡수, 오메가3 심장, 루테인 20mg)을 넣어 보세요.</p>';return}
var ws=v.toLowerCase().split(/\s+/).filter(Boolean);fetch('/search.json').then(function(r){return r.json()}).then(function(D){
var hit=D.filter(function(e){var h=nz(e.n+' '+(e.s||'')+' '+(e.k||''));return ws.every(function(w){return h.indexOf(nz(w))>=0})});
hit.sort(function(a,b){var an=nz(a.n).indexOf(nz(ws[0])),bn=nz(b.n).indexOf(nz(ws[0]));return (O.indexOf(a.t)-O.indexOf(b.t))||((an<0)-(bn<0))});
if(!hit.length){out.innerHTML='<p class=note>찾는 결과가 없습니다. 성분 이름 하나로 다시 찾아보세요.</p>';return}
var g={};hit.forEach(function(e){(g[e.t]=g[e.t]||[]).push(e)});var h='<p class=note>'+hit.length+'개 찾음</p>';
O.forEach(function(t){if(!g[t])return;h+='<h2>'+T[t]+' <small>'+g[t].length+'</small></h2><ul class=srl>'+g[t].slice(0,t=='x'?40:20).map(function(e){
var ext=/^https?:/.test(e.u);return '<li><a href="'+e.u+'"'+(ext?' rel="sponsored nofollow noopener" target="_blank"':'')+'><b>'+e.n.replace(/</g,'&lt;')+'</b>'+(e.s?'<small>'+e.s.replace(/</g,'&lt;')+'</small>':'')+(t=='x'?'<em>쿠팡에서 보기 ›</em>':'')+'</a></li>'}).join('')+'</ul>'});
out.innerHTML=h})}
if(inp){inp.addEventListener('input',function(){clearTimeout(window._st);window._st=setTimeout(run,200)})}run()})()</script>
<style>.sbx{display:flex;gap:6px;margin:8px 0 14px}.sbx input{flex:1;font-size:16px;padding:11px 12px;border:2px solid #141414;border-radius:12px}.srl{list-style:none;padding:0;margin:0 0 10px}
.srl li a{display:block;padding:10px 12px;border-bottom:1px solid #eee;text-decoration:none;color:inherit}.srl b{display:block;font-size:15px}.srl small{display:block;color:var(--muted);font-size:12px;margin-top:2px}.srl em{font-style:normal;font-size:12px;color:#00704A}</style>"""


def search_index(c: dict, cat: dict, res: dict) -> list[dict]:
    E = []
    for g in c.get("guides") or []:
        E.append({"t": "g", "n": f"{g['name']} 고르는 법", "s": g.get("aka", ""), "u": f"/guide/{g['slug']}/", "k": " ".join([*(g.get("match") or []), *(g.get("keywords") or [])])})
    eps = [e for v in (res or {}).values() if isinstance(v, list) for e in v]  # load_research: {성분: [에피소드]}
    for e in eps:
        E.append({"t": "r", "n": e["question"], "s": rfix(e.get("answer", ""))[:90], "u": f"/research/{e['ingredient']}/#{e['slug']}", "k": e.get("key", "") + " " + e.get("ingredient", "")})
    try:
        papers = json.loads(RES.read_text(encoding="utf-8")).get("papers", [])
    except Exception:
        papers = []
    shown = {e["slug"]: e["ingredient"] for e in eps}
    for pp in papers:
        if not pp.get("pmid") and not any(x in shown for x in pp.get("episodes", [])):
            continue
        ep = next((x for x in pp.get("episodes", []) if x in shown), None)
        u = f"/research/{shown[ep]}/#{ep}" if ep else f"https://pubmed.ncbi.nlm.nih.gov/{pp['pmid']}/"
        E.append({"t": "pp", "n": pp["study"], "s": " · ".join(pp.get("results", []))[:90], "u": u, "k": pp.get("population", "")})
    shop = load_shop()
    for gr in shop.get("groups") or []:
        E.append({"t": "c", "n": f"{gr['name']} 영양제", "s": f"성분 {len(gr['ingredients'])}종", "u": f"/shop/{gr['slug']}/", "k": " ".join(i["name"] for i in gr["ingredients"])})
        for k, i in enumerate(gr["ingredients"]):
            E.append({"t": "i", "n": i["name"], "s": f"{gr['name']} · 제품 {len(i['items'])}개", "u": f"/shop/{gr['slug']}/#i{k}", "k": " ".join(i.get("aliases", []))})
    try:
        picks = json.loads(PICKS.read_text(encoding="utf-8"))
    except Exception:
        picks = {}
    for slug, d in picks.items():
        if d.get("items"):
            E.append({"t": "p", "n": d["title"], "s": d.get("point", ""), "u": f"/p/{slug}/", "k": " ".join(x["name"] for x in d["items"][:6])})
    seen = set()
    for g, items in (cat.get("products") or {}).items():
        for p_ in items:
            if p_["url"] not in seen:
                seen.add(p_["url"]); E.append({"t": "x", "n": p_["name"], "s": f"{p_['price']:,}원" if p_.get("price") else "", "u": p_["url"], "k": g})
    for gr in shop.get("groups") or []:
        for i in gr["ingredients"]:
            for p_ in i["items"]:
                if p_["url"] not in seen:
                    seen.add(p_["url"]); E.append({"t": "x", "n": p_["name"], "s": " · ".join(x for x in (p_.get("brand"), p_.get("form")) if x), "u": p_["url"], "k": i["name"] + " " + " ".join(i.get("aliases", []))})
    return E


def guide_body(c: dict, cat: dict, g: dict, res: dict | None = None) -> tuple[str, str]:
    others = '<h2>다른 성분 가이드</h2><nav class="chips">' + "".join(
        f'<a href="../{o["slug"]}/">{esc(o["name"])}</a>' for o in c.get("guides") or [] if o["slug"] != g["slug"]) + "</nav>"
    rows = "".join(f"<tr><td>{esc(f['text'])}</td><td>{esc(f['dose'])}</td></tr>" for f in g["functions"])
    items = gclean(c, g, (cat.get("products") or {}).get(g["slug"]) or [])
    prods = (f'<h2 id="items">{esc(g["name"])} 제품<span class="ad">광고</span></h2>'
             f'<p class="note">쿠팡 검색 결과 · 추천·보증 아님 · 1알당 값은 상품명 개수로 나눈 참고값입니다. 함량은 상품 페이지 표시사항에서 위 기준과 비교하세요.</p>'
             '<div class="sortbar"><button data-m="base" class="on">기본 순</button><button data-m="unit">1알당 값 낮은 순</button><button data-m="fast">로켓배송만</button></div>'
             f'<div class="grid" data-sub="g-{g["slug"]}">{cards(items[:20])}</div>') if items else '<p class="empty">상품 목록을 준비하고 있습니다.</p>'
    mine = shop_for_guide(load_shop(), g)
    if mine:  # 12-02: 운영자 목록(해외 직구 포함)에서 이 성분 제품
        prods += (f'<h2 id="mine">김박사 목록의 {esc(g["name"])} 제품<span class="ad">광고</span></h2><p class="note">김박사가 모아 둔 목록입니다(해외 직구 포함 — 국내 건강기능식품 표시가 없을 수 있음). 추천·보증 아님.</p>'
                  f'<div class="grid" data-sub="gm-{g["slug"]}">{"".join(shop_card(p) for p in mine)}</div>{SHOP_CSS}')
    # 12-01 운영자 "실제로 링크로 공유되는 페이지 말야 거기에서 구매 전환을 극대화 했으면 좋겠어 쓸데없는거 다 지우고":
    # 위에서부터 ① 핵심 기준 한 상자 ② 뒷면 비교표 ③ 제품(정렬) ④ 나머지(기능성 표·주의사항·고를 것·출처·자가 점검)는 접어서 아래.
    # 뺀 것: 소개 문단, 논문 상자, 영상 상자, 광고(애드센스), 다음 가이드 상자, 다른 성분 칩, 떠 있는 버튼.
    key = g.get("og_key") or g["functions"][0]["dose"]
    look = (g.get("choose") or [""])[0]
    body = f"""<h1 class="t gt">{esc(g['name'])} <small>뒷면 기준과 제품 비교</small></h1>
<div class="kbox"><p class="kk">기준 숫자 <b>{esc(key)}</b></p><p class="kl">{esc(look)}</p>
<p class="kc"><a href="#more" onclick="var d=document.getElementById('more');d&&(d.open=true)">약을 드시거나 질환이 있다면 섭취 시 주의사항 먼저 ›</a></p></div>
{compare_box(c, g)}
{prods}
<p class="pl" style="margin:18px 0 6px;font-size:13px;font-weight:800;color:var(--muted)">{esc(g['name'])} 고르는 분께 이 비교를 보내 주세요</p>{share_bar(False)}<style>{SHARE_CSS}</style>{SHARE_JS}
{cm_box(g["slug"])}
<details id="more" class="more"><summary>기능성·주의사항·고르는 법 자세히</summary>
{profile_box(c, g)}
<h2 id="fn">식약처가 인정한 기능성 <small>{esc(g['aka'])}</small></h2>
<table class="fn"><thead><tr><th>기능성 내용(인정 문구)</th><th>1일 섭취량 기준</th></tr></thead><tbody>{rows}</tbody></table>
<p class="note">기능성 문구는 그 기능성 원료를 기준 섭취량만큼 넣어 인정받은 '건강기능식품'에만 표시할 수 있습니다. 같은 성분 이름이어도 일반식품에는 이 기능성이 없습니다.</p>
<h2 id="cautions">섭취 시 주의사항</h2><div class="box"><ul class="ck">{"".join(f"<li>{esc(x)}</li>" for x in g['cautions'])}</ul></div>
<h2>고를 때 확인할 것</h2><ul class="ck">{"".join(f"<li>{esc(x)}</li>" for x in g['choose'])}</ul>
<h2>출처</h2><ul class="src">{"".join(f'<li><a href="{esc(s["url"])}" rel="nofollow noopener" target="_blank">{esc(s["title"])}</a></li>' for s in g['sources'])}</ul>
<p class="note">내용 확인일 {esc(g['verified'])}. 기준은 바뀔 수 있으니 제품 표시사항과 식품안전나라에서 함께 확인하세요.</p></details>
<style>.gt{{font-size:22px;margin:12px 0 8px}}.gt small{{display:block;font-size:14px;color:var(--muted);font-weight:600}}
.kbox{{padding:12px 14px;border-radius:14px;background:var(--soft);margin:0 0 12px}}.kbox p{{margin:2px 0;font-size:14px}}.kk b{{font-size:20px;color:#00704A}}.kc a{{font-size:13px}}
details.more{{margin:22px 0;border-top:1px solid #ddd;padding-top:10px}}details.more summary{{cursor:pointer;font-weight:800;padding:10px 0}}</style>"""
    desc = f"{g['name']}({g['aka']}) 식약처 인정 기능성 문구, 1일 섭취량 기준, 섭취 시 주의사항과 고를 때 확인할 것을 한 페이지에 정리했습니다."
    return body, desc


# ---------- 논문 정리(2026-11-26 운영자 "제품 별로 그동안 쌓인 리서치들이 잘 연결되서 고객에게 백분 도움 되는 구조") ----------
# 질병 결과는 '그 연구에서 이렇게 나왔다'로만, 상품 진열·쿠팡 링크가 없는 별도 페이지(/research/)에 둔다.
# 가이드에서는 중립 문구 상자 하나로만 연결한다(질병 문장을 상품 옆에 두지 않음, HEALTH_CHANNEL 2장).
RES_FIX = (("결핍 치료에", "결핍 보충에"), ("가짜약보다", "가짜약과 비교해"))


def rfix(t: str) -> str:
    for a, b in RES_FIX:
        t = t.replace(a, b)
    return t


def load_research(path: Path = RES, today: str | None = None) -> dict:
    """{성분: [편…]} — 공개일이 지난 편만, 최신 순. 편마다 papers(그 편 논문 카드) 붙임."""
    if not path.exists():
        return {}
    r = json.loads(path.read_text(encoding="utf-8"))
    today = today or dt.datetime.now(KST).date().isoformat()
    pp = {}
    for x in r.get("papers") or []:
        for e in x.get("episodes") or []:
            pp.setdefault(e, []).append(x)
    out: dict = {}
    for e in r.get("episodes") or []:
        if (e.get("date") or "9999") > today:
            continue
        out.setdefault(e["ingredient"], []).append({**e, "papers": pp.get(e["slug"], [])})
    for v in out.values():
        v.sort(key=lambda e: e["date"], reverse=True)
    return out


def research_box(c: dict, g: dict, eps: list) -> str:
    """가이드 위쪽 상자: 질문 수·논문 수·영상 수 + 연구 정리 링크(질병 문장 없이)."""
    if not eps:
        return ""
    n_p = len({x["study"] for e in eps for x in e["papers"]})
    n_v = sum(bool(e["long"]) + bool(e["short"]) for e in eps)
    return (f'<a class="rbox" href="../../research/{g["slug"]}/" onclick="hmEv&&hmEv(\'research-box\')"><span class="rk">논문으로 따져 봤습니다</span>'
            f'<b>{esc(g["name"])} 연구 정리</b><span class="rn">질문 {len(eps)}개 · 논문 {n_p}편 · 영상 {n_v}편</span><span class="rg">보기 ›</span></a>')


def ep_html(e: dict) -> str:
    vids = []
    if e["long"]:
        vids.append(f'<a class="rv" href="https://youtu.be/{esc(e["long"])}" target="_blank" rel="noopener" onclick="hmEv&&hmEv(\'research-yt\')"><img loading="lazy" src="https://i.ytimg.com/vi/{esc(e["long"])}/mqdefault.jpg" alt=""><span>영상(롱폼)</span></a>')
    if e["short"]:
        vids.append(f'<a class="rv sh" href="https://youtube.com/shorts/{esc(e["short"])}" target="_blank" rel="noopener" onclick="hmEv&&hmEv(\'research-yt\')"><img loading="lazy" src="https://i.ytimg.com/vi/{esc(e["short"])}/mqdefault.jpg" alt=""><span>쇼츠 1분</span></a>')
    rows = "".join(
        f'<tr><td>{(f"<a href={chr(34)}https://pubmed.ncbi.nlm.nih.gov/{esc(x[chr(112)+chr(109)+chr(105)+chr(100)])}/{chr(34)} target=_blank rel={chr(34)}nofollow noopener{chr(34)}>" + esc(x["study"]) + "</a>") if x["pmid"] else esc(x["study"])}</td>'
        f'<td>{esc(rfix(x["population"]))}</td><td>{"<br>".join(esc(rfix(t)) for t in x["results"])}</td></tr>' for x in e["papers"])
    tbl = (f'<details class="rp"><summary>근거 논문 {len(e["papers"])}편 보기</summary><div class="tw"><table class="fn"><thead><tr><th>연구</th><th>대상</th><th>결과</th></tr></thead><tbody>{rows}</tbody></table></div></details>') if rows else ""
    return (f'<article class="re" id="{esc(e["slug"])}"><p class="ra"><span>{esc(e["angle"].split("(")[0].split("·")[0])}</span>{esc(e["date"])}</p>'
            f'<h2>{esc(rfix(e["question"]))}</h2><p class="rans"><b>정리</b> {esc(rfix(e["answer"]))}</p>'
            f'<p class="rkey"><b>핵심 숫자</b> {esc(rfix(e["key"]))}</p>{"<div class=rvs>" + "".join(vids) + "</div>" if vids else ""}{tbl}</article>')


RES_NOTE = ("연구 결과를 정리한 일반 정보입니다. 특정 제품의 효능·효과를 뜻하지 않으며, 진단과 진료를 대신하지 않습니다. "
            "숫자는 PubMed 초록에서 확인한 값이고, 관찰 연구·하위 분석은 그렇게 적었습니다. 드시는 약이 있거나 수치·증상이 있다면 의사·약사와 먼저 상담하세요.")


def research_more(name: str, posts: list) -> str:
    """12-29 검색으로 논문 정리에 온 사람이 다음에 읽을 글: 같은 성분을 다룬 최근 글 4편."""
    k = name.replace(" ", "")
    xs = [x for x in posts if not x.get("note") and k in (x["kick"] + x["title"]).replace(" ", "")][:4]
    if not xs:
        return ""
    return (f'<h2>{esc(name)} 연구를 한 편씩 쉽게 풀어 쓴 글</h2><ul class="rmore">'
            + "".join(f'<li><a href="../../blog/{esc(x["slug"])}/">{esc(x["hl"])}</a></li>' for x in xs) + "</ul>")


def research_pages(c: dict, cat: dict, res: dict, base: str, org: dict, w, lastmod: dict) -> None:
    guides = [g for g in c.get("guides") or [] if res.get(g["slug"])]
    if not guides:
        return
    idx = []
    bp = blog_posts()
    for g in guides:
        eps = res[g["slug"]]
        qs = "".join(f'<li><a href="{g["slug"]}/#{esc(e["slug"])}">{esc(rfix(e["question"]))}</a></li>' for e in eps)
        idx.append(f'<section class="ri"><h2><a href="{g["slug"]}/">{esc(g["name"])}</a><small>질문 {len(eps)}개</small></h2><ul>{qs}</ul></section>')
    w("research/index.html", page(c, cat, f"영양제 논문 정리 — 성분별로 따져 본 질문 | {c['name']}",
                                 f'<p class="crumb"><a href="../">홈</a> › 논문 정리</p><h1 class="t">영양제, 논문으로 따져 봤습니다</h1>'
                                 f'<p class="lead">김박사 건강월드 영상마다 확인한 대형 임상·메타분석을 성분별로 모았습니다. 질문을 누르면 결론·핵심 숫자·근거 논문·영상을 한 번에 볼 수 있어요.</p>'
                                 f'<p class="rnote">{esc(RES_NOTE)}</p>' + "".join(idx),
                                 "research/", "오메가3·비타민D·루테인·밀크씨슬 등 영양제마다 대형 임상·메타분석이 어떤 결론을 냈는지 성분별로 정리했습니다.", "research"))
    lastmod["research/"] = max(e["date"] for v in res.values() for e in v)
    for g in guides:
        eps = res[g["slug"]]
        pth = f"research/{g['slug']}/"
        toc = "".join(f'<li><a href="#{esc(e["slug"])}">{esc(rfix(e["question"]))}</a></li>' for e in eps)
        body = (f'<p class="crumb"><a href="../../">홈</a> › <a href="../">논문 정리</a> › {esc(g["name"])}</p>'
                f'<h1 class="t">{esc(g["name"])}, 논문으로 따져 본 질문 {len(eps)}개</h1>'
                f'<p class="rnote">{esc(RES_NOTE)}</p><nav class="rtoc"><b>이 페이지의 질문</b><ol>{toc}</ol></nav>'
                + "".join(ep_html(e) for e in eps)
                + research_more(g["name"], bp)
                + f'<a class="rbox go" href="../../guide/{g["slug"]}/" onclick="hmEv&&hmEv(\'research-guide\')"><span class="rk">고를 때</span><b>{esc(g["name"])} 식약처 인정 기능성·하루 섭취량·주의사항</b><span class="rg">가이드 보기 ›</span></a>'
                + '<h2>다른 성분 논문 정리</h2><nav class="chips">' + "".join(f'<a href="../{o["slug"]}/">{esc(o["name"])}</a>' for o in guides if o["slug"] != g["slug"]) + "</nav>")
        desc = f"{g['name']}: " + " · ".join(rfix(e["question"]) for e in eps[:4])
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": f"{g['name']}, 논문으로 따져 본 질문 {len(eps)}개", "description": desc[:300],
               "inLanguage": "ko-KR", "dateModified": eps[0]["date"], "author": org, "publisher": org, "mainEntityOfPage": base + "/" + pth}]
        w(pth + "index.html", page(c, cat, f"{g['name']} 논문 정리 — {eps[0]['question'][:40]} | {c['name']}", body, pth, desc[:160], "research", ld=ld))
        lastmod[pth] = eps[0]["date"]



# ---------- 네이버 블로그 보내기(2026-11-29 운영자 "휴대폰으로 하되 … 2번 해봐") ----------
# 네이버 블로그 글쓰기 API는 2020-05 종료 → 자동 발행 대신 운영자가 휴대폰에서 [네이버 블로그로 보내기](공유) → 발행.
# 초안: 저장소 social/naver_health/drafts/<slug>.md (첫 줄 '# 제목', 둘째 줄 '태그: a, b', 나머지 본문). /n/ 는 noindex·robots 제외.
def naver_page(c: dict, cat: dict, w, root: Path) -> int:
    d = root / "social" / "naver_health" / "drafts"
    items = []
    for f in sorted(d.glob("*.md"), reverse=True) if d.exists() else []:
        t = f.read_text(encoding="utf-8").strip().split("\n")
        if not t or not t[0].startswith("# "):
            continue
        title = t[0][2:].strip(); tags = ""; rest = t[1:]
        if rest and rest[0].startswith("태그:"):
            tags = rest[0][3:].strip(); rest = rest[1:]
        body = "\n".join(rest).strip()
        # 11-30 운영자 "사진도 넣어 보내기에, 왜 링크가 없어?": static/social/health/naver/<slug>/*.png 를 사진으로 같이 보낸다.
        slug = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", f.stem)
        pics = sorted(p.relative_to(root).as_posix() for p in (root / "static/social/health/naver" / slug).glob("*.png"))
        if pics:
            body = "\n".join(l for l in body.split("\n") if not l.strip().startswith("[사진")).strip()
        link = (re.findall(r"https://health\.drkimworld\.com/\S+", body) or [""])[-1]
        if tags:
            body += "\n\n" + " ".join("#" + x.strip().replace(" ", "") for x in tags.split(",") if x.strip())
        items.append({"id": f.stem, "title": title, "body": body, "pics": ["https://drkimworld.com/" + x for x in pics], "url": link})
    cards = "".join(
        f'<section class="nv" data-id="{esc(x["id"])}"><h2>{esc(x["title"])}</h2><p class="note">{esc(x["id"])} · {len(x["body"])}자</p>'
        f'<div class="nb"><button data-a="share">① 사진 보내기(본문 자동 복사)</button><button data-a="txt">글만 보내기</button><button data-a="t">제목 복사</button><button data-a="b">본문 복사</button>'
        f'<a class="btn" href="https://m.blog.naver.com/PostWriteForm.naver">글쓰기 열기</a><button data-a="done">발행했어요</button></div>'
        + (f'<p class="note">사진 {len(x["pics"])}장 — 공유에 안 붙으면 길게 눌러 저장 후 글쓰기에서 넣기</p><div class="ph">' + "".join(f'<a href="{esc(u)}" download><img src="{esc(u)}" alt="" loading="lazy"></a>' for u in x["pics"]) + "</div>" if x["pics"] else "")
        + f'<details><summary>본문 보기</summary><pre>{esc(x["body"])}</pre></details></section>' for x in items) or "<p>보낼 초안이 없습니다.</p>"
    js = ("<script>try{localStorage.setItem('hm_nt','1')}catch(e){}var D=" + json.dumps({x["id"]: x for x in items}, ensure_ascii=False).replace("</", "<\\/") + ";"
          "function cp(t,b){navigator.clipboard.writeText(t).then(function(){b.textContent='복사됨 ✓'})}"
          # 사진(파일)+제목+본문+링크를 한 번에 공유. 파일 공유가 안 되는 기기는 글+링크만.
          # 11-30 운영자 "이미지만 붙고 본문은 안 가": 네이버 앱은 파일을 받으면 글을 버림 → 본문을 먼저 클립보드에 복사하고 사진만 공유(글쓰기 화면에서 길게 눌러 붙여넣기).
          # 사진은 페이지 열 때 미리 받아 둔다(공유는 누른 직후여야 함). '글만 보내기'는 제목·본문·링크만.
          "var PF={};Object.keys(D).forEach(function(k){var x=D[k];if(x.pics&&x.pics.length)Promise.all(x.pics.map(function(u,i){return fetch(u).then(function(r){return r.blob()}).then(function(bl){return new File([bl],x.id+'-'+(i+1)+'.png',{type:'image/png'})})})).then(function(fs){PF[k]=fs}).catch(function(){})});"
          "function share(x,b,textOnly){var t=x.title+'\\n\\n'+x.body;var fs=PF[x.id];"
          "if(!textOnly&&fs&&navigator.canShare&&navigator.canShare({files:fs})){try{navigator.clipboard.writeText(t)}catch(e){}"
          "b.textContent='본문 복사됨 → 글쓰기에서 붙여넣기';navigator.share({files:fs}).catch(function(){});return}"
          "var d={title:x.title,text:t};if(x.url)d.url=x.url;if(navigator.share){navigator.share(d).catch(function(){})}else cp(t,b)}"
          "document.querySelectorAll('.nv').forEach(function(s){var x=D[s.dataset.id];try{if(localStorage.getItem('nv_'+x.id))s.classList.add('dn')}catch(e){}"
          "s.querySelectorAll('button').forEach(function(b){b.onclick=function(){var a=b.dataset.a;"
          "if(a==='share'){share(x,b,false)}else if(a==='txt'){share(x,b,true)}"
          "else if(a==='t')cp(x.title,b);else if(a==='b')cp(x.body,b);else if(a==='done'){try{localStorage.setItem('nv_'+x.id,'1')}catch(e){}s.classList.add('dn')}}})});</script>")
    css = "<style>.nv{border:2px solid #111;padding:12px;margin:14px 0}.nv.dn{opacity:.4}.nb{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}.nb button,.nb .btn{padding:10px 12px;font-size:15px}.nv pre{white-space:pre-wrap;font:inherit}.ph{display:flex;gap:6px;overflow-x:auto}.ph img{width:110px;border:1px solid #ccc}</style>"
    body = (css + '<h1 class="t">네이버 블로그 보내기</h1><p class="note">운영자용. ① 사진 보내기 → 공유 목록에서 \'네이버 블로그\' → 글쓰기 화면 본문 자리를 길게 눌러 붙여넣기(본문은 이미 복사됨) → 발행. '
            '공유 목록에 없으면 ② 제목 복사·본문 복사 → 글쓰기 열기에 붙여넣기. 하루 1~2편.</p>' + cards + js)
    w("n/index.html", page(c, cat, "네이버 블로그 보내기", body, "n/", "운영자용", noindex=True))
    return len(items)

GO = Path(__file__).resolve().parent.parent / "health/go.json"
GO_HTML = ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
           '<meta http-equiv="refresh" content="0;url={to}"><link rel="canonical" href="{to}"><title>김박사 건강몰</title>'
           '<script>location.replace({js})</script></head><body><a href="{to}">김박사 건강몰로 이동</a></body></html>')


def go_links() -> dict:
    """짧은 주소 표(health/go.json): 숫자 → /p/<to>/?utm_source=youtube&utm_medium=typed&utm_campaign=<c>-short. 맞춤 페이지가 없거나 숫자가 아니면 오류."""
    if not GO.exists():
        return {}
    g = json.loads(GO.read_text(encoding="utf-8"))
    picks = json.loads(PICKS.read_text(encoding="utf-8"))
    out = {}
    for k, v in g.items():
        if k == "_":
            continue
        if not k.isdigit():
            raise SystemExit(f"go.json: 짧은 주소는 숫자만 ({k})")
        if not (picks.get(v["to"]) or {}).get("items"):
            raise SystemExit(f"go.json {k}: 맞춤 페이지 없음 ({v['to']})")
        out[k] = f"/p/{v['to']}/?utm_source=youtube&utm_medium=typed&utm_campaign={v['c']}-short"
    return out


def build(c: dict, cat: dict, out: Path) -> int:
    global KAKAO_KEY
    KAKAO_KEY = str(c.get("kakao_js_key") or "").strip()
    errs = check(c)
    if errs:
        for e in errs:
            print(f"::error title=김박사 건강몰 검사::{e}")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    base = c["url"].rstrip("/")
    today = dt.datetime.now(KST).date().isoformat()
    w = lambda rel, s: ((out / rel).parent.mkdir(parents=True, exist_ok=True), (out / rel).write_text(s, encoding="utf-8"))
    # 웹앱 설치(11-30): 앱 정보 + 서비스 워커 + 오프라인 안내
    (out / "manifest.webmanifest").write_text(json.dumps({
        "id": "/", "name": c["name"], "short_name": "건강몰", "description": c.get("tagline", ""), "lang": "ko",
        "start_url": "/?utm_source=pwa&utm_medium=app", "scope": "/", "display": "standalone",
        "background_color": "#FFFFFF", "theme_color": "#141414", "categories": ["health", "shopping"],
        "icons": [{"src": "/og/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/og/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/og/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
        "shortcuts": [{"name": "성분 가이드", "url": "/guide/?utm_source=pwa&utm_medium=shortcut"}]}, ensure_ascii=False), encoding="utf-8")
    (out / "sw.js").write_text(SW_JS, encoding="utf-8")
    # 12-08 운영자 "쇼츠 화면안에 몰 주소를 넣어놔서 직접 치고도 들어올수 있도록. 주소는 최대한 간결하게": /<숫자>/ → 맞춤 페이지
    for code, to in go_links().items():
        w(f"{code}/index.html", GO_HTML.format(to=html.escape(to), js=json.dumps(to)))
    w("admin/index.html", page(c, cat, f"관리 | {c['name']}", ADMIN_HTML, "admin/", "운영자 화면", noindex=True))
    w("me/index.html", page(c, cat, f"내 목록 | {c['name']}", '<div id="hm-mepage"><h1 class="t">내 목록</h1><p>불러오는 중…</p></div>', "me/", "저장한 제품·최근 본 것", noindex=True))
    w("offline/index.html", page(c, cat, f"연결이 끊겼습니다 | {c['name']}", '<h1 class="t">인터넷 연결이 끊겼습니다</h1><p>연결되면 다시 열어 주세요.</p>', "offline/", "오프라인", noindex=True))
    # 링크 미리보기 그림(scripts/health_og.py 가 만든 health/og/*.png)
    (out / "og").mkdir(parents=True, exist_ok=True)
    for png in (Path(__file__).resolve().parent.parent / "health/og").glob("*.png"):
        (out / "og" / png.name).write_bytes(png.read_bytes())
    guides = c.get("guides") or []
    res = load_research(today=today)
    _bp = blog_posts()
    cat = {**cat, "has_research": bool(res), "has_blog": bool(_bp)}
    org = {"@type": "Organization", "name": "김박사 월드", "url": "https://drkimworld.com/"}
    gl = '<div class="gl">' + "".join(
        f'<a class="gc" style="--c:{GCOL.get(g["slug"], "#0F8A5F")}" href="{{up}}guide/{g["slug"]}/"><b>{esc(g["name"])}</b><small>{esc(g["aka"])}</small><p>{esc(g["functions"][0]["text"])}</p></a>' for g in guides) + "</div>"
    # 홈
    best = clean(cat.get("best") or [], c.get("drop_words") or [], [m for g in guides for m in g.get("match") or []])
    cat = {**cat, "best_shown": bool(best)}
    prods = cat.get("products") or {}
    chips = '<nav class="chips" aria-label="성분">' + "".join(f'<a href="#{g["slug"]}">{esc(g["name"])}</a>' for g in guides if prods.get(g["slug"])) + "</nav>"
    # 12-01 운영자 "랜딩 페이지에 쓸데없는게 너무 많아. 설문지 그리고 제품 목록으로 바로 나왔으면 좋겠어":
    # 홈 = 3문항 설문(관심 → 복용 약 → 먼저 볼 것) + 성분별 상품 목록뿐. 소개 상자·가이드 카드·논문 상자·베스트는 홈에서 뺐다(각 페이지는 그대로).
    rows = []
    for g in guides:
        items = gclean(c, g, prods.get(g["slug"]) or [])
        if items:
            rows.append(f'<section class="row" id="{g["slug"]}" data-g="{g["slug"]}"><h2>{esc(g["name"])}<span class="ad">광고</span><a class="more" href="guide/{g["slug"]}/">고르는 법 먼저 보기 ›</a></h2>'
                        f'<div class="grid" data-sub="h-{g["slug"]}">{"".join(card(p) for p in items[:5])}</div></section>')
    # 12-02 운영자 "여긴 왜 업데이트 안 해"(홈 '성분별 제품'): 전체 제품 12개 분류도 같은 목록에 줄로(분류마다 6개 + 전체 보기)
    _groups = load_shop().get("groups") or []
    for gr in _groups:
        its, seen_u = [], set()
        for i in gr["ingredients"]:
            for p_ in i["items"]:
                if p_["url"] not in seen_u:
                    seen_u.add(p_["url"]); its.append(p_)
        if its:
            rows.append(f'<section class="row" id="s-{gr["slug"]}"><h2>{esc(gr["name"])}<span class="ad">광고</span><a class="more" href="shop/{gr["slug"]}/">전체 {len(its)}개 보기 ›</a></h2>'
                        f'<div class="grid" data-sub="hs-{gr["slug"]}">{"".join(shop_card(p_) for p_ in its[:6])}</div></section>')
    chips = chips.replace("</nav>", "".join(f'<a href="#s-{gr["slug"]}">{esc(gr["name"])}</a>' for gr in _groups) + "</nav>")
    # 12-02 운영자 "이거 쓰기가 너무 어려워. 필요한 사람에게 필요한 제품이 이어지도록": 22개 보기·3단계를 없애고
    # 고민 11개 중 하나만 누르면 바로 아래에 그 고민의 성분 칩 + 제품 카드가 열린다(약 복용 질문은 주의사항 링크로 대신).
    # 보기 이름은 분류 이름 수준(효능 단정 없음). 가이드가 있는 성분은 1알당 값이 붙은 가이드 상품 목록을 먼저 보여 준다.
    TILES = [("eye", "눈", "루테인·지아잔틴", ["lutein"]), ("heart", "혈관·혈행", "오메가3·코엔자임Q10", ["omega3", "coq10"]),
             ("gut", "장·소화", "유산균·소화효소", ["probiotics"]), ("joint", "관절·뼈", "MSM·콜라겐·비타민D", ["vitamin-d"]),
             ("liver", "간 건강", "밀크씨슬·글루타치온", ["milk-thistle"]), ("vitamins", "기본 비타민", "멀티·B·C", ["vitamin-c"]),
             ("minerals", "미네랄·근육 경련", "마그네슘·아연", ["magnesium"]), ("brain", "수면·스트레스", "테아닌·가바", []),
             ("men-women", "남성·여성", "쏘팔메토·아르기닌", ["saw-palmetto"]), ("aging", "피로·면역·노화", "홍삼·퀘르세틴", ["red-ginseng"]),
             ("protein", "운동·단백질", "크레아틴·유청", []), ("exercise", "운동·건강 도구", "밴드·만보기·혈압계", []),
             ("beauty", "피부·화장품", "선크림·보습제", []), ("toy", "놀이·교구", "블록·그림책·퍼즐", []),
             ("food", "식품·먹거리", "요거트·견과·귀리", []),
             ("life", "생활용품·습관", "치실·물병·타이머", []), ("study", "교육·학습", "노트·단어 카드", [])]
    gmap = {g["slug"]: g for g in guides}
    sgrp = {gr["slug"]: gr for gr in _groups}
    tiles, tpls = [], []
    _posts = post_list()
    for t, lab, hint, gds in TILES:
        ks = []
        for gs in gds:
            g = gmap.get(gs)
            items = gclean(c, g, prods.get(gs) or []) if g else []
            if items:
                ks.append(g["name"]); tpls.append(f'<template data-k="{esc(t)}|{esc(g["name"])}" data-gd="{gs}">{cards(items[:6])}</template>')
        gr = sgrp.get(t)
        for i in sorted((gr or {}).get("ingredients") or [], key=lambda i: -len(i["items"])):
            if len(ks) >= 7:
                break
            if i["name"] in ks or not i["items"]:
                continue
            gd = next((g["slug"] for g in guides if g["name"] == i["name"]), "")
            ks.append(i["name"]); tpls.append(f'<template data-k="{esc(t)}|{esc(i["name"])}"{f" data-gd={gd}" if gd else ""}>{"".join(shop_card(p_) for p_ in i["items"][:6])}</template>')
        _tp = [x for x in _posts if x[2] == t]
        if t in KIND_NOTE:  # 운동 도구·화장품·교구: 성분 대신 글 맞춤 페이지마다 칩 하나(약 문구 대신 운동 안내)
            for _s, _d, _ in _tp:
                k_ = _d.get("kw") or _d["title"]
                if k_ not in ks:
                    ks.append(k_); tpls.append(f'<template data-k="{esc(t)}|{esc(k_)}" data-nt="{esc(_d.get("tile_note") or KIND_NOTE[t])} &lt;a href=&quot;p/{_s}/&quot;&gt;글에서 말한 기준 보기 ›&lt;/a&gt;">{cards(_d["items"][:6])}</template>')
        if _tp:
            tpls.append(f'<template data-p="{t}"><p>김박사 글에서 말한 기준으로 고르기</p><div class="pks">{"".join(post_link(*x[:2]) for x in _tp)}</div></template>')
        if ks:
            more = f"shop/{t}/" if gr else (f"guide/{gds[0]}/" if gds else f"p/#t-{t}")
            tiles.append(f'<button type="button" data-t="{t}" data-m="{more}" data-ks="{esc(json.dumps(ks, ensure_ascii=False))}">{esc(lab)}<small>{esc(hint)}</small></button>')
    home = [seen_box(_posts), find_box(_posts, guides), '<section class="qz" id="quiz"><h1>어디가 신경 쓰이세요?</h1><p class="qs">하나만 누르시면 바로 아래에 맞는 제품이 나옵니다.</p>'
            f'<div class="qo">{"".join(tiles)}</div>'
            '<div class="qp" hidden><h2></h2><div class="qpp"></div><div class="qi"></div><div class="grid" data-sub="quiz"></div><p class="qn"></p><a class="qm" href="shop/"></a></div>'
            + '<div id="qtpl" data-src="quiz-t.txt" hidden></div></section>']
    # 12-12 검색 최적화(휴대폰 속도): 고민별 제품 카드 묶음(<template> 약 410KB)을 첫 화면 HTML에서 빼 따로 둔 파일로 — 쉴 때 미리 받고, 누르면 바로 씀
    w("quiz-t.txt", "".join(tpls))
    # 12-02 운영자 "홈 화면에 전체 제품 업데이트가 안됐어": 전체 제품(분류 12개) 칸을 설문 바로 아래, 첫 화면 가까이에
    _sg = load_shop().get("groups") or []
    if _sg:
        n_shop = len({p["url"] for g_ in _sg for i in g_["ingredients"] for p in i["items"]})
        home.append(f'<h2 class="sec" id="all">영양제 전체 제품 {n_shop}개<small>분류를 누르면 성분별로 모아 보여 드립니다</small></h2><div class="sg">'
                    + "".join(f'<a href="shop/{g_["slug"]}/"><b>{esc(g_["name"])}</b><small>제품 {len({p["url"] for i in g_["ingredients"] for p in i["items"]})}개 · '
                              f'{esc(", ".join(i["name"] for i in sorted(g_["ingredients"], key=lambda i: -len(i["items"]))[:3]))}</small></a>' for g_ in _sg)
                    + f'</div><p class="cta"><a class="btn" href="shop/">전체 제품 {n_shop}개 한눈에 보기 ›</a></p>{SHOP_CSS}')
    if _bp:  # 12-11 검색 노출: 홈에서 최신 블로그 글로 바로 가는 링크(내부 링크)
        home.append(f'<h2 class="sec" id="blog">{BLOG_NAME}<small>영양제·건강 연구를 한 편씩 풀어 쓴 글</small></h2>'
                    + "".join(blog_item(x, "") for x in _bp[:5]) + f'<p class="cta"><a class="btn" href="blog/">글 {len(_bp)}편 모두 보기 ›</a></p>' + BLOG_CSS)
    if _posts:
        home.append('<h2 class="sec" id="posts">김박사 글 기준으로 고르기<small>Threads 글에서 말씀드린 조건과 그에 맞는 제품</small></h2>'
                    f'<div class="pks">{"".join(post_link(*x[:2]) for x in _posts[:6])}</div>'
                    f'<p class="cta"><a class="btn" href="p/">글 기준 {len(_posts)}개 모두 보기 ›</a></p>')
    home.append(POST_CSS)
    if rows:
        home.append('<div id="hm-trend" hidden></div>')
        home.append('<h2 class="sec" id="list">성분별 제품<small>쿠팡 검색 결과·김박사 목록 · 추천·보증 아님</small></h2>' + chips + '<div id="rows">' + "".join(rows) + '</div>' + SHOP_CSS)

    home.append(cm_box("home"))
    home.append(QUIZ_JS)
    w("index.html", page(c, cat, f"{c['name']} — {c['tagline']}", "".join(home), "", "오메가3·루테인·밀크씨슬·홍삼 등 영양제의 식약처 인정 기능성, 하루 섭취량, 섭취 시 주의사항을 성분별로 정리한 가이드.", "home",
                         ld=[{"@context": "https://schema.org", "@type": "WebSite", "name": c["name"], "url": base + "/", "inLanguage": "ko-KR", "publisher": org}], ads=False))
    # 가이드 목록
    w("guide/index.html", page(c, cat, f"영양제 성분 가이드 | {c['name']}", '<p class="crumb"><a href="../">홈</a> › 성분 가이드</p><h1 class="t">영양제 성분 가이드</h1><p class="lead">성분마다 식약처 인정 기능성, 1일 섭취량 기준, 섭취 시 주의사항, 고를 때 확인할 것을 정리했습니다.</p>' + gl.replace("{up}", "../"),
                              "guide/", "영양제 성분별 식약처 인정 기능성·하루 섭취량·주의사항 가이드 모음.", "guide",
                              ld=[{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                                  {"@type": "ListItem", "position": 1, "name": "홈", "item": base + "/"},
                                  {"@type": "ListItem", "position": 2, "name": "성분 가이드", "item": base + "/guide/"}]}]))
    # 가이드
    lastmod = {"": today, "guide/": today}
    feed = []  # RSS(rss.xml): 가이드·논문 정리, 네이버 서치어드바이저 RSS 제출용
    for g in guides:
        body, desc = guide_body(c, cat, g, res)
        _gb = [x for x in _bp if x.get("guide") == g["slug"] or g["name"] in x["title"]][:6]
        if _gb:  # 12-11 성분 가이드 → 그 성분을 다룬 블로그 글(내부 링크)
            body += f'<h2>{BLOG_NAME}: {esc(g["name"])} 관련 글</h2>' + "".join(blog_item(x, "../../") for x in _gb) + BLOG_CSS
        p = f"guide/{g['slug']}/"
        title = f"{g['name']} 고르는 법: 식약처 기능성·하루 섭취량·주의사항 | {c['name']}"
        ld = [{"@context": "https://schema.org", "@type": "Article", "headline": f"{g['name']} 고르는 법: 식약처 기능성·하루 섭취량·주의사항",
               "description": desc, "inLanguage": "ko-KR", "dateModified": g["verified"], "author": org, "publisher": org, "mainEntityOfPage": base + "/" + p},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "홈", "item": base + "/"},
                  {"@type": "ListItem", "position": 2, "name": "성분 가이드", "item": base + "/guide/"},
                  {"@type": "ListItem", "position": 3, "name": g["name"], "item": base + "/" + p}]}]
        # 11-30 제미나이: og:title 은 짧게 클릭 명분(1알당 값 비교)부터, 검색용 <title> 은 그대로
        w(p + "index.html", page(c, cat, title, body, p, desc, g["slug"], ld=ld, og_title=f"{g['name']} 뒷면·1알당 값 비교 ({g['og_key']})" if g.get("og_key") else None,
                                  og_img=g["slug"] if (Path(__file__).resolve().parent.parent / f"health/og/{g['slug']}.png").exists() else "home", ads=False))
        seen = [x.get("seen", "") for x in (cat.get("products") or {}).get(g["slug"]) or []]
        lastmod[p] = max([g["verified"]] + seen)
        feed.append((f"{g['name']} 고르는 법: 식약처 기능성·하루 섭취량·주의사항", p, desc, lastmod[p], rss_guide_html(base, g, p)))
    for g in guides:  # 논문 정리(성분마다 최신 질문)
        eps = res.get(g["slug"]) or []
        if eps:
            feed.append((f"{g['name']} 논문 정리 — {rfix(eps[0]['question'])}", f"research/{g['slug']}/",
                         f"{g['name']}: " + " · ".join(rfix(e["question"]) for e in eps[:4]), eps[0]["date"], rss_research_html(base, g, eps)))
    research_pages(c, cat, res, base, org, w, lastmod)
    n_shop = shop_pages(c, cat, w, lastmod, today)
    n_post = post_pages(c, cat, w, lastmod)
    blog_pages(c, cat, w, lastmod, feed)
    _pl = post_list()
    if _pl:
        _lab = TILE_LAB
        _body = ('<p class="crumb"><a href="../">홈</a> › 글 기준으로 고르기</p><h1 class="t">김박사 글 기준으로 고르기</h1>'
                 '<p class="lead">Threads 글에서 말씀드린 연구 조건(성분·하루 양·형태)을 기준으로 정리하고, 그 기준에 맞는 제품만 모았습니다.</p>')
        for k, v in _lab.items():
            xs = [x for x in _pl if x[2] == k]
            if xs:
                _body += f'<h2 class="sec" id="t-{k or "etc"}">{esc(v)}</h2><div class="pks">{"".join(post_link(x[0], x[1], "../") for x in xs)}</div>'
        _body += '<p class="note">쿠팡 파트너스 링크가 포함된 목록이며 추천·보증이 아닙니다.</p>' + POST_CSS
        w("p/index.html", page(c, cat, f"글 기준으로 고르기 | {c['name']}", _body, "p/", "김박사 Threads 글에서 말한 기준과 그에 맞는 영양제·운동 도구 제품 목록.", ""))
        lastmod["p/"] = max([v for k, v in lastmod.items() if k.startswith("p/")] or [today])
    sidx = search_index(c, cat, res)
    (out / "search.json").write_text(json.dumps(sidx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    _pt = ROOT / "health/post_tags.json"  # 12-02 관리 화면 '글 키워드별 성적'(운영 저장소 hw_post_tags.py 가 씀 — 키워드·Threads 조회만, 매출 없음)
    if _pt.exists():
        (out / "post_tags.json").write_text(_pt.read_text(encoding="utf-8"), encoding="utf-8")
    w("search/index.html", page(c, cat, f"검색 | {c['name']}", '<h1 class="t">통합 검색</h1><form class="sbx" action="./" role="search" onsubmit="return false"><input id="sq" name="q" type="search" placeholder="제품·성분·논문·질문" autofocus></form><div id="sr"></div>'
                                + '<p class="note">제품 링크는 쿠팡 파트너스 링크이며 추천·보증이 아닙니다.</p>' + SEARCH_JS, "search/", "건강몰 제품·성분·논문 통합 검색", "", noindex=True))
    naver_page(c, cat, w, Path(__file__).resolve().parent.parent)
    # 베스트(상품만 있는 페이지 — 검색 색인 제외)
    if best:
        w("best/index.html", page(c, cat, f"헬스·건강식품 베스트 | {c['name']}", f'<h1 class="t">헬스·건강식품 베스트<span class="ad">광고</span></h1><p class="lead">쿠팡 헬스/건강식품 카테고리 베스트를 자동으로 가져옵니다. 추천·보증이 아닙니다.</p><div class="grid" data-sub="best">{"".join(card(p) for p in best)}</div>',
                                  "best/", "쿠팡 헬스·건강식품 카테고리 베스트.", "best", noindex=True))
    w("about/index.html", page(c, cat, f"김박사 건강몰 소개 | {c['name']}", f"""<h1 class="t">김박사 건강몰은</h1>
<p>미국 주식 미스터리 리포트를 무료로 만드는 <a href="{SITE}">김박사 월드</a>가 운영하는 영양제 정보·쇼핑 연결 사이트입니다.</p>
<p>성분 가이드는 식품의약품안전처가 인정한 기능성 문구와 공개된 섭취 시 주의사항을 옮겨 정리합니다. 질병의 예방·치료를 위한 정보가 아니며, 의사·약사의 상담을 대신하지 않습니다.</p>
<p>상품 목록은 쿠팡 파트너스가 제공하는 검색·베스트 결과를 자동으로 가져온 것입니다. 김박사 월드가 제품을 직접 써 보고 고른 것이 아니며, 효능·품질을 보증하지 않습니다. 가격·재고·배송·교환·환불은 쿠팡에서 처리됩니다.</p>
<p>{esc(DISCLOSURE)}</p>""", "about/", "김박사 건강몰 운영 방식과 대가성 안내.", ""))
    w("404.html", page(c, cat, f"페이지를 찾을 수 없습니다 | {c['name']}", '<h1 class="t">페이지를 찾을 수 없습니다</h1><p><a href="/">홈으로</a> · <a href="/guide/">성분 가이드</a></p>', "404.html", "페이지를 찾을 수 없습니다.", noindex=True))
    lastmod["about/"] = today
    w("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">'
      + "".join(f"<url><loc>{esc(base)}/{u}</loc><lastmod>{d}</lastmod>"
                + (f"<image:image><image:loc>{esc(SM_IMG[u])}</image:loc></image:image>" if u in SM_IMG else "") + "</url>" for u, d in lastmod.items()) + "</urlset>")
    w("rss.xml", rss_xml(c, base, feed))
    ad = c.get("adsense") or {}
    if ad.get("client", "").startswith("ca-pub-"):
        # 하위 도메인 ads.txt(IAB 허용). 본 도메인 ads.txt는 사이트 빌드가 만든다
        w("ads.txt", f"google.com, {ad['client'][3:]}, DIRECT, f08c47fec0942fa0\n")
    if c.get("indexnow_key"):
        w(f"{c['indexnow_key']}.txt", c["indexnow_key"])
    # /best/ 는 막지 않는다(막으면 noindex를 못 읽음). 페이지의 noindex로 색인에서 뺀다
    daum = ((c.get("verification") or {}).get("daum") or "").strip()  # 다음 웹마스터도구 PIN 인증 줄(공개값)
    w("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /n/\nDisallow: /admin/\nDisallow: /me/\nDisallow: /quiz-t.txt\nSitemap: {base}/sitemap.xml\n" + (f"\n#DaumWebMasterTool:{daum}\n" if daum else ""))
    print(f"김박사 건강몰 만들기: 가이드 {len(guides)} · 상품 있는 가이드 {len(cat.get('products') or {})} · 베스트 {len(best)} · 전체 제품 {n_shop} · 글 맞춤 {n_post} · 검색 {len(sidx)} → {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--build", metavar="OUT")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    c = cfg()
    if a.check:
        errs = check(c)
        for e in errs:
            print(e)
        return 1 if errs else 0
    cat = fetch(c) if a.fetch else load_cat()
    if a.build:
        return build(c, cat, Path(a.build))
    return 0


if __name__ == "__main__":
    sys.exit(main())
