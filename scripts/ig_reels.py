"""건강월드 쇼츠 → 인스타 @drkim_world 릴스 (2026-11-29 운영자 "진행해": 쇼츠를 릴스로, 프로필 링크가 바로 눌리는 인스타에서 몰로)

health-yt-run.yml 이 부른다. 릴리스(TAG)의 `<slug>__short.mp4` 자산 주소를 그대로 video_url 로 쓴다(공개 저장소).
캡션 = meta.json 의 제목(#Shorts 뺌) + 설명란의 ※ 안내 줄 + '기준표·제품 목록은 프로필 링크' + 해시태그 5개.
쿠팡 링크·가격·효능 문장은 넣지 않는다(인스타 캡션 링크는 눌리지 않고, 법·정책은 HEALTH_CHANNEL 2장).
같은 영상을 두 번 올리지 않도록 릴리스 자산 ig_reels.json {slug/kind: media_id} 에 적는다.

모드:
  check  — 첫 대상 하나로 컨테이너만 만들고 FINISHED 까지 확인(게시 안 함). 주소를 인스타가 받아 가는지 시험.
  post   — 이번 묶음(meta.json)의 새 쇼츠는 모두(최대 5편), 없으면 지난 쇼츠 MAX(기본 1)편 게시.
환경: HEALTH_IG_ACCESS_TOKEN, HEALTH_IG_USER_ID, GH_TOKEN, TAG, GITHUB_REPOSITORY, MODE, ONLY(선택: slug 하나)
"""
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request

G = "https://graph.instagram.com/v23.0"
TOK = os.environ.get("HEALTH_IG_ACCESS_TOKEN", "")
UID = os.environ.get("HEALTH_IG_USER_ID", "")
REPO = os.environ.get("GITHUB_REPOSITORY", "phdkimworld/kimworld-site")
TAG = os.environ.get("TAG", "")
MODE = os.environ.get("MODE", "check")
MAX = int(os.environ.get("MAX", "1") or 1)  # 11-30 하루 1편(몰아 올리기 금지)
ONLY = os.environ.get("ONLY", "").strip()


def call(method, path, **params):
    params["access_token"] = TOK
    data = urllib.parse.urlencode(params).encode()
    url = f"{G}/{path}"
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode())
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except Exception:
            return e.code, {}


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True)


def caption(m):
    title = re.sub(r"\s*#Shorts\s*", " ", m.get("title", "")).strip()
    notes = [l.strip() for l in m.get("description", "").split("\n") if l.strip().startswith("※")][:2]
    tags = []
    for t in m.get("tags", []):
        t = re.sub(r"[^0-9A-Za-z가-힣]", "", t)
        if t and t.lower() != "shorts" and t not in tags:
            tags.append(t)
    # 12-03 운영자 "쇼츠나 릴스처럼 링크 안 눌리는 경우엔 바이오 링크로 유도하고 거기서 뭘 검색해야 방금 본 케이스를 찾을 수 있는지 안내":
    # meta 의 find(찾는 말)·find_title(그 맞춤 페이지 제목) → '프로필 링크 → 맨 위 찾기에 ○○ → △△'
    # 12-23 흥행 릴스 조사: 정리표 영상은 첫 줄 저장 안내 + 표 내용을 글로(meta 의 reel_lines), 프로필 안내는 뒤로
    rl = [str(l).strip() for l in m.get("reel_lines") or [] if str(l).strip()]
    # 12-23 릴스 진단: 인스타는 앞 한두 줄만 보이고 접힘 → 대가성 표시와 제목을 같은 첫 줄에, 표 내용 → 저장 안내
    head = [*("· " + l for l in rl), "", m.get("reel_save") or "저장해 두고 통 뒷면과 비교해 보세요.", ""] if rl else []
    # 12-23 독립 검증: 릴스 캡션에 대가성 표시가 없었음 → 항상 첫 줄
    head = ["[광고] 쿠팡 파트너스 수수료를 받습니다 | " + title, "", *head]
    if m.get("find") and m.get("find_note"):  # 12-23 독립 검증: 표기 읽는 법 영상은 제품을 그 기준으로 고른 게 아니라 '기준에 맞는 제품만'이라 하지 않음
        lines = [*head, f"{m['find']} 제품 모음: 프로필 링크(김박사 건강몰) → 맨 위 찾기에서 '{m['find']}' 검색", m["find_note"]]
    elif m.get("find"):
        lines = [*head, f"영상에서 말씀드린 기준에 맞는 제품: 프로필 링크(김박사 건강몰) → 맨 위 찾기에서 '{m['find']}' 검색"
                 + (f" → '{m['find_title']}'" if m.get("find_title") else ""), "찾기 어려우신 분들을 위해 기준에 맞는 제품만 한 페이지에 정리해 두었습니다."]
    else:
        lines = [*head, "성분별 기준표·제품 목록은 프로필 링크(김박사 건강몰)에서."]
    if notes:
        lines += [""] + notes
    lines += ["", "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.", "", " ".join("#" + t for t in tags[:5])]
    return "\n".join(lines)[:2000]


