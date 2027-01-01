#!/usr/bin/env python3
"""건강월드 유튜브·인스타 댓글 답(12-01 운영자 "모든 플랫폼 댓글 답변 맡아서 해"). Threads 는 threads_health_inbox.py 가 같은 규칙으로 한다.
  python scripts/health_comments.py            새 댓글 → 광고는 숨김/건너뜀, 약·질환·임신 등은 '세션 확인'(flagged), 나머지는 모델이 답 → 규칙 검사 통과분만 게시
  python scripts/health_comments.py --reply yt|ig <댓글id> <답 글>   세션이 flagged 에 직접 답할 때
장부 social/llm/health_comments/state.json {yt:{answered,flagged,skipped}, ig:{...}}. 댓글 원문은 주제 후보로 social/health_comments/{youtube,instagram}.json(아이디 없이).
환경: HEALTH_YT_CLIENT_ID·HEALTH_YT_CLIENT_SECRET·HEALTH_YT_REFRESH_TOKEN, HEALTH_IG_ACCESS_TOKEN·HEALTH_IG_USER_ID. 값은 출력하지 않는다. 채널 ID가 건강월드가 아니면 유튜브는 아무것도 안 함."""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from threads_health_inbox import SYSTEM, FLAG, SPAM, facts_for, check, is_ai_question  # noqa: E402
from llm_jobs import Caller  # noqa: E402

STATE = ROOT / "social/llm/health_comments/state.json"
CH = "UCNh9LrCUc0nTPKLMWPhnviw"
G = "https://graph.instagram.com/v23.0"
IGT, IGU = os.environ.get("HEALTH_IG_ACCESS_TOKEN", ""), os.environ.get("HEALTH_IG_USER_ID", "")
changed = set()
SYS = SYSTEM.replace("Threads 계정", "유튜브·인스타그램 계정")


def load():
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    for k in ("yt", "ig"):
        st.setdefault(k, {"answered": {}, "flagged": {}, "skipped": {}})
    return st


