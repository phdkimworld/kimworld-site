#!/usr/bin/env python3
"""건강월드 Threads 글 → 건강 블로그(블로거) 그대로 게시 + 썸네일 — 12-06 운영자 "블로거는 쓰레드 포스트 그대로 올리고 썸네일도 만들어서 올려."

threads-health-post.yml 이 Threads 게시 뒤(페이스북 다음) 부른다.
- 대상: social/threads_health/posted.json 에서 START 이후 올라간 글 중 아직 블로그에 안 올린 것(한 번에 PER_RUN 편).
- 본문: Threads 글 그대로(fb_health.fb_text 와 같은 규칙으로 기준 칸의 어긋난 줄만 뺌), 링크는 utm_source=blogger.
- 제목: 첫 문장(훅). 썸네일: 1200×630 그림(훅·성분·브랜드)을 static/social/health/blog/<slug>.png 로 저장소에 올리고
  (contents API — 바로 열림) 글 맨 위에 넣는다.
- 기록: social/blogger_health/threads.json {slug: {url, at, day}}. 바뀐 파일은 CHANGED_FILE 에 적는다(워크플로가 커밋).
환경: HEALTH_BLOGGER_REFRESH_TOKEN(없으면 BLOGGER_REFRESH_TOKEN), GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET·BLOGGER_CLIENT_SECRET, GH_TOKEN, GITHUB_REPOSITORY
  python3 scripts/blogger_threads.py [--dry]   --dry: 그림·HTML만 /tmp 에 만들고 게시하지 않음
"""
import base64, html, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from fb_health import fb_text  # noqa: E402

TH_POSTED = ROOT / "social" / "threads_health" / "posted.json"
LOG = ROOT / "social" / "blogger_health" / "threads.json"
IMG_DIR = "static/social/health/blog"
# 12-17 운영자 "고민 질병 위주 포맷으로 다른 플랫폼도 다시 재개" → "블로거도 재개": 멈춘 동안(12-14~17) 쌓인 옛 성분 중심 글은 건너뛰고 고민형 글(12-17 02시 UTC 뒤)부터
START = "2026-12-17T02:00"
PER_RUN = 3
BLOG_ID = "5216010826772531467"
REPO = os.environ.get("GITHUB_REPOSITORY", "phdkimworld/kimworld-site")
BAN = re.compile(r"(치료|완치|예방|낫는다|특효|처방|식약처)")
INGR = re.compile(r"비타민\s?[A-Z]\d?|마그네슘|칼슘|아연|철분|오메가3|크릴|루테인|콜라겐|크레아틴|단백질|유산균|프로바이오틱스|식이섬유|코엔자임Q10|"
                  r"유비퀴놀|밀크씨슬|홍삼|인삼|커큐민|강황|글루코사민|콘드로이틴|엽산|셀레늄|비오틴|쏘팔메토|테아닌|아슈와간다|멜라토닌|MSM|비타민")
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-{}.ttc"
E = html.escape


def parts_of(entry):
    return [p for p in fb_text(entry).replace("utm_source=facebook", "utm_source=blogger").replace("utm_medium=reply", "utm_medium=post").split("\n\n") if p.strip()]


def title_of(entry):
    first = parts_of(entry)[0].split("\n")[0].strip()
    return first if len(first) <= 70 else first[:68].rstrip() + "…"


def ingredient(entry):
    m = INGR.search(" ".join(parts_of(entry)[:2]))
    return m.group(0).replace(" ", "") if m else "영양제"


def thumb(entry, out):
    """1200×630: 짙은 초록 바탕, 위 성분 꼬리표, 가운데 훅(2~3줄), 아래 브랜드."""
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), (20, 35, 28))
    d = ImageDraw.Draw(im)
    d.rectangle([12, 12, W - 13, H - 13], outline=(47, 158, 107), width=8)
    def f(w, s):
        w = w if os.path.exists(FONT.format(w)) else "Bold"  # Black 글꼴(extra 꾸러미)이 없으면 Bold
        return ImageFont.truetype(FONT.format(w), s, index=1)
    kick = ingredient(entry)
    d.rounded_rectangle([60, 56, 60 + d.textlength(kick, font=f("Black", 40)) + 48, 124], 18, fill=(74, 222, 128))
    d.text((84, 62), kick, font=f("Black", 40), fill=(20, 35, 28))
    hook = title_of(entry).rstrip(".")
    size = 72
    while size > 40:
        fo, lines, cur = f("Black", size), [], ""
        for w in hook.split(" "):
            t = (cur + " " + w).strip()
            if d.textlength(t, font=fo) <= W - 140:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
        if len(lines) <= 3:
            break
        size -= 4
    y = 170 + (3 - len(lines)) * size * 0.6
    for ln in lines:
        d.text((70, y), ln, font=fo, fill=(244, 242, 236)); y += size * 1.3
    d.text((70, H - 96), "김박사 건강월드", font=f("Black", 36), fill=(250, 204, 21))
    d.text((70 + d.textlength("김박사 건강월드", font=f("Black", 36)) + 24, H - 88), "영양제 뒷면을 논문으로", font=f("Bold", 28), fill=(190, 210, 198))
    im.save(out, optimize=True)


