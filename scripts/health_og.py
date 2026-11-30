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
    draw("영양제 10종", "뒷면 기준표", "1알당 값 비교", od / "home.png")
    print("ok", len(c["guides"]) + 1)


if __name__ == "__main__":
    main()