def idea(platform, cid, where, txt, how):
    p = ROOT / f"social/health_comments/{ {'yt': 'youtube', 'ig': 'instagram'}[platform]}.json"
    log = json.loads(p.read_text()) if p.exists() else []
    if any(e["id"] == cid for e in log):
        return
    log.append({"id": cid, "at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "post": where[:60], "text": txt[:400], "how": how, "used": None})
    p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n"); changed.add(p)


# ---------- 유튜브 ----------
def yt():
    if not os.environ.get("HEALTH_YT_REFRESH_TOKEN"):
        return None
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    c = Credentials(None, refresh_token=os.environ["HEALTH_YT_REFRESH_TOKEN"], client_id=os.environ["HEALTH_YT_CLIENT_ID"],
                    client_secret=os.environ["HEALTH_YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    c.refresh(Request()); y = build("youtube", "v3", credentials=c, cache_discovery=False)
    if y.channels().list(part="id", mine=True).execute()["items"][0]["id"] != CH:
        print("::error::유튜브 채널 ID 다름 — 건너뜀"); return None
    return y


def yt_new(y, seen):
    r = y.commentThreads().list(part="snippet,replies", allThreadsRelatedToChannelId=CH, maxResults=50, order="time", textFormat="plainText").execute()
    out = []
    for t in r.get("items", []):
        s = t["snippet"]["topLevelComment"]["snippet"]
        if s.get("authorChannelId", {}).get("value") == CH or t["id"] in seen:
            continue
        mine = any(x["snippet"].get("authorChannelId", {}).get("value") == CH for x in (t.get("replies") or {}).get("comments", []))
        if not mine:
            out.append((t["id"], s.get("videoId", ""), s["textDisplay"].strip()))
    return out


def yt_remove(y, cid):
    """12-02 운영자 "ai냐고 묻는 질문은 삭제후 차단": 유튜브는 댓글 거절(채널에서 사라짐) + 작성자 차단까지 API로 된다."""
    y.comments().setModerationStatus(id=cid, moderationStatus="rejected", banAuthor=True).execute()
    return "삭제·차단"


def yt_reply(y, cid, text):
    return y.comments().insert(part="snippet", body={"snippet": {"parentId": cid, "textOriginal": text}}).execute()["id"]


# ---------- 인스타 ----------
def ig(method, path, **p):
    p["access_token"] = IGT
    data = urllib.parse.urlencode(p)
    req = urllib.request.Request(f"{G}/{path}?{data}") if method == "GET" else urllib.request.Request(f"{G}/{path}", data=data.encode(), method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def ig_rows(mid, count):
    """댓글 수는 있는데 목록이 비는 일이 있음(2027-01-01 실제 3건을 '새 댓글 0'으로 넘김) — 다른 모양으로 한 번씩 더 부르고, 그래도 비면 경고로 남긴다."""
    tried = []
    for name, path, fields in (("목록", f"{mid}/comments", "id,text,username,replies{username}"), ("짧은 목록", f"{mid}/comments", "id,text"),
                               ("게시물에 붙여", mid, "comments{id,text,username}")):
        try:
            r = ig("GET", path, fields=fields, **({"limit": "50"} if path != mid else {}))
            rows = (r.get("comments") or {}).get("data", []) if path == mid else r.get("data", [])
            tried.append(f"{name} {len(rows)}")
            if rows:
                return rows
        except urllib.error.HTTPError as e:
            tried.append(f"{name} HTTP {e.code} {e.read().decode('utf-8', 'replace')[:160]}")
    print(f"::warning::인스타 댓글을 못 읽음 {mid}: 댓글 수 {count}, " + " · ".join(tried))
    return []


def ig_new(seen):
    if not (IGT and IGU):
        return []
    me = ig("GET", "me", fields="username").get("username")
    since = datetime.now(timezone.utc) - timedelta(days=30)
    out = []
    for m in ig("GET", f"{IGU}/media", fields="id,caption,timestamp,comments_count", limit="50").get("data", []):
        if not m.get("comments_count") or datetime.strptime(m["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc) < since:
            continue
        rows = ig_rows(m["id"], m["comments_count"])
        for c in rows:
            if c.get("username") == me or c["id"] in seen:
                continue
            if any(x.get("username") == me for x in (c.get("replies") or {}).get("data", [])):
                continue
            out.append((c["id"], (m.get("caption") or "").split("\n")[0], (c.get("text") or "").strip()))
    return out


def ig_remove(cid):
    """인스타는 내 게시물의 댓글 삭제까지 API로 된다(계정 차단은 앱에서)."""
    p = urllib.parse.urlencode({"access_token": IGT})
    with urllib.request.urlopen(urllib.request.Request(f"{G}/{cid}?{p}", method="DELETE"), timeout=60) as r:
        r.read()
    return "삭제(차단은 앱에서)"


def ig_reply(cid, text):
    return ig("POST", f"{cid}/replies", message=text)["id"]


def handle(platform, items, reply, caller, st, dry, remove=None):
    S = st[platform]
    for cid, where, txt in items[:8]:
        if is_ai_question(txt):
            how = "확인만(dry)"
            if not dry and remove:
                try:
                    how = remove(cid)
                except Exception as e:
                    how = f"실패 {type(e).__name__}: {str(e)[:80]}"
            S.setdefault("ai_q", {})[cid] = {"text": txt[:200], "how": how, "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}; changed.add(STATE)
            print(f"::warning::{platform} AI 질문 댓글 {cid} → {how}"); continue
        if SPAM.search(txt):
            S["skipped"][cid] = {"why": "광고성", "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}; changed.add(STATE); continue
        if len(re.sub(r"[\W\dㅋㅎ_]", "", txt)) < 3:
            S["skipped"][cid] = {"why": "짧음·이모지", "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}; changed.add(STATE); continue
        if FLAG.search(txt) or re.search(r"https?://", txt) or len(txt) > 400:
            S["flagged"][cid] = {"why": "의료 판단·링크·긴 글 — 세션 확인", "text": txt[:300], "where": where[:80]}; changed.add(STATE)
            idea(platform, cid, where, txt, "flagged"); continue
        facts = facts_for(where + " " + txt) or facts_for("오메가3 비타민D 마그네슘")
        r = caller.ask(system=SYS, user=f"우리 글·영상: {where[:300]}\n댓글: {txt}\n\n공식 기준 근거:\n{facts}", tier="top", max_tokens=1200)
        if r["status"] in ("run_cap", "daily_cap", "no_key", "no_credit", "budget", "bad_key"):
            print(f"::notice::모델 상한·키 없음({r['status']}) — 남은 댓글은 다음 실행"); break
        ans = (r.get("text") or "").strip()
        why = r["status"] if r["status"] != "ok" else check(ans, facts)
        idea(platform, cid, where, txt, "auto")
        if why:
            S["flagged"][cid] = {"why": f"자동 답 실패: {why}", "text": txt[:300], "draft": ans[:300], "where": where[:80]}; changed.add(STATE); continue
        if dry:
            print(f"[dry] {platform} {cid} → {ans}"); continue
        try:
            rid = reply(cid, ans)
        except Exception as e:
            print(f"::warning::{platform} 답글 실패 {cid}: {str(e)[:160]}"); continue
        S["answered"][cid] = {"answer": rid, "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}; changed.add(STATE)
        print(f"::notice::{platform} 답함 {cid}")


def main():
    dry = "--dry" in sys.argv
    st = load()
    if "--reply" in sys.argv:  # 세션 수동 답: --reply yt|ig id text
        i = sys.argv.index("--reply"); plat, cid, text = sys.argv[i + 1], sys.argv[i + 2], sys.argv[i + 3]
        if re.search(r"https?://|쿠팡|치료|예방|완치|낫", text):
            print("::error::답 글에 링크·금지어"); return 1
        rid = yt_reply(yt(), cid, text) if plat == "yt" else ig_reply(cid, text)
        st[plat]["answered"][cid] = {"answer": rid, "at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "by": "session"}
        st[plat]["flagged"].pop(cid, None); changed.add(STATE)
    else:
        caller = Caller("hwcomments", mock=dry)
        seen = lambda p: set(st[p]["answered"]) | set(st[p]["flagged"]) | set(st[p]["skipped"]) | set(st[p].get("ai_q", {}))
        try:
            y = yt()
            if y:
                items = yt_new(y, seen("yt")); print(f"유튜브 새 댓글 {len(items)}")
                handle("yt", items, lambda c, t: yt_reply(y, c, t), caller, st, dry, remove=lambda c: yt_remove(y, c))
        except Exception as e:
            print(f"::warning::유튜브 확인 실패 {type(e).__name__}: {str(e)[:160]}")
        try:
            items = ig_new(seen("ig")); print(f"인스타 새 댓글 {len(items)}")
            handle("ig", items, ig_reply, caller, st, dry, remove=ig_remove)
        except urllib.error.HTTPError as e:
            print(f"::warning::인스타 확인 실패 HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
        except Exception as e:
            print(f"::warning::인스타 확인 실패 {type(e).__name__}: {str(e)[:160]}")
    if changed and not dry:
        STATE.parent.mkdir(parents=True, exist_ok=True); STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n"); changed.add(STATE)
        cf = os.environ.get("CHANGED_FILE")
        if cf:
            Path(cf).write_text("\n".join(str(p.relative_to(ROOT)) for p in changed) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
