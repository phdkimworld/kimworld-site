"""쿠팡 구매 실적 → D1 hm_orders(12-03 운영자 "실제 들어간 후 뭘 샀는지도 중요해. 쿠팡api로 카테고리별 구매 횟수및 액수를 트랙해서 관리탭에 넣어").

하루 한 번(coupang-orders.yml) 지난 30일 주문(reports/orders)·취소(reports/cancel)를 받아 날짜 × 하위 ID × 쿠팡 카테고리별
주문 수·수량·구매액(gmv)·수수료·취소 수·취소액으로 합쳐, 그 30일 칸을 지우고 다시 넣는 SQL 파일을 만든다.
주문 번호·상품 이름·개별 행은 저장하지 않는다. 공개 Actions 로그에는 줄 수만 남긴다(금액·카테고리 출력 금지).
쓰는 호출: 주문 + 취소, 페이지마다 1회(최대 6회) — 검색 API 시간당 10회 상한과 같은 키를 쓰므로 배포가 드문 새벽에 돈다.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from coupang_sync import report_get  # noqa: E402  (서명·요청은 기존 것을 쓴다)

BASE = "/v2/providers/affiliate_open_api/apis/openapi/v1/reports/"
MAX_PAGES = 3


def _f(x: dict, *ks) -> float:
    for k in ks:
        try:
            if x.get(k) is not None and x.get(k) != "":
                return float(x[k])
        except (TypeError, ValueError):
            pass
    return 0.0


def _day(v) -> str:
    s = "".join(ch for ch in str(v or "") if ch.isdigit())[:8]
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 else ""


def rows_of(js) -> list[dict]:
    rows = js.get("data") if isinstance(js, dict) else None
    if isinstance(rows, dict):
        rows = rows.get("data") or rows.get("items") or []
    return [x for x in rows or [] if isinstance(x, dict)]


def aggregate(orders: list[dict], cancels: list[dict]) -> dict:
    """(day, sub, cat) → 합계. 하위 ID 없으면 '-', 카테고리 없으면 '(기타)'."""
    agg: dict = {}
    def key(x):
        return (_day(x.get("date") or x.get("orderDate")), (str(x.get("subId") or x.get("subid") or x.get("sub_id") or x.get("subParam") or "").strip().lower() or "-")[:40],
                (str(x.get("categoryName") or "").strip() or "(기타)")[:40])
    def slot(k):
        return agg.setdefault(k, {"orders": 0, "qty": 0, "gmv": 0, "commission": 0, "cancels": 0, "cancel_gmv": 0})
    for x in orders:
        k = key(x)
        if not k[0]:
            continue
        s = slot(k)
        s["orders"] += 1; s["qty"] += int(_f(x, "quantity") or 1)
        s["gmv"] += round(_f(x, "gmv", "orderAmount", "salesAmount")); s["commission"] += round(_f(x, "commission", "commissionAmount"))
    for x in cancels:
        k = key(x)
        if not k[0]:
            continue
        s = slot(k)
        s["cancels"] += 1; s["cancel_gmv"] += round(abs(_f(x, "gmv", "orderAmount", "salesAmount")))
    return agg


def to_sql(agg: dict, start: str) -> str:
    q = lambda v: "'" + str(v).replace("'", "''") + "'"
    out = [f"DELETE FROM hm_orders WHERE day >= {q(start)};"]
    for (day, sub, cat), s in sorted(agg.items()):
        if day < start:
            continue
        out.append("INSERT INTO hm_orders (day, sub, cat, orders, qty, gmv, commission, cancels, cancel_gmv) VALUES "
                   f"({q(day)}, {q(sub)}, {q(cat)}, {s['orders']}, {s['qty']}, {s['gmv']}, {s['commission']}, {s['cancels']}, {s['cancel_gmv']});")
    return "\n".join(out) + "\n"


def fetch(kind: str, start: dt.date, end: dt.date, access: str, secret: str, getter=report_get) -> list[dict]:
    out = []
    for page in range(MAX_PAGES):
        q = urllib.parse.urlencode({"startDate": start.strftime("%Y%m%d"), "endDate": end.strftime("%Y%m%d"), "page": page})
        rows = rows_of(getter(BASE + kind, q, access, secret))
        out += rows
        if len(rows) < 1000:
            break
    return out


def main() -> int:
    access, secret = os.environ.get("COUPANG_ACCESS_KEY", "").strip(), os.environ.get("COUPANG_SECRET_KEY", "").strip()
    if not access or not secret:
        print("::error title=쿠팡 실적::키 없음"); return 1
    kst = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
    start, end = kst - dt.timedelta(days=30), kst - dt.timedelta(days=1)
    orders = fetch("orders", start, end, access, secret)
    try:
        cancels = fetch("cancel", start, end, access, secret)
    except Exception as e:
        print(f"취소 실적 못 받음({type(e).__name__}) — 주문만 넣음"); cancels = []
    agg = aggregate(orders, cancels)
    Path(os.environ.get("OUT", ".cache/orders.sql")).parent.mkdir(parents=True, exist_ok=True)
    Path(os.environ.get("OUT", ".cache/orders.sql")).write_text(to_sql(agg, start.isoformat()), encoding="utf-8")
    print(f"::notice title=쿠팡 실적::주문 {len(orders)}줄·취소 {len(cancels)}줄 → 칸 {len(agg)}개")
    # 하위 ID가 비어 오는지 원인 찾기: 값은 남기지 않고 '그런 이름의 칸이 있는 줄 수'만(공개 로그)
    names = ("subId", "subid", "sub_id", "subParam", "trackingCode", "addtag", "ctag")
    print("칸 있는 줄 수: " + ", ".join(f"{k} {sum(1 for x in orders if str(x.get(k) or '').strip())}" for k in names))  # 금액·카테고리는 공개 로그에 남기지 않음
    return 0


if __name__ == "__main__":
    sys.exit(main())