def body_html(entry, img_url):
    out = [f'<p style="text-align:center"><img src="{E(img_url)}" alt="{E(title_of(entry))}" width="1200" height="630" style="max-width:100%;height:auto"></p>'] if img_url else []
    for p in parts_of(entry):
        lines, items = [], []
        for ln in p.split("\n"):
            ln = ln.strip()
            if ln.startswith("· "):
                items.append(ln[2:]); continue
            if items:
                lines.append("<ul>" + "".join(f"<li>{E(i)}</li>" for i in items) + "</ul>"); items = []
            if ln:
                s = E(ln)
                s = re.sub(r"(https://health\.drkimworld\.com/[^\s<]+)", lambda m: f'<a href="{m.group(1)}">{m.group(1).split("?")[0]}</a>', s)
                lines.append(f"<p>{s}</p>")
        if items:
            lines.append("<ul>" + "".join(f"<li>{E(i)}</li>" for i in items) + "</ul>")
        out.append("\n".join(lines))
    out.append('<p style="font-size:13px;color:#777">이 글의 링크는 김박사 건강몰로 이어지며, 몰의 쿠팡 링크로 구매하시면 쿠팡 파트너스 활동의 일환으로 일정액의 수수료를 제공받습니다. '
               '연구 결과 소개이며, 질환이 있거나 약을 드신다면 먼저 의사·약사와 상의하세요. '
               f'원문: <a href="{E(entry.get("permalink", ""))}">Threads @drkimworld</a></p>')
    return "\n".join(out)


def gh_put(path, data, msg):
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    url = f"https://api.github.com/repos/{REPO}/contents/{path}"
    H = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    sha = None
    try:
        sha = json.load(urllib.request.urlopen(urllib.request.Request(url + "?ref=main", headers=H), timeout=30)).get("sha")
    except urllib.error.HTTPError:
        pass
    body = {"message": msg, "content": base64.b64encode(data).decode(), "branch": "main",
            "committer": {"name": "github-actions[bot]", "email": "41898282+github-actions[bot]@users.noreply.github.com"}}
    if sha:
        body["sha"] = sha
    urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), method="PUT", headers=H), timeout=60)
    return f"https://raw.githubusercontent.com/{REPO}/main/{path}"


def blogger_token():
    rt = os.environ.get("HEALTH_BLOGGER_REFRESH_TOKEN") or os.environ.get("BLOGGER_REFRESH_TOKEN")
    for sec in (os.environ.get("GOOGLE_CLIENT_SECRET"), os.environ.get("BLOGGER_CLIENT_SECRET")):
        if not (sec and rt):
            continue
        try:
            d = urllib.parse.urlencode({"client_id": os.environ["GOOGLE_CLIENT_ID"], "client_secret": sec,
                                        "refresh_token": rt, "grant_type": "refresh_token"}).encode()
            tok = json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", d, timeout=30))["access_token"]
            print(f"::add-mask::{tok}")
            return tok
        except Exception as e:  # noqa: BLE001
            print(f"::warning::블로거 토큰 받기 실패: {str(e)[:80]}")
    return None


def main(argv):
    dry = "--dry" in argv
    th = json.loads(TH_POSTED.read_text(encoding="utf-8")) if TH_POSTED.exists() else []
    th = th if isinstance(th, list) else list(th.values())
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    todo = [e for e in th if e.get("slug") and e.get("at", "") >= START and e["slug"] not in log and e.get("body") and not e.get("deleted")]
    if dry:
        todo = [e for e in th if e.get("slug") and e.get("body")][-1:]
    if not todo:
        print("BLG:" + json.dumps({"posted": 0, "left": 0})); return 0
    tok = None if dry else blogger_token()
    if not dry and not tok:
        print("::error::블로거 토큰 없음"); return 1
    n, fail = 0, []
    for e in todo[:PER_RUN]:
        slug = e["slug"]
        text = " ".join(parts_of(e))
        if BAN.search(text):
            fail.append(f"{slug}: 금지어 {BAN.search(text).group(1)}"); continue
        png = Path(f"/tmp/{slug}.png")
        img_url = ""
        try:
            thumb(e, png)
            img_url = f"file://{png}" if dry else gh_put(f"{IMG_DIR}/{slug}.png", png.read_bytes(), f"블로그 썸네일 {slug}")
        except Exception as ex:  # noqa: BLE001 — 그림이 안 돼도 글은 올린다
            print(f"::warning::{slug} 썸네일 실패: {str(ex)[:120]}")
        html_ = body_html(e, img_url)
        if dry:
            Path(f"/tmp/{slug}.html").write_text(f"<h1>{E(title_of(e))}</h1>\n" + html_, encoding="utf-8")
            print(f"dry: /tmp/{slug}.html /tmp/{slug}.png"); return 0
        labels = ["김박사 건강월드", ingredient(e)]
        try:
            req = urllib.request.Request(f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/", method="POST",
                                         data=json.dumps({"title": title_of(e), "content": html_, "labels": labels}).encode(),
                                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
            url = json.load(urllib.request.urlopen(req, timeout=60)).get("url")
        except urllib.error.HTTPError as ex:
            fail.append(f"{slug}: HTTP {ex.code}"); break
        day = (datetime.now(timezone.utc) + timedelta(hours=9)).date().isoformat()
        log[slug] = {"url": url, "at": e.get("at"), "day": day}
        n += 1
        print(f"::notice::블로그 게시 {slug} → {url}")
    if n:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if os.environ.get("CHANGED_FILE"):
            with open(os.environ["CHANGED_FILE"], "a") as f:
                f.write(str(LOG.relative_to(ROOT)) + "\n")
    print("BLG:" + json.dumps({"posted": n, "left": max(0, len(todo) - n), "fail": fail}, ensure_ascii=False))
    if fail:
        print(f"::warning::블로그 게시 실패 {fail[0]}")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
