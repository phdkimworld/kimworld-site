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
    print("ok", len(c["guides"]) + 1, "글 맞춤", n, "블로그", blog_og(od))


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


# 12-11 운영자 "검색 페이지 노출시 썸네일이 클릭 경쟁률 있도록 검색자 입장에서 만들어":
#   검색 결과 썸네일(네이버는 작은 정사각, 구글은 16:9·1:1)에서 한눈에 읽히게 — 성분명 크게, 그 글의 조건, '○명 · ○주 연구, 결과는?'.
#   주제마다 바탕색이 달라 목록에서 서로 구별되고, 다른 검색 결과(사진·어두운 카드) 사이에서 밝게 튄다.
#   1200×900(4:3) 한 장: 가운데 정사각(900)·가로 16:9(675) 어느 쪽으로 잘려도 글자가 남도록 가운데 880×600 안에만 그린다.
BW, BH = 1200, 900
TONE = {"eye": ((228, 238, 255), (29, 78, 216)), "heart": ((255, 233, 233), (190, 18, 60)), "joint": ((255, 242, 214), (180, 83, 9)),
        "gut": ((226, 245, 230), (21, 128, 61)), "liver": ((255, 246, 204), (161, 98, 7)), "beauty": ((253, 232, 242), (190, 24, 93)),
        "brain": ((236, 232, 252), (109, 40, 217)), "aging": ((230, 244, 241), (15, 118, 110)), "vitamins": ((255, 240, 220), (194, 65, 12)),
        "minerals": ((232, 240, 246), (51, 85, 120)), "protein": ((233, 240, 255), (37, 99, 235)), "exercise": ((233, 240, 255), (37, 99, 235)),
        "men-women": ((245, 233, 250), (147, 51, 234)), "food": ((235, 245, 225), (77, 124, 15))}
INK = (17, 17, 17)


def blog_lines(v: dict) -> tuple[str, str, str]:
    import re
    og = [x for x in (v.get("og") or []) if x][:2]
    t = v.get("title", "")
    top = og[0] if og else t.split(" ")[0].split(",")[0]
    key = og[1] if len(og) > 1 else ""
    src = f"{v.get('point', '')} {t}"
    n = re.search(r"(\d[\d,]*)\s*명", src)
    du = re.search(r"(\d+(?:\.\d+)?)\s*(주|개월|년|일|시간)(?![가-힣])", v.get("point", "")) or re.search(r"(\d+(?:\.\d+)?)\s*(주|개월|년|일)(?![가-힣])", t)
    bits = [f"{n.group(1)}명" for _ in [0] if n] + [du.group(1) + du.group(2) for _ in [0] if du and du.group(0) not in key]
    q = (" · ".join(bits) + " 연구, 결과는?") if bits else "연구 결과, 숫자로 정리"
    return top, key, q


def blog_draw(top, key, q, tone, out):
    bg, ac = TONE.get(tone) or ((241, 241, 236), (20, 35, 28))
    im = Image.new("RGB", (BW, BH), bg)
    d = ImageDraw.Draw(im)
    cx, maxw = BW // 2, 820
    f1 = fit(d, top, "Black", 190, maxw)
    f2 = fit(d, key, "Black", 104, maxw) if key else None
    f3 = fit(d, q, "Bold", 54, maxw - 80)
    h1 = f1.getbbox(top)[3]; h2 = f2.getbbox(key)[3] if key else 0
    pill = f3.getbbox(q)[3] + 44
    tot = h1 + (28 + h2 if key else 0) + 48 + pill
    y = (BH - tot) // 2 - 10
    d.text((cx - d.textlength(top, font=f1) / 2, y), top, font=f1, fill=INK); y += h1 + 28
    if key:
        d.text((cx - d.textlength(key, font=f2) / 2, y), key, font=f2, fill=ac); y += h2
    y += 48
    pw = d.textlength(q, font=f3) + 72
    d.rounded_rectangle((cx - pw / 2, y, cx + pw / 2, y + pill), radius=pill // 2, fill=INK)
    d.text((cx - d.textlength(q, font=f3) / 2, y + 14), q, font=f3, fill=(255, 255, 255))
    d.rectangle((0, 0, BW, 14), fill=ac)
    b = "김박사 건강 노트"
    fb = f("Bold", 34)
    d.text((BW - 70 - d.textlength(b, font=fb), BH - 84), b, font=fb, fill=ac)  # 아래 모서리(넓게 보일 때만)
    im.save(out, optimize=True)


def blog_og(od):
    import json
    import sys as _s
    _s.path.insert(0, str(ROOT / "scripts"))
    from health_build import post_list
    picks = json.loads((ROOT / "health/post_picks.json").read_text(encoding="utf-8"))
    try:
        st = json.loads((ROOT / "health/post_stories.json").read_text(encoding="utf-8"))
    except Exception:
        st = {}
    tiles = {s_: t for s_, _, t in post_list()}
    n = 0
    for slug, v in picks.items():
        if not v.get("items"):
            continue
        try:
            v2 = {**v, "point": f"{v.get('point', '')} {(st.get(slug) or {}).get('study', '')}"}  # 기준에 사람 수가 없으면 글 요지의 연구 설명에서
            blog_draw(*blog_lines(v2), tiles.get(slug, ""), od / f"b-{slug}.png"); n += 1
        except Exception as e:
            print(f"✗ b-{slug}.png: {e}")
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
        print("글 맞춤", post_og(ROOT / "health/og"), "블로그", blog_og(ROOT / "health/og"))
    else:
        main()
