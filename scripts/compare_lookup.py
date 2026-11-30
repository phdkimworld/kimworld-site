"""라벨 비교표용 쿠팡 상품 찾기(2026-11-30 30일 계획 MVP). LOOKUP='성분|검색어;성분|검색어' 각각 쿠팡 검색 1회(시간당 10회 한도 — 5개까지만),
상위 3개의 이름·가격·제휴 링크(하위 ID c-<성분>)를 compare_lookup.json 으로. 라벨 수치는 사람이 확인(여기선 찾기만)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import coupang_sync as cs  # noqa: E402
import health_build as hb  # noqa: E402

acc, sec = os.environ["COUPANG_ACCESS_KEY"], os.environ["COUPANG_SECRET_KEY"]
out = {}
for item in [x for x in os.environ.get("LOOKUP", "").split(";") if x.strip()][:5]:
    slug, kw = item.split("|", 1)
    js = hb.get(cs.SEARCH_PATH, {"keyword": kw.strip(), "limit": 5, "subId": f"hmc{slug.replace('-', '')[:8]}"}, acc, sec)
    out[kw.strip()] = [{"name": p.get("name"), "price": p.get("price"), "url": p.get("url"), "rocket": p.get("rocket")} for p in cs.parse(js)[:3]]
    print(f"::notice::{kw.strip()}: " + " | ".join(f"{p['name'][:40]} {p['price']}" for p in out[kw.strip()]))
json.dump(out, open("compare_lookup.json", "w"), ensure_ascii=False, indent=1)
