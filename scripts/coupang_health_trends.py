#!/usr/bin/env python3
"""쿠팡 건강식품 흐름(12-02 운영자 "쿠팡 api로 제품군 꾸준히 업데이트 하여 주제 다각화 할 수 있도록").
1) 베스트 카테고리 API(헬스/건강식품 1024, 100개) 1회 → 상품명에서 성분을 찾아 성분별 순위·개수
2) 몰(health.yaml) 밖 후보 성분 하나를 돌아가며 검색 API 1회(시간당 10회 공용 상한 — 실행당 1회만)
결과: social/health_trends/latest.json(오늘 표), history.json(날짜별 성분 개수, 90일). 세션은 운영 저장소 tools/hw_topic_board.py 로 주제를 고른다.
키는 COUPANG_ACCESS_KEY/SECRET_KEY 로만 읽고 출력하지 않는다. 실패해도 종료 코드 0."""
import datetime as dt, json, os, re, sys, urllib.parse, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from coupang_sync import DOMAIN, authorization, parse, relevant, search  # noqa: E402

OUT = ROOT / "social/health_trends"
BEST_BASE = "/v2/providers/affiliate_open_api/apis/openapi/products/bestcategories/"
CAT = os.environ.get("COUPANG_HEALTH_CATEGORY", "")  # 12-02: 1024 는 신선식품이었음 → probe 로 건강식품 번호를 찾아 data/coupang_health.json 에 적는다
# 성분 사전: 이름 → 상품명에서 찾을 말. mall 은 health.yaml 가이드 slug(있으면).
ING = {
    "오메가3": (r"오메가\s?3|알티지|rTG|EPA|DHA", "omega3"), "크릴오일": (r"크릴", None), "루테인": (r"루테인|지아잔틴|마리골드", "lutein"),
    "밀크씨슬": (r"밀크\s?씨슬|실리마린", "milk-thistle"), "코엔자임Q10": (r"코엔자임|코큐텐|Q10|유비퀴놀", "coq10"),
    "쏘팔메토": (r"쏘팔메토|소팔메토|로르산", "saw-palmetto"), "홍삼": (r"홍삼|진세노|인삼", "red-ginseng"),
    "유산균": (r"유산균|프로바이오|락토바실|락토핏|비피더스|프리바이오", "probiotics"), "마그네슘": (r"마그네슘", "magnesium"),
    "비타민D": (r"비타민\s?D|비타민디", "vitamin-d"), "비타민C": (r"비타민\s?C|비타민씨", "vitamin-c"),
    "비타민B": (r"비타민\s?B|비타민비|활성비타민|벤포티아민", None), "종합비타민": (r"종합비타민|멀티비타민|멀티 비타민", None),
    "아연": (r"아연", None), "철분": (r"철분|헴철", None), "칼슘": (r"칼슘", None), "엽산": (r"엽산", None),
    "콜라겐": (r"콜라겐", None), "글루코사민·MSM": (r"글루코사민|MSM|엠에스엠|콘드로이친", None), "보스웰리아": (r"보스웰리아", None),
    "프로폴리스": (r"프로폴리스", None), "셀레늄": (r"셀레늄|셀렌", None), "비오틴": (r"비오틴", None), "아르기닌": (r"아르기닌", None),
    "단백질": (r"단백질|프로틴|웨이", None), "흑마늘": (r"흑마늘", None), "녹용": (r"녹용", None), "커큐민": (r"커큐민|강황|울금", None),
    "차전자피": (r"차전자피|식이섬유", None), "낫토키나제": (r"낫토", None), "NMN": (r"NMN|엔엠엔", None), "가르시니아": (r"가르시니아", None),
    "감마리놀렌산": (r"감마리놀렌|달맞이", None), "히알루론산": (r"히알루론", None), "테아닌": (r"테아닌", None), "레시틴": (r"레시틴", None),
    "비타민K": (r"비타민\s?K", None), "은행잎": (r"은행잎", None), "키토산": (r"키토산", None),
    # 12-02 운영자 드라이브 쿠팡 링크 목록(운영 저장소 research/coupang_drive_links.json)에 있는 성분
    "구리": (r"구리\b|구리 ", None), "요오드": (r"요오드|아이오딘", None), "칼륨": (r"칼륨|포타슘", None), "비타민A": (r"비타민\s?A\b", None),
    "비타민E": (r"비타민\s?E\b|토코페롤", None), "콜린": (r"콜린", None), "글루타민": (r"글루타민", None), "보울라디": (r"보울라디|사카로미세스", None),
    "베르베린": (r"베르베린|버버린", None), "알파리포산": (r"알파\s?리포산", None), "아슈와간다": (r"아슈와간다", None), "글리신": (r"글리신(?!에이트)", None),
    "대구간유": (r"간유", None), "레몬밤": (r"레몬밤", None), "이노시톨": (r"이노시톨", None),
}


# 12-02 성분 사전 확장: data/health_ingredients.json(운영자 쿠팡 목록 v159의 이름·별칭, 링크 없음)
try:
    for _k, _al in json.loads((ROOT / "data/health_ingredients.json").read_text())["ingredients"].items():
        _base = re.sub(r"\s*\(.*?\)", "", _k).strip()
        if _base and not any(re.search(rx, _base, re.I) for rx, _ in ING.values()):
            ING[_base] = ("|".join(re.escape(a) for a in sorted({_base, *[a for a in _al if len(a) >= 3 or re.search(r"[가-힣]{2}", a)]}, key=len, reverse=True)), None)
