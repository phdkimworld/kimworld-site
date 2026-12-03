#!/usr/bin/env python3
"""쿠팡 검색 결과를 표준 출력(JSON)으로만 낸다 — .github/workflows/coupang-search.yml 이 비공개 저장소에 올린다.
키는 COUPANG_ACCESS_KEY/SECRET_KEY 로만 읽고 출력하지 않는다. 검색어는 KEYWORDS(쉼표, 최대 5개)."""
import datetime as dt, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from coupang_sync import search  # noqa: E402


def main():
    a, s = os.environ.get("COUPANG_ACCESS_KEY", ""), os.environ.get("COUPANG_SECRET_KEY", "")
    kws = [k.strip() for k in os.environ.get("KEYWORDS", "").split(",") if k.strip()][:5]
    out = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "results": {}}
    for k in kws:
        try:
            rows = search(k, "hmdevice", 10, a, s) if a and s else []
            out["results"][k] = [{"rank": i + 1, "name": x["name"][:100], "price": x["price"], "rocket": x["rocket"], "url": x["url"], "image": x["image"]} for i, x in enumerate(rows)]
        except Exception as e:
            out["results"][k] = {"error": type(e).__name__}
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
