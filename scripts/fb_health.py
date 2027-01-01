#!/usr/bin/env python3
"""페이스북 페이지를 '김박사 건강월드'로 쓰기(12-06 운영자 "김박사 건강월드 페이지로 싹 바꾼뒤 쓰레드글 그대로 포스팅 해. 이전 게시물은 다 숨김").

  python scripts/fb_health.py read            페이지 이름·소개·웹사이트·게시물 수(숨김/보임)
  python scripts/fb_health.py rebrand         소개·웹사이트·프로필 사진·커버를 건강월드로(이름은 API가 막으면 운영자가 앱에서)
  python scripts/fb_health.py hide            예전 게시물을 모두 숨김(지우지 않음). 기록 social/facebook_health/hidden.json
  python scripts/fb_health.py unhide          hide 로 숨긴 글을 되돌림
  python scripts/fb_health.py refresh         이미 올린 글 본문을 지금 규칙(기준 칸 어긋난 줄 빼기)으로 고쳐 씀
  python scripts/fb_health.py cross           건강월드 Threads 글(social/threads_health/posted.json)을 본문 그대로 페이지에 올림
                                              (12-23부터 하루 1편, 조회 많은 글을 짧게, 기록 social/facebook_health/posted.json)

비밀값 FB_PAGE_ID·FB_PAGE_TOKEN(값 출력 금지). 결과는 'FBH:' 한 줄 JSON과 ::notice:: 주석.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://graph.facebook.com/v26.0"
D = ROOT / "social" / "facebook_health"
TH_POSTED = ROOT / "social" / "threads_health" / "posted.json"
FB_POSTED = D / "posted.json"
HIDDEN = D / "hidden.json"
# 12-23 운영자 "흥행 채널 성공공식 배워 반영"·"결과 나오면 알아서 반영해": Threads 복사(하루 20편 안팎, 글당 조회 약 2) → 하루 1편.
#   올린 지 MIN_AGE_H~MAX_AGE_H 시간 된 Threads 글 중 조회가 가장 많은 것을, 그림 1장 + 원글·연구 답글·안전 문장으로 짧게. 본문에 링크 없음(건강몰 주소는 페이지 소개).
#   14일 뒤(2027-01-06) 글당 조회·팔로워·몰 방문으로 다시 본다.
PER_DAY = 1
MIN_AGE_H, MAX_AGE_H = 20, 72
REVIEW = ROOT / "social" / "llm" / "threads_health" / "review.json"
OG = ROOT / "health" / "og"
FB_HEAD = "[광고] 김박사 건강몰은 쿠팡 파트너스 활동으로 수수료를 제공받습니다."  # 12-24 조사 반영: 대가성 표시는 맨 끝이 아니라 첫 줄
FB_TAIL = "고르는 기준은 페이지 소개에 있는 김박사 건강몰에 정리해 두었습니다."
SITE = "https://health.drkimworld.com"
PROFILE = {
    "about": "영양제, 고르기 전에 확인할 것만. 연구 숫자와 통 뒷면 기준으로 고르는 법을 전합니다.",
    "website": SITE,
}
NAME = "김박사 건강월드"
PICTURE = ROOT / "health" / "og" / "icon-512.png"
COVER = D / "cover.png"


class FbError(RuntimeError):
    pass


def env():
    tok, pid = os.environ.get("FB_PAGE_TOKEN"), os.environ.get("FB_PAGE_ID")
    if not tok or not pid:
        print("::error::FB_PAGE_ID 또는 FB_PAGE_TOKEN 비밀값 없음")
        sys.exit(1)
    print(f"::add-mask::{tok}")
    return tok, pid


def call(method, path, params, tok, body=None, ctype=None):
    url = f"{API}/{path}"
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = body if body is not None else urllib.parse.urlencode(params).encode()
    h = {"Authorization": f"OAuth {tok}"}
    if ctype:
        h["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        b = e.read().decode(errors="replace").replace(tok, "***")
        try:
            err = json.loads(b).get("error", {})
        except ValueError:
            err = {}
        raise FbError(f"HTTP {e.code} code={err.get('code')}: {err.get('message', b)[:200]}") from None


def multipart(fields, fname, path):
    b = uuid.uuid4().hex
    out = b""
    for k, v in fields.items():
        out += f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    out += (f"--{b}\r\nContent-Disposition: form-data; name=\"{fname}\"; filename=\"{path.name}\"\r\n"
            f"Content-Type: image/png\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{b}--\r\n".encode()
    return out, f"multipart/form-data; boundary={b}"


def load(p, default):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(p, v):
    D.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ch = os.environ.get("CHANGED_FILE")
    if ch:
        with open(ch, "a") as f:
            f.write(str(p.relative_to(ROOT)) + "\n")


def all_posts(tok, pid):
    out, params, path = [], {"fields": "id,created_time,is_hidden,is_published", "limit": 100}, f"{pid}/posts"
    while path and len(out) < 5000:
        r = call("GET", path, params, tok)
        out += r.get("data", [])
        nxt = (r.get("paging") or {}).get("next")
        if not nxt:
            break
        q = urllib.parse.urlparse(nxt)
        path = q.path.split("/", 2)[2]  # /v26.0/<path>
        params = dict(urllib.parse.parse_qsl(q.query))
        params.pop("access_token", None)
    return out


def read(tok, pid):
    res = {}
    for fields in ("name,about,website,category,followers_count,fan_count,link,is_published", "name,about,website,category,followers_count,fan_count,link", "name,about,website,category,link", "name"):
        try:
            res["page"] = call("GET", pid, {"fields": fields}, tok)
            break
        except FbError as e:
            res["page_error"] = str(e)
    try:
        ps = all_posts(tok, pid)
        res["posts"] = {"all": len(ps), "hidden": sum(1 for p in ps if p.get("is_hidden") or p.get("is_published") is False), "oldest": min((p["created_time"] for p in ps), default=""), "newest": max((p["created_time"] for p in ps), default="")}
    except FbError as e:
        res["posts_error"] = str(e)
    print("FBH:" + json.dumps(res, ensure_ascii=False))
    pg = res.get("page", {})
    print(f"::notice::페이지 이름 '{pg.get('name')}' · 웹사이트 {pg.get('website')} · 공개 {pg.get('is_published')} · 팔로워 {pg.get('followers_count')} · 게시물 {res.get('posts')}")
    return 0


def rebrand(tok, pid):
    res = {}
    for k, v in PROFILE.items():
        try:
            call("POST", pid, {k: v}, tok)
            res[k] = "ok"
        except FbError as e:
            res[k] = str(e)
    try:
        call("POST", pid, {"name": NAME}, tok)
        res["name"] = "ok"
    except FbError as e:
        res["name"] = "API로 못 바꿈 — 운영자가 페이스북 앱에서: " + str(e)
    try:
        body, ct = multipart({}, "source", PICTURE)
        call("POST", f"{pid}/picture", {}, tok, body=body, ctype=ct)
        res["picture"] = "ok"
    except FbError as e:
        res["picture"] = str(e)
    try:
        body, ct = multipart({"published": "false"}, "source", COVER)
        ph = call("POST", f"{pid}/photos", {}, tok, body=body, ctype=ct)
        call("POST", pid, {"cover": ph["id"], "offset_y": "0"}, tok)
        res["cover"] = "ok"
    except (FbError, KeyError) as e:
        res["cover"] = str(e)
    print("FBH:" + json.dumps(res, ensure_ascii=False))
    for k, v in res.items():
        print(f"::{'notice' if v == 'ok' else 'warning'}::{k}: {v}")
    return 0 if all(v == "ok" for k, v in res.items() if k != "name") else 1


def hide(tok, pid, undo=False):
    hidden = load(HIDDEN, {})
    mine = {v.get("fb_id") for v in load(FB_POSTED, {}).values()}
    done, fail = 0, []
    if undo:
        for i in list(hidden):
            try:
                how = hidden[i].get("how", "is_hidden") if isinstance(hidden[i], dict) else "is_hidden"
                call("POST", i, {how: "true" if how == "is_published" else "false"}, tok)
                hidden.pop(i)
                done += 1
            except FbError as e:
                fail.append(f"{i}: {e}")
    else:
        for p in all_posts(tok, pid):
            if p["id"] in mine or p.get("is_hidden") or p.get("is_published") is False or p["id"] in hidden:
                continue
            # 페이지가 직접 올린 글은 is_hidden 이 막힘(#100 Cannot hide story posted by page itself) → 게시 취소(is_published=false)로 숨김. 지우지 않으며 unhide 로 되돌림.
            try:
                try:
                    call("POST", p["id"], {"is_hidden": "true"}, tok)
                    how = "is_hidden"
                except FbError as e1:
                    if "posted by page itself" not in str(e1):
                        raise
                    call("POST", p["id"], {"is_published": "false"}, tok)
                    how = "is_published"
                hidden[p["id"]] = {"at": p.get("created_time", ""), "how": how}
                done += 1
            except FbError as e:
                fail.append(f"{p['id']}: {e}")
                if len(fail) >= 5:
                    break
    save(HIDDEN, hidden)
    print("FBH:" + json.dumps({"mode": "unhide" if undo else "hide", "done": done, "total_hidden": len(hidden), "fail": fail[:5]}, ensure_ascii=False))
    print(f"::notice::{'되돌림' if undo else '숨김'} {done}개 · 지금 숨긴 글 {len(hidden)}개 · 실패 {len(fail)}")
    if fail:
        print(f"::warning::{fail[0]}")
    return 0 if not fail else 1


def fb_text(entry):
    body = entry.get("body")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except ValueError:
            body = [body]
    parts = [str(b).strip() for b in (body or []) if str(b).strip()]
    text = "\n\n".join(parts)
    # 12-06 이미 Threads 에 올라간 글의 기준 칸에 본문과 어긋난 줄(연구 조건·본문에 없는 숫자)이 있으면 페이스북에는 빼고 올린다(threads_health_post.crit_ok 와 같은 규칙).
    story = "\n".join(l for l in text.split("\n") if not l.startswith("· "))
    keep = []
    for l in text.split("\n"):
        m = re.match(r"· ([^:]+): (.+)$", l)
        if m and (m.group(1) == "연구 조건" or not all(n in story for n in re.findall(r"\d+(?:\.\d+)?", m.group(2)))):
            continue
        keep.append(l)
    return "\n".join(keep).replace("utm_source=threads", "utm_source=facebook")


def fb_short(entry):
    """하루 1편용 짧은 글: 원글 + 연구 답글(두 번째) + 안전 문장 + 건강몰 안내(대가성 표시). 링크 없음. 고민형(답글 3개)이 아니면 ''."""
    parts = [p.strip() for p in (entry.get("body") or []) if str(p).strip()] if isinstance(entry.get("body"), list) else []
    if len(parts) != 5 or "http" not in parts[4]:  # 원글 + 답글 3개 + 링크 칸
        return ""
    safe = [l for l in parts[3].split("\n\n이 글의 기준")[0].split("\n") if "http" not in l and not l.startswith("통 뒷면")]
    txt = "\n\n".join([FB_HEAD, parts[0], parts[2], "\n".join(safe), FB_TAIL])
    return "" if "http" in txt else txt


def pick_daily(th, done, views, now):
    """오늘(KST) 아직 안 올렸으면 MIN_AGE_H~MAX_AGE_H 시간 된 글 중 조회가 가장 많은 것 하나."""
    day = (now + timedelta(hours=9)).date().isoformat()
    if sum(1 for v in done.values() if v.get("day") == day) >= PER_DAY:
        return None
    c = []
    for e in th:
        if not e.get("slug") or not e.get("at") or e["slug"] in done or e.get("deleted") or not fb_short(e):
            continue
        age = (now - datetime.fromisoformat(e["at"].replace("Z", "+00:00"))).total_seconds() / 3600
        if MIN_AGE_H <= age <= MAX_AGE_H:
            c.append(e)
    return max(c, key=lambda e: views.get(e["slug"], 0)) if c else None


def cross(tok, pid):
    th = load(TH_POSTED, [])
    th = th if isinstance(th, list) else list(th.values())
    done = load(FB_POSTED, {})
    now = datetime.now(timezone.utc)
    views = {r.get("slug"): r.get("views") or 0 for r in load(REVIEW, {}).get("posts", [])}
    e = pick_daily(th, done, views, now)
    todo = [e] if e else []
    n, fail = 0, []
    for e in todo:
        msg, img = fb_short(e), OG / f"b-{e['slug']}.png"
        try:
            if img.exists():
                body, ct = multipart({"message": msg}, "source", img)
                r = call("POST", f"{pid}/photos", {}, tok, body=body, ctype=ct)
            else:
                r = call("POST", f"{pid}/feed", {"message": msg}, tok)
            done[e["slug"]] = {"fb_id": r.get("post_id") or r.get("id"), "at": e.get("at"), "day": (now + timedelta(hours=9)).date().isoformat()}
            n += 1
            print(f"::notice::페이스북 게시 {e['slug']}")
        except FbError as ex:
            fail.append(f"{e['slug']}: {ex}")
            break
    if n:
        save(FB_POSTED, done)
    print("FBH:" + json.dumps({"mode": "cross", "posted": n, "left": max(0, len(todo) - n), "fail": fail}, ensure_ascii=False))
    if fail:
        print(f"::warning::페이스북 게시 실패 {fail[0]}")
    # 12-20 운영자 "이렇게까진 필요없어. 다른 소스랑 동일하게 처리해": 매시 글별 지표(stats) 수집 중단 — 페이스북은 관리 화면 채널·출처 표에서 다른 소스와 똑같이 본다
    return 0 if not fail else 1


# 12-19 운영자 "페북 페이지도 트랙킹해 관리 페이지에서": 올린 글별 조회·도달·반응·댓글·공유와 페이지 팔로워 → stats.json → 관리 화면 '페이스북 페이지' 칸.
#   cross(매시 Threads 게시 뒤)가 끝에 부른다. 최근 30일 글 중 오래 안 고친 것부터 PER_STATS 편씩(호출 수 제한). 공개 지표만, 매출 없음.
STATS = D / "stats.json"
PER_STATS = 25
METRICS = {"post_media_view": "views", "post_impressions_unique": "reach", "post_clicks": "clicks"}


def pick_stats(done, posts, now, n=PER_STATS, days=30):
    """다시 셀 글: 최근 days 일 안에 올린 글 중 마지막으로 센 때(upd)가 오래된 것부터 n편."""
    cut = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M")
    c = [s for s, v in done.items() if v.get("fb_id") and v.get("at", "") >= cut]
    return sorted(c, key=lambda s: ((posts.get(s) or {}).get("upd", ""), s))[:n]


def stats(tok, pid, n=PER_STATS):
    now = datetime.now(timezone.utc)
    st = load(STATS, {})
    posts, done = st.get("posts", {}), load(FB_POSTED, {})
    bad = st.get("bad_metrics", {})
    # 안 되는 지표(권한·폐지)는 하루 한 번만 다시 시도
    use = [m for m in METRICS if not bad.get(m) or bad[m].get("at", "") < (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")]
    errs, k = [], 0
    for s in pick_stats(done, posts, now, n):
        row = dict(posts.get(s) or {})
        try:
            r = call("GET", done[s]["fb_id"], {"fields": "shares,reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)"}, tok)
            row.update(reactions=((r.get("reactions") or {}).get("summary") or {}).get("total_count", 0),
                       comments=((r.get("comments") or {}).get("summary") or {}).get("total_count", 0),
                       shares=(r.get("shares") or {}).get("count", 0))
        except FbError as e:
            errs.append(f"{s}: {e}")
            if "code=190" in str(e) or "HTTP 401" in str(e):
                break
            continue
        for m in list(use):
            try:
                ins = call("GET", f"{done[s]['fb_id']}/insights", {"metric": m}, tok).get("data", [])
                vals = (ins[0].get("values") or [{}]) if ins else [{}]
                row[METRICS[m]] = vals[-1].get("value")  # 메타가 빈 값을 주면 0이 아니라 None(못 셈)
                bad.pop(m, None)
            except FbError as e:
                bad[m] = {"at": now.strftime("%Y-%m-%dT%H:%M"), "err": str(e)[:160]}
                use.remove(m)
        row["at"] = done[s].get("at", "")
        row["upd"] = now.strftime("%Y-%m-%dT%H:%M")
        posts[s] = row
        k += 1
    page = st.get("page", {})
    for fields in ("followers_count,fan_count", "followers_count"):
        try:
            page = {kk: v for kk, v in call("GET", pid, {"fields": fields}, tok).items() if kk != "id"}
            break
        except FbError as e:
            errs.append(f"page: {e}")
    # 2027-01-02: 건강 릴스는 아무도 안 세고 있었음 → 01-06 판정용으로 같이 셈(빈 값은 None = 못 셈)
    reels = dict(st.get("reels") or {})
    try:
        for v in call("GET", f"{pid}/video_reels", {"fields": "id,created_time", "limit": 40}, tok).get("data", []):
            try:
                ins = call("GET", f"{v['id']}/video_insights", {}, tok).get("data", [])
            except FbError as e:
                errs.append(f"reel {v['id']}: {e}"); ins = []
            val = {x.get("name"): (x.get("values") or [{}])[0].get("value") for x in ins}
            reels[v["id"]] = {"at": v.get("created_time", ""), "plays": val.get("fb_reels_total_plays", val.get("blue_reels_play_count"))}
    except FbError as e:
        errs.append(f"reels: {e}")
    st.update(at=now.strftime("%Y-%m-%dT%H:%M"), page=page, posts=posts, bad_metrics=bad, n_posted=len(done), reels=reels)
    if k or page:
        save(STATS, st)
    print("FBH:" + json.dumps({"mode": "stats", "counted": k, "reels": len(reels), "reel_plays": sorted((r["plays"] for r in reels.values() if r.get("plays") is not None), reverse=True)[:40], "page": page, "bad_metrics": sorted(bad), "err": errs[:3]}, ensure_ascii=False))
    if errs:
        print(f"::warning::페이스북 지표 {errs[0]}")
    return 0


def refresh(tok, pid):
    """12-06 이미 페이스북에 올린 글의 본문을 지금 fb_text 규칙으로 고쳐 쓴다(기준 칸의 어긋난 줄 빼기). 글 id 는 그대로."""
    th = load(TH_POSTED, [])
    th = {e.get("slug"): e for e in (th if isinstance(th, list) else th.values())}
    done = load(FB_POSTED, {})
    n, fail = 0, []
    for slug, v in done.items():
        e = th.get(slug)
        if not e or not v.get("fb_id"):
            continue
        try:
            call("POST", v["fb_id"], {"message": fb_text(e)}, tok)
            n += 1
        except FbError as ex:
            fail.append(f"{slug}: {ex}")
    print("FBH:" + json.dumps({"mode": "refresh", "edited": n, "fail": fail[:5]}, ensure_ascii=False))
    print(f"::notice::페이스북 글 본문 고침 {n}편 · 실패 {len(fail)}")
    if fail:
        print(f"::warning::{fail[0]}")
    return 0 if not fail else 1


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "read"
    tok, pid = env()
    if mode == "read":
        return read(tok, pid)
    if mode == "rebrand":
        return rebrand(tok, pid)
    if mode == "hide":
        return hide(tok, pid)
    if mode == "unhide":
        return hide(tok, pid, undo=True)
    if mode == "cross":
        return cross(tok, pid)
    if mode == "stats":
        return stats(tok, pid, n=200)
    if mode == "refresh":
        return refresh(tok, pid)
    print(f"::error::모르는 mode {mode}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
