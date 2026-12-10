#!/usr/bin/env python3
"""쿠팡 검색 결과를 표준 출력(JSON)으로만 낸다 — .github/workflows/coupang-search.yml 이 비공개 저장소에 올린다.
키는 COUPANG_ACCESS_KEY/SECRET_KEY 로만 읽고 출력하지 않는다. 검색어는 KEYWORDS(쉼표, 최대 5개)."""
import datetime as dt, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coupang_sync import search, search_query, parse, relevant  # noqa: E402
import urllib.parse  # noqa: E402

# 12-11 운영자 "쿠팡 검색 고장 원인 찾아서 고쳐": 한글 검색어만 검색어와 무관한 같은 인기 상품(쌀·세제…)이 돌아옴(영문은 정상).
# DIAG=1 이면 같은 검색어를 인코딩 방식별로 불러 응답 코드·첫 상품 이름만 남긴다(키·서명 출력 없음).
VARIANTS = {
    "utf8": lambda k: urllib.parse.quote(k, safe=""),
    "utf8_double": lambda k: urllib.parse.quote(urllib.parse.quote(k, safe=""), safe=""),
    "cp949": lambda k: urllib.parse.quote(k.encode("cp949", "ignore"), safe=""),
}


def main():
    a, s = os.environ.get("COUPANG_ACCESS_KEY", ""), os.environ.get("COUPANG_SECRET_KEY", "")
    kws = [k.strip() for k in os.environ.get("KEYWORDS", "").split(",") if k.strip()][:5]
    out = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "results": {}}
    if os.environ.get("DIAG") == "1" and a and s:
        for k in kws[:2]:
            for vn, f in VARIANTS.items():
                try:
                    js = search_query(f"keyword={f(k)}&limit=5&subId=hmdevice", a, s)
                    out["results"][f"{k}|{vn}"] = {"rCode": js.get("rCode"), "rMessage": str(js.get("rMessage"))[:80], "top": [x["name"][:40] for x in parse(js)[:3]]}
                except Exception as e:
                    out["results"][f"{k}|{vn}"] = {"error": f"{type(e).__name__} {getattr(e, 'code', '')}"}
        print(json.dumps(out, ensure_ascii=False, indent=1)); return
    for k in kws:
        try:
            got = search(k, "hmdevice", 10, a, s) if a and s else []
            rows = [x for x in got if relevant(k, x["name"])]
            if got and not rows:  # 맞는 상품 없음 → 쿠팡이 무관한 고정 인기 상품을 돌려준 경우
                out["results"][k] = {"error": "unrelated", "dropped": len(got)}; continue
            out["results"][k] = [{"rank": i + 1, "name": x["name"][:100], "price": x["price"], "rocket": x["rocket"], "url": x["url"], "image": x["image"]} for i, x in enumerate(rows)]
        except Exception as e:
            out["results"][k] = {"error": type(e).__name__}
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
