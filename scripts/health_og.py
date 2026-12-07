#!/usr/bin/env python3
"""건강몰 링크 미리보기 그림(og:image) — 11-30 운영자 "썸네일 이게 최선인지 제미나이랑 상의해서 반영".
Threads 답글 미리보기의 왼쪽 썸네일이 회색 빈 칸이던 문제. 제미나이 권고: 1200×630, 가운데 520×520 안에 2~3줄(성분명·핵심 숫자·꼬리표),
딥그린 배경 + 초록 테두리(다크 모드에서 묻히지 않게), 강조는 민트, 브랜드는 노랑 '김박사 건강몰', 표 그림은 빼기.
사용: python3 scripts/health_og.py  → health/og/<slug>.png, home.png (빌드가 dist/og/ 로 복사). 숫자는 health.yaml og_key."""
from pathlib import Path
import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1200, 630
BG, EDGE, MINT, WH, YEL, SUB = (20, 35, 28), (47, 158, 107), (74, 222, 128), (244, 242, 236), (250, 204, 21), (190, 210, 198)
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-{}.ttc"


def f(w, s):
    return ImageFont.truetype(FONT.format(w), s, index=1)


def fit(d, text, weight, size, maxw):
    while d.textlength(text, font=f(weight, size)) > maxw and size > 20:
        size -= 2
    return f(weight, size)


def draw(top, key, tag, out):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W - 1, H - 1), outline=EDGE, width=16)
    cx, maxw = W // 2, 500  # 가운데 정사각(630) 안 520 폭 — Threads 썸네일로 잘려도 남는 곳
    lines = [(top, fit(d, top, "Black", 92, maxw), WH), (key, fit(d, key, "Black", 96, maxw), MINT), (tag, fit(d, tag, "Bold", 50, maxw), SUB)]
    hs = [fo.getbbox(t)[3] for t, fo, _ in lines]
    y = (H - (sum(hs) + 44 * 2)) // 2 - 10
    for (t, fo, col), h in zip(lines, hs):
        d.text((cx - d.textlength(t, font=fo) / 2, y), t, font=fo, fill=col)
        y += h + 44
    b = "김박사 건강몰"
    fb = f("Bold", 34)
    d.text((W - 60 - d.textlength(b, font=fb), H - 80), b, font=fb, fill=YEL)  # 오른쪽 아래(넓은 미리보기에서만 보임)
    im.save(out, optimize=True)


def main():
    c = yaml.safe_load((ROOT / "health/health.yaml").read_text(encoding="utf-8"))
    od = ROOT / "health/og"
    od.mkdir(exist_ok=True)
    for g in c["guides"]:
        draw(g["name"], g["og_key"], "뒷면 기준표", od / f"{g['slug']}.png")
    draw("김박사 건강몰", "영양제 뒷면 기준표", "1알당 값 비교", od / "home.png")  # 12-02 "10종이 아닌데" — 가이드 10종 → 전체 제품 300개 넘음
    for n, pad in ((192, 0), (512, 0), (512, 1)):
        icon(n, od / (f"icon-maskable-{n}.png" if pad else f"icon-{n}.png"), pad)
    # 12-02 운영자 "10종이 아닌데 썸네일이 달라": 글 맞춤 페이지(/p/<slug>/)마다 자기 미리보기 그림 — 성분 · 그 글의 기준 · '글에서 말한 제품'
    n = post_og(od)
    print("ok", len(c["guides"]) + 1, "글 맞춤", n)


def post_og(od):
    import json
    picks = json.loads((ROOT / "health/post_picks.json").read_text(encoding="utf-8"))
    n = 0
    for slug, v in picks.items():
        if not v.get("items"):
            continue
        # 12-05 운영자 "왜 또 10종 타령이야": og 가 한 줄만 들어 있으면 여기서 멈춰 그 뒤 글 전부 그림이 안 생기고 기본 그림(영양제 10종)이 붙었음
        #   → 모자란 줄은 채우고, 한 글이 실패해도 나머지는 계속 그린다
        og = [x for x in (v.get("og") or []) if x][:2]
        if len(og) == 1:
            og = [v.get("title", "").split(" ")[0], og[0]] if og[0] != v.get("title", "").split(" ")[0] else [og[0], "글에서 말한 기준"]
        top, key = og or [v.get("title", "").split(" ")[0], "글에서 말한 기준"]
        try:
            # 12-08 운영자 "공유 됐을때는 처음 본 사람도 이해할수 있게": 셋째 줄 '글 기준 제품' → 제목의 연구 설명(예: 65~73세 15명 케톤 비교)
            t = v.get("title", "")
            tag = t.split(" · ", 1)[1].strip() if " · " in t else "연구 기준으로 고른 제품"
            draw(top, key, tag, od / f"p-{slug}.png"); n += 1
        except Exception as e:
            print(f"✗ p-{slug}.png: {e}")
    return n


def icon(n, out, maskable=0):
    """11-30 운영자 "건강몰 앱 설치 기능도 추가": 홈 화면 아이콘(검정 바탕 + 초록 고리 + 흰 '건'). maskable 은 가운데 80% 안에."""
    im = Image.new("RGB", (n, n), (20, 20, 20))
    d = ImageDraw.Draw(im)
    k = 0.8 if maskable else 1.0
    r = n * 0.40 * k
    w = max(4, int(n * 0.06 * k))
    d.ellipse((n / 2 - r, n / 2 - r, n / 2 + r, n / 2 + r), outline=(0, 112, 74), width=w)
    fo = f("Black", int(n * 0.42 * k))
    t = "건"
    bb = d.textbbox((0, 0), t, font=fo)
    d.text(((n - (bb[2] - bb[0])) / 2 - bb[0], (n - (bb[3] - bb[1])) / 2 - bb[1]), t, font=fo, fill=(255, 255, 255))
    im.save(out, optimize=True)


if __name__ == "__main__":
    import sys
    if "--posts" in sys.argv:
        print("글 맞춤", post_og(ROOT / "health/og"))
    else:
        main()
