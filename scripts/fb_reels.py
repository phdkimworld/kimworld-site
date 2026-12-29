"""건강월드 쇼츠 → 페이스북 페이지 릴스 — 12-06 운영자 "페북페이지에는 포스트와 릴스 둘다 올려."

ig-reels.yml 이 인스타 릴스 다음에 부른다(같은 실행 안 — 맥 작업이 이 실행이 끝난 뒤 mp4 자산을 지운다).
대상: 이번 릴리스 meta.json 의 쇼츠 중 아직 페이스북 릴스로 안 올린 것(지난 쇼츠 몰아 올리기 없음, 한 번에 최대 MAX 편).
방법(Graph v26.0 페이지 릴스): video_reels start → rupload 에 file_url(릴리스 자산 주소) → finish(PUBLISHED, 설명).
설명 = 인스타 릴스 캡션과 같음(ig_reels.caption). 기록은 릴리스 자산 fb_reels.json {slug/short: video_id}.
환경: FB_PAGE_ID, FB_PAGE_TOKEN, GH_TOKEN, TAG, GITHUB_REPOSITORY, ONLY(선택)
"""
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ig_reels import caption  # noqa: E402

G = "https://graph.facebook.com/v26.0"
TOK = os.environ.get("FB_PAGE_TOKEN", "")
PID = os.environ.get("FB_PAGE_ID", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "phdkimworld/kimworld-site")
TAG = os.environ.get("TAG", "")
ONLY = os.environ.get("ONLY", "").strip()
MAX = int(os.environ.get("FB_REELS_MAX", "5") or 5)


def req(method, url, params=None, headers=None):
    data = urllib.parse.urlencode(params or {}).encode() if method == "POST" else None
    if method == "GET" and params:
        url += "?" + urllib.parse.urlencode(params)
    r = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=120) as f:
            return f.status, json.load(f)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except Exception:  # noqa: BLE001
            return e.code, {}


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True)


def err(c):
    e = c.get("error") or c
    return str({k: e.get(k) for k in ("code", "error_subcode", "message")} if isinstance(e, dict) else e)[:200]


def main():
    if not (TOK and PID and TAG):
        print("::warning::FB_PAGE_ID·FB_PAGE_TOKEN·TAG 중 빠진 것 — 페이스북 릴스 건너뜀"); return 0
    rel = json.loads(gh("api", f"repos/{REPO}/releases/tags/{TAG}").stdout or "{}")
    assets = {a["name"]: a for a in rel.get("assets", [])}
    meta = json.load(open("meta.json")) if os.path.exists("meta.json") else []
    log = json.load(open("fb_reels.json")) if os.path.exists("fb_reels.json") else {}
    todo = []
    for m in meta:
        key = f"{m.get('slug')}/short"
        if m.get("kind") != "short" or key in log or (ONLY and m["slug"] != ONLY):
            continue
        a = assets.get(f"{m['slug']}__reel.mp4") or assets.get(f"{m['slug']}__short.mp4")
        if a:
            todo.append((key, m, a["browser_download_url"]))
    if not todo:
        print("::notice::페이스북 릴스: 올릴 쇼츠 없음"); return 0
    done, fail = 0, []
    for key, m, url in todo[:MAX]:
        st, s = req("POST", f"{G}/{PID}/video_reels", {"upload_phase": "start", "access_token": TOK})
        vid = s.get("video_id")
        if st != 200 or not vid:
            fail.append(f"{key} start HTTP {st} {err(s)}"); break
        st, u = req("POST", f"https://rupload.facebook.com/video-upload/v26.0/{vid}",
                    headers={"Authorization": f"OAuth {TOK}", "file_url": url})
        if st != 200 or not u.get("success"):
            fail.append(f"{key} upload HTTP {st} {err(u)}"); continue
        st, fz = req("POST", f"{G}/{PID}/video_reels", {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                                        "description": caption(m, fb=True), "access_token": TOK})
        if st != 200 or not fz.get("success"):
            fail.append(f"{key} finish HTTP {st} {err(fz)}"); continue
        phase = ""
        for _ in range(30):  # 처리 확인(최대 약 5분) — 게시는 finish 로 이미 요청됨
            time.sleep(10)
            _, v = req("GET", f"{G}/{vid}", {"fields": "status", "access_token": TOK})
            stt = (v.get("status") or {})
            phase = stt.get("video_status", "")
            if phase in ("ready", "published", "error") or (stt.get("publishing_phase") or {}).get("status") == "complete":
                break
        if phase == "error":
            fail.append(f"{key} 처리 오류"); continue
        log[key] = vid; done += 1
        json.dump(log, open("fb_reels.json", "w"), ensure_ascii=False, indent=1)
        gh("release", "upload", TAG, "fb_reels.json", "--clobber", "-R", REPO)
        print(f"::notice::페이스북 릴스 게시 {key} → video {vid} ({phase or '처리 중'})")
    if fail:
        print(f"::warning::페이스북 릴스 실패 {fail[0]}")
    print("FBR:" + json.dumps({"posted": done, "left": max(0, len(todo) - done), "fail": fail}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
