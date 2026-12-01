#!/usr/bin/env python3
"""목록 제품 사진·가격 채우기(12-02 운영자 "제품 이미지 찾아서 넣어").
운영자 쿠팡 목록(health/shop.json)·글 맞춤(health/post_picks.json)의 사진 없는 제품을 쿠팡 검색 API로 찾아 같은 제품이면
사진·가격을 health/shop_images.json {운영자 링크: {image, price, rocket, name}}에 넣는다(링크는 운영자 것을 그대로 씀).
같은 제품 판정: 첫 낱말(브랜드)이 같고, 이름의 의미 있는 낱말 절반 이상이 겹칠 때. 아니면 miss 로 남겨 다시 찾지 않음.
순서: 글 맞춤 → 홈 분류 줄(분류마다 앞 6개) → 나머지. 실행당 SEARCHES(기본 2)회 — 검색 API 시간당 10회 공용. 키 출력 없음."""
import datetime as dt, json, os, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from coupang_sync import search  # noqa: E402
IMG = ROOT / "health/shop_images.json"
STOP = {"캡슐", "정", "개", "1개", "소프트젤", "베지", "타블렛", "파우더", "mg", "g", "베지테리안", "veg", "capsules", "x2통"}


def toks(n):
    n = re.sub(r"\(.*?\)|\[.*?\]", " ", n.lower())
    return [t for t in re.findall(r"[0-9a-z가-힣\-\.]+", n) if len(t) >= 2 and t not in STOP and not re.fullmatch(r"\d+(정|개|캡슐|ml|g)?", t)]


def query(n):
    t = toks(n)
    return " ".join(t[:6])


def same(a, b):
    ta, tb = toks(a), set(toks(b))
    if not ta or not tb:
        return False
    if ta[0] not in tb and not any(ta[0] in x or x in ta[0] for x in tb):
        return False
    hit = sum(1 for t in ta if t in tb or any(t in x for x in tb))
    return hit / len(ta) >= 0.5


def order():
    shop = json.loads((ROOT / "health/shop.json").read_text())
    picks = json.loads((ROOT / "health/post_picks.json").read_text())
    out, seen = [], set()
    def add(p):
        if p["url"] not in seen and not p.get("image"):
            seen.add(p["url"]); out.append(p)
    for d in picks.values():
        for p in d.get("items", []): add(p)
    for g in shop.get("groups", []):
        k = 0
        for i in g["ingredients"]:
            for p in i["items"]:
                if k < 6: add(p); k += 1
    for g in shop.get("groups", []):
        for i in g["ingredients"]:
            for p in i["items"]: add(p)
    return out


def main():
    a, s = os.environ.get("COUPANG_ACCESS_KEY", ""), os.environ.get("COUPANG_SECRET_KEY", "")
    if not (a and s):
        print("::notice::쿠팡 키 없음"); return 0
    db = json.loads(IMG.read_text()) if IMG.exists() else {}
    todo = [p for p in order() if p["url"] not in db]
    left = int(os.environ.get("SEARCHES") or 2); got = miss = 0
    for p in todo[:left]:
        try:
            res = search(query(p["name"]), "hmimg", 10, a, s)
        except Exception as e:
            print(f"::warning::검색 실패 {type(e).__name__} — 다음 실행에"); break
        m = next((r for r in res if r.get("image") and same(p["name"], r["name"])), None)
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
        if m:
            db[p["url"]] = {"image": m["image"], "price": m.get("price", 0), "rocket": m.get("rocket", False), "name": m["name"][:80], "at": now}; got += 1
        else:
            db[p["url"]] = {"miss": True, "q": query(p["name"]), "at": now}; miss += 1
    IMG.write_text(json.dumps(db, ensure_ascii=False, indent=0) + "\n")
    print(f"::notice::사진 찾음 {got} · 못 찾음 {miss} · 남은 {max(0, len(todo) - got - miss)}개")
    if got or miss:
        Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text("health/shop_images.json\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