def main():
    if not (TOK and UID and TAG):
        print("::error::HEALTH_IG_ACCESS_TOKEN·HEALTH_IG_USER_ID·TAG 중 빠진 것"); return 1
    st, me = call("GET", "me", fields="username")
    if st != 200 or me.get("username") != "drkim_world":
        print(f"::error::토큰 계정 확인 실패(HTTP {st}, {me.get('username')}) — @drkim_world 만 게시"); return 1
    rel = json.loads(gh("api", f"repos/{REPO}/releases/tags/{TAG}").stdout or "{}")
    assets = {a["name"]: a for a in rel.get("assets", [])}
    meta = json.load(open("meta.json")) if os.path.exists("meta.json") else []
    batch = {m.get("slug") for m in meta if m.get("kind") == "short"}  # 이번에 유튜브에 올린 쇼츠 묶음
    # 12-02 "쇼츠만 릴스로 다 올려": 지난 쇼츠 묶음(reels_meta.json — 맥에서 다시 렌더해 올린 것)도 함께 본다. 최신 편 먼저.
    if os.path.exists("reels_meta.json"):
        seen = {m.get("slug") for m in meta}
        meta = meta + [m for m in json.load(open("reels_meta.json")) if m.get("slug") not in seen]
    log = json.load(open("ig_reels.json")) if os.path.exists("ig_reels.json") else {}
    todo = []
    for m in meta:
        if m.get("kind") != "short":
            continue
        key = f"{m['slug']}/short"
        if key in log or (ONLY and m["slug"] != ONLY):
            continue
        a = assets.get(f"{m['slug']}__reel.mp4") or assets.get(f"{m['slug']}__short.mp4")  # 11-30: 릴스용 클린 엔딩 판이 있으면 그것
        if a:
            todo.append((key, m, a["browser_download_url"]))
    if not todo and MODE == "check" and ONLY:  # meta 에 없어도 자산만으로 주소 시험
        a = assets.get(f"{ONLY}__short.mp4")
        if a:
            todo.append((f"{ONLY}/short", {"title": ONLY}, a["browser_download_url"]))
    if not todo:
        print("::notice::올릴 쇼츠 없음(이미 올렸거나 mp4 자산 없음)"); return 0
    # 12-06 운영자 "컷툰으로 5개씩 만들어 매일 … 쇼츠는 릴스화해서 인스타에도 올리고": 이번 묶음의 새 쇼츠는 모두(최대 5편) 올린다.
    # 지난 쇼츠(reels_meta.json) 몰아 올리기는 여전히 한 번에 MAX(기본 1)편.
    new = sum(1 for k, m, _ in todo if m.get("slug") in batch)
    done = 0
    for key, m, url in todo[: (1 if MODE == "check" else max(MAX, min(new, 5)))]:
        st, c = call("POST", f"{UID}/media", media_type="REELS", video_url=url, caption=caption(m), share_to_feed="true")
        cid = c.get("id")
        if st != 200 or not cid:
            print(f"::error::{key} 컨테이너 실패 HTTP {st}: {str(c.get('error', c))[:200]}"); continue
        status = ""
        for _ in range(40):  # 최대 약 6~7분
            time.sleep(10)
            _, s = call("GET", cid, fields="status_code,status")
            status = s.get("status_code", "")
            if status in ("FINISHED", "ERROR", "EXPIRED"):
                break
        if status != "FINISHED":
            print(f"::error::{key} 처리 실패 {status}: {str(s.get('status', ''))[:150]}"); continue
        if MODE == "check":
            print(f"::notice::{key} 주소 시험 통과(컨테이너 FINISHED, 게시 안 함)"); return 0
        st, p = call("POST", f"{UID}/media_publish", creation_id=cid)
        if st != 200 or not p.get("id"):
            print(f"::error::{key} 게시 실패 HTTP {st}: {str(p.get('error', p))[:200]}"); continue
        log[key] = p["id"]; done += 1
        json.dump(log, open("ig_reels.json", "w"), ensure_ascii=False, indent=1)
        gh("release", "upload", TAG, "ig_reels.json", "--clobber", "-R", REPO)
        print(f"::notice::릴스 게시 {key} → media {p['id']}")
    return 0 if (done or MODE == "check") else 1


if __name__ == "__main__":
    sys.exit(main())