except Exception:
    pass


def ings(name):
    return [k for k, (rx, _) in ING.items() if re.search(rx, name, re.I)]


def best(access, secret, cat=None, limit=100):
    cat = cat or CAT or json.loads((ROOT / "data/coupang_health.json").read_text()).get("category", "")
    path = BEST_BASE + str(cat)
    q = urllib.parse.urlencode({"limit": limit, "subId": "hmtrend"})
    req = urllib.request.Request(f"{DOMAIN}{path}?{q}", headers={
        "Authorization": authorization("GET", path, q, access, secret, dt.datetime.now(dt.timezone.utc)), "Content-Type": "application/json;charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return parse(json.loads(r.read().decode("utf-8")))


# 12-02 카테고리 점검(1001~1035) 결과 영양제 카테고리가 없음(식품 1012·1024 는 신선식품) → 일반 영양제 검색어를 돌아가며 2개씩
GENERAL = ["영양제", "건강기능식품", "남성 영양제", "여성 영양제", "중년 영양제", "피로 영양제", "관절 영양제", "눈 영양제", "간 영양제",
           "장 건강 영양제", "수면 영양제", "혈관 영양제", "뼈 영양제", "면역 영양제", "다이어트 영양제", "부모님 영양제 선물"]


def general(access, secret, seen, n=2):
    order = sorted(GENERAL, key=lambda q: seen.get(q, ""))[:n]
    rows = []
    for q in order:
        try:
            for i, x in enumerate([x for x in search(q, "hmtrend", 10, access, secret) if relevant(q, x["name"])]):
                rows.append({"q": q, "rank": i + 1, "name": x["name"][:80], "price": x["price"], "rocket": x["rocket"], "ings": ings(x["name"])})
            seen[q] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
        except Exception as e:
            print(f"::warning::검색 실패 {q} {type(e).__name__}")
    return rows


def main():
    a, s = os.environ.get("COUPANG_ACCESS_KEY", ""), os.environ.get("COUPANG_SECRET_KEY", "")
    if not (a and s):
        print("::notice::쿠팡 키 없음 — 건너뜀"); return 0
    if os.environ.get("PROBE"):  # 카테고리 번호마다 앞 5개 상품명과 영양제 성분 비율만 주석으로(키·서명 출력 없음)
        for c in range(1001, 1036):
            try:
                xs = best(a, s, c, 20)
                hit = sum(1 for x in xs if ings(x["name"]))
                print(f"::notice::cat {c} 성분 {hit}/{len(xs)}: " + " / ".join(x["name"][:22] for x in xs[:5]))
            except Exception as e:
                print(f"cat {c} 실패 {type(e).__name__}")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    lp = OUT / "latest.json"; latest = json.loads(lp.read_text()) if lp.exists() else {}
    now = dt.datetime.now(dt.timezone.utc); kst = (now + dt.timedelta(hours=9)).strftime("%Y-%m-%d")
    gseen = latest.get("general_seen", {})
    new = general(a, s, gseen)
    latest["general_seen"] = gseen
    if new:
        # 최근 7일 검색 결과를 모아 표로(같은 검색어는 새 결과로 바꿈)
        keep = [r for r in latest.get("best", []) if r.get("q") and r["q"] not in {x["q"] for x in new} and r.get("at", "") >= (now - dt.timedelta(days=7)).isoformat()]
        for r in new:
            r["at"] = now.isoformat(timespec="minutes")
        rows = keep + new
        counts = {}
        for r in rows:
            for k in r["ings"]:
                counts[k] = counts.get(k, 0) + 1
        latest.update(at=now.isoformat(timespec="minutes"), best=rows, counts=dict(sorted(counts.items(), key=lambda kv: -kv[1])))
        hp = OUT / "history.json"; hist = json.loads(hp.read_text()) if hp.exists() else {}
        hist[kst] = latest["counts"]
        hist = dict(sorted(hist.items())[-90:]); hp.write_text(json.dumps(hist, ensure_ascii=False, indent=0) + "\n")
        print(f"검색 {[x['q'] for x in new[:1]] + [new[-1]['q']]} · 모은 상품 {len(rows)}개 · 성분 상위 {list(latest['counts'].items())[:6]}")
    # 몰 밖 후보 성분 하나 검색(가장 오래전에 본 것부터) — 검색 3회/실행, 하루 2번

    seen = latest.get("search", {})
    cands = sorted([k for k, (_, m) in ING.items() if not m], key=lambda k: seen.get(k, {}).get("at", ""))
    if cands:
        k = cands[0]
        try:
            res = [x for x in search(k + " 영양제", "hmtrend", 10, a, s) if relevant(k, x["name"])]
            seen[k] = {"at": now.isoformat(timespec="minutes"), "top": [{"name": x["name"][:80], "price": x["price"], "rocket": x["rocket"]} for x in res]}
            print(f"후보 검색 {k}: {len(res)}개")
        except Exception as e:
            print(f"::warning::후보 검색 실패 {k} {type(e).__name__}")
        latest["search"] = seen
    lp.write_text(json.dumps(latest, ensure_ascii=False, indent=1) + "\n")
    cf = os.environ.get("CHANGED_FILE")
    if cf:
        Path(cf).write_text("social/health_trends/latest.json\nsocial/health_trends/history.json\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
