#!/usr/bin/env python3
"""글 맞춤 제품 보충(12-02 운영자 "제품 적은건 우선적으로 채워").
health/post_picks.json 에서 제품이 적은 글부터(6개 미만) rule.queries 로 쿠팡 검색 → rule(all·any·not)에 맞고 효능 문구 없는 상품을 덧붙인다.
실행당 검색 SEARCHES(기본 1)회 — 쿠팡 검색 API 시간당 10회를 다른 작업과 나눠 씀. 키는 출력하지 않는다."""
import json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from coupang_sync import search  # noqa: E402
PP = ROOT / "health/post_picks.json"
BAD = re.compile(r"혈압|감소|예방|치료|개선|완화|낫|특효|당뇨|암\b|면역력|기억|인지력|최고의|수면 ?보조")  # 12-08 "방문 많은데 전환 적은 페이지 고쳐": 센트럼 '기억 인지력 관리'·'면역력을 향상'·'최고의 수면 보조제' 상품명이 진열됐던 일
TARGET = 6


def key(n):
    return re.sub(r"[^0-9a-z가-힣]", "", n.lower())[:28]


def main():
    a, s = os.environ.get("COUPANG_ACCESS_KEY", ""), os.environ.get("COUPANG_SECRET_KEY", "")
    if not (a and s):
        print("::notice::쿠팡 키 없음"); return 0
    d = json.loads(PP.read_text())
    # 12-08 독립 수익성 평가: 가격·그림 없는 목록 항목까지 세어 '6개 다 참'으로 보던 것(클릭 1위 콜라겐 페이지가 가격 있는 제품 0개) → 가격 있는 제품 수로
    priced = lambda v: sum(1 for p in v.get("items", []) if (p.get("price") or 0) > 0)
    todo = sorted([k for k, v in d.items() if priced(v) < TARGET and (v.get("rule") or {}).get("queries")], key=lambda k: priced(d[k]))
    left = int(os.environ.get("SEARCHES") or 1); changed = False
    for k in todo:
        if left <= 0:
            break
        v = d[k]; r = v["rule"]; done = set(r.get("done", []))
        qs = [q for q in r["queries"] if q not in done]
        if not qs:
            continue
        q = qs[0]; left -= 1
        try:
            res = search(q, "hmpick", 10, a, s)
        except Exception as e:
            print(f"::warning::{k} 검색 실패 {type(e).__name__}"); continue
        have = {key(p["name"]) for p in v["items"]} | {p["url"] for p in v["items"]}
        add = []
        for p in res:
            n = p["name"]
            if key(n) in have or p["url"] in have or BAD.search(n):
                continue
            if not all(re.search(x, n, re.I) for x in r.get("all", [])):
                continue
            if r.get("any") and not any(re.search(x, n, re.I) for x in r["any"]):
                continue
            if r.get("not") and re.search(r["not"], n, re.I):
                continue
            have |= {key(n), p["url"]}  # 12-08: 한 검색 결과 안의 같은 상품이 2~3번 진열됐던 일(만보기·요거트·HMB·히알루론산)
            add.append({"name": n, "url": p["url"], "image": p.get("image", ""), "price": p.get("price", 0), "rocket": p.get("rocket", False), "src": f"search:{q}"})
            have.add(key(n))
        v["items"] = v["items"] + add[: max(0, 10 - len(v["items"]))]
        r["done"] = sorted(done | {q}); changed = True
        print(f"::notice::{k} '{q}' → +{len(add)} (지금 {len(v['items'])}개)")
    if changed:
        PP.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text("health/post_picks.json\n")
    else:
        print("::notice::보충할 글 없음(모두 6개 이상이거나 검색어 소진)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
