"""건강월드 인스타 카드뉴스(@drkim_world) — 운영자 11-30 "인스타는 카드뉴스도 해야 돼".
대기열 social/ig_health/queue.json 맨 위 항목을 캐러셀(4:5 그림 2~10장)로 올린다. 그림은 static/social/health/ig/<slug>/NN.png
(배포되면 https://drkimworld.com/static/social/health/ig/<slug>/NN.png). 캡션에 링크·가격·효능 문장 없음(프로필 링크 안내만).
환경: HEALTH_IG_ACCESS_TOKEN, HEALTH_IG_USER_ID, MODE(post|check), CHANGED_FILE. 토큰 값은 출력하지 않는다.
check: 그림 주소를 컨테이너로 만들어 보기만(게시 안 함)."""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Q = ROOT / "social/ig_health/queue.json"
P = ROOT / "social/ig_health/posted.json"
G = "https://graph.instagram.com/v23.0"
TOK = os.environ.get("HEALTH_IG_ACCESS_TOKEN", "")
UID = os.environ.get("HEALTH_IG_USER_ID", "")
MODE = os.environ.get("MODE", "post")
SITE = "https://drkimworld.com/"
BAD = re.compile(r"https?://|쿠팡|\d[\d,]*원|치료|예방|완치|낫는|낫게")


def call(method, path, **params):
    params["access_token"] = TOK
    data = urllib.parse.urlencode(params)
    url = f"{G}/{path}"
    req = urllib.request.Request(url + "?" + data) if method == "GET" else urllib.request.Request(url, data=data.encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except Exception:
            return e.code, {}


def wait_ready(cid):
    for _ in range(18):
        _, s = call("GET", cid, fields="status_code")
        if s.get("status_code") == "FINISHED":
            return True
        if s.get("status_code") == "ERROR":
            return False
        time.sleep(5)
    return False


def problems(x):
    imgs = x.get("images") or []
    why = []
    if not 2 <= len(imgs) <= 10:
        why.append(f"그림 {len(imgs)}장(2~10장)")
    why += [f"그림 없음 {p}" for p in imgs if not (p.startswith("static/social/health/ig/") and (ROOT / p).is_file())]
    cap = x.get("caption", "")
    if len(cap) > 2200:
        why.append("캡션 2,200자 넘음")
    if BAD.search(cap):
        why.append(f"캡션 금지어 {BAD.search(cap).group(0)}")
    if cap.count("#") > 5:
        why.append("해시태그 5개 넘음")
    sys.path.insert(0, str(ROOT / "scripts")); from tone_ko import bad_tone  # 12-01 운영자 "반말 꺼드럭은 모든 채널에서 금지"
    if bad_tone(cap):
        why.append(f"반말·~다체 {bad_tone(cap)[:2]}")
    from tone_ko import ai_style  # 12-02 운영자 "AI어체 제거 더 신경써"
    if ai_style(cap):
        why.append(f"AI어체 {ai_style(cap)[:2]}")
    return why


def main():
    if not (TOK and UID):
        print("::notice::HEALTH_IG 토큰 없음 — 건너뜀"); return 0
    q = json.loads(Q.read_text()) if Q.exists() else []
    if not q:
        print("::notice::카드뉴스 대기열 비어 있음"); return 0
    if MODE == "post":  # 12-01 운영자 "인스타도 카드까지 해서 10개 채워": 그날(KST) 계정 게시물(릴스 포함)이 10개면 쉰다
        from datetime import timedelta
        today = (datetime.now(timezone.utc) + timedelta(hours=9)).date()
        st, m = call("GET", f"{UID}/media", fields="timestamp", limit="30")
        n = sum(1 for d in m.get("data", []) if (datetime.strptime(d["timestamp"][:19], "%Y-%m-%dT%H:%M:%S") + timedelta(hours=9)).date() == today)
        if n >= 10:
            print(f"::notice::오늘 인스타 {n}개 — 하루 10개 채움, 쉼"); return 0
    x = q[0]
    why = problems(x)
    if why:
        print(f"::error::{x.get('slug')} 형식 위반: {'; '.join(why)} — 대기열 맨 뒤로"); q.append(q.pop(0))
        Q.write_text(json.dumps(q, ensure_ascii=False, indent=1) + "\n"); Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{Q.relative_to(ROOT)}\n"); return 1
    kids = []
    for p in x["images"]:
        st, r = call("POST", f"{UID}/media", image_url=SITE + p, is_carousel_item="true")
        if st != 200 or "id" not in r:
            print(f"::error::{x['slug']} 그림 컨테이너 실패 {p} ({st}) {str(r.get('error', {}).get('message', ''))[:120]}"); return 1
        kids.append(r["id"])
    if MODE == "check":
        print(f"::notice::check 통과 {x['slug']} 그림 {len(kids)}장(게시 안 함)"); return 0
    for k in kids:
        if not wait_ready(k):
            print(f"::error::{x['slug']} 그림 처리 실패 {k}"); return 1
    st, c = call("POST", f"{UID}/media", media_type="CAROUSEL", children=",".join(kids), caption=x.get("caption", ""))
    if st != 200 or "id" not in c or not wait_ready(c["id"]):
        print(f"::error::{x['slug']} 캐러셀 컨테이너 실패 ({st}) {str(c.get('error', {}).get('message', ''))[:120]}"); return 1
    st, pub = call("POST", f"{UID}/media_publish", creation_id=c["id"])
    if st != 200 or "id" not in pub:
        print(f"::error::{x['slug']} 게시 실패 ({st}) {str(pub.get('error', {}).get('message', ''))[:120]}"); return 1
    done = json.loads(P.read_text()) if P.exists() else []
    done.append({"slug": x["slug"], "media": pub["id"], "images": len(kids), "at": datetime.now(timezone.utc).isoformat(timespec="minutes")})
    P.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n"); Q.write_text(json.dumps(q[1:], ensure_ascii=False, indent=1) + "\n")
    Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{Q.relative_to(ROOT)}\n{P.relative_to(ROOT)}\n")
    print(f"::notice::카드뉴스 게시 {x['slug']} → media {pub['id']} · 남은 대기 {len(q) - 1}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
