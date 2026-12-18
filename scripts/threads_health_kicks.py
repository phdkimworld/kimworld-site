#!/usr/bin/env python3
"""건강월드 Threads 운영 킥(12-01 운영자 "셀프 리포, 일일 덕담 등. 쓰레드 킥들도 다시 해. 이건 10개 외로 치는거야").
하루 10개 목표(유튜브·블로그·인스타)와 별도. 값·토큰은 출력하지 않는다.
  KICK=greet  : social/threads_health/greetings.json 에서 30일 안 안 쓴 인사 글 하나(링크·제품·숫자·팁 없음, 덕담만 — 12-04 운영자 "팁 같은건 빼고 그냥 진짜 덕담으로") — 하루 1번
  KICK=repost : posted.json 원글 중 2~21일 지난 것, 조회수 가장 높은 것 하나를 내 계정으로 리포스트(같은 글 두 번 안 함, 풀었다 다시 하기 없음) — 하루 1번
  KICK=repost_conv SLUG=<글> REPLY=<요약> : 12-08 운영자 "때 됐는데 괜찮은게 없을 때에는 오래 됐지만 전환 좋았던걸 리포스트 하고 요약한뒤 링크 다시 댓글에 달아놔"
               → 12-08 운영자 "원글이 그대로 나오고 댓글만 추가되는 걸로 보이는데 … 자연스러운 방법으로 바꿔": 기본 리포스트(재게시) 대신 인용 게시 —
               요약을 본문으로 한 새 글이 옛 원글을 인용(quote_post_id). → 12-08 운영자 "리포스트 시엔 그냥 링크 댓글 달지 마": 링크 댓글 없음. 같은 원글 두 번 안 함. 하루 상한 없음(게시 칸이 빌 때만 부름)
남의 글에는 손대지 않는다(댓글·리포스트 자동화 금지 유지)."""
import json, os, random, sys, time, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from threads_health_post import call, pub, TOK, ROOT, P  # noqa: E402

G = ROOT / "social/threads_health/greetings.json"
K = ROOT / "social/threads_health/kicks.json"
now = datetime.now(timezone.utc)


def load(p, d):
    return json.loads(p.read_text()) if p.exists() else d


def done_today(log, kind):
    kst = (now + timedelta(hours=9)).date().isoformat()
    return any(e["kind"] == kind and e.get("kst_day") == kst for e in log)


def greet(log):
    pool = load(G, [])
    recent = {e.get("key") for e in log if e["kind"] == "greet" and datetime.fromisoformat(e["at"]) > now - timedelta(days=30)}
    dow = (now + timedelta(hours=9)).weekday()  # 0=월
    only = {"weekend": (5, 6), "mon-label": (0,), "monday-reset": (0,)}
    left = [g for g in pool if g["key"] not in recent and dow in only.get(g["key"], range(7))]
    if not left:
        print("::warning::인사 글이 모두 30일 안에 쓰임 — greetings.json 을 채울 것"); return None
    g = left[0] if os.environ.get("PICK_FIRST") else random.choice(left)
    from tone_ko import bad_tone, ai_style  # 12-02 AI어체도 막음
    if "http" in g["text"] or len(g["text"]) > 300 or bad_tone(g["text"]) or ai_style(g["text"]):
        print(f"::error::인사 글 {g['key']} 형식 위반"); return None
    mid = pub(g["text"])  # 12-04 운영자 "아침인사는 영양제 커뮤에 올리지 마" — 주제 태그 없이
    return {"kind": "greet", "key": g["key"], "id": mid}


def repost(log):
    seen = {e.get("key") for e in log if e["kind"] == "repost"}
    cands = []
    for d in load(P, []):
        if d.get("deleted") or not d.get("root") or d["root"] in seen:
            continue
        at = datetime.fromisoformat(d["at"])
        if not (now - timedelta(days=21) < at < now - timedelta(days=2)):
            continue
        try:
            m = call("GET", f"{d['root']}/insights", {"metric": "views"})
            v = m["data"][0].get("values", [{}])[0].get("value") or m["data"][0].get("total_value", {}).get("value") or 0
        except Exception:
            continue
        cands.append((v, d)); time.sleep(1)
    if not cands:
        print("::notice::리포스트할 글 없음(2~21일 지난 원글)"); return None
    v, d = max(cands, key=lambda x: x[0])
    r = call("POST", f"{d['root']}/repost", {})
    return {"kind": "repost", "key": d["root"], "slug": d.get("slug"), "views_before": v, "id": r.get("id")}


def repost_conv(log):
    slug, text = os.environ.get("SLUG", "").strip(), os.environ.get("REPLY", "").strip()
    d = next((x for x in load(P, []) if x.get("slug") == slug and x.get("root") and not x.get("deleted")), None)
    if not d:
        print(f"::error::posted.json 에 {slug} 원글 없음"); return None
    if d["root"] in {e.get("key") for e in log if e["kind"] in ("repost", "repost_conv")}:
        print(f"::error::{slug} 는 이미 리포스트함 — 다른 글로"); return None
    from tone_ko import bad_tone, ai_style
    body = text  # 12-08 운영자 "리포스트 시엔 그냥 링크 댓글 달지 마": 요약 본문 + 원글 인용만, 링크 댓글 없음
    bad = bad_tone(body) or ai_style(body)
    if not body or "http" in body or len(body) > 500 or bad:
        print(f"::error::인용 글 형식 위반(요약만·링크 없음·500자·존댓말·AI어체) — {bad}"); return None
    qid = pub(body, quote=d["root"])  # 요약 본문 + 옛 원글 인용 = 피드에 새 글로 뜸
    # 12-09 운영자 "알아서 반영"(독립 수익성 평가: 링크 없는 리포스트는 몰로 가는 길이 없음) → 7일 A/B:
    #   한국 날짜가 홀수인 날만 인용 글 아래에 맞춤 페이지 링크 답글 1개(utm_medium=repost_link). 짝수 날은 링크 없음(12-08 방식).
    # 12-18 운영자 "이런 일 없게 해"(링크 없이 나간 글) → 리포스트도 링크 없음 갈래 폐기, 늘 링크 답글
    arm = "link"
    rid = None
    if arm == "link":
        from threads_health_post import pub_retry
        u = f"https://health.drkimworld.com/p/{slug}/?utm_source=threads&utm_medium=repost_link&utm_campaign={slug}"
        try:
            rid = pub_retry(f"연구 기준에 맞는 제품은 여기에 모아 두었습니다.\n{u}", reply_to=qid)
        except Exception as e:
            print(f"::warning::링크 답글 실패 {type(e).__name__}")
    print(f"::notice::repost_conv A/B {arm}")
    return {"kind": "repost_conv", "mode": "quote", "key": d["root"], "slug": slug, "id": qid, "ab": arm, "link_reply": rid}


def main():
    if not TOK:
        print("::notice::토큰 없음 — 건너뜀"); return 0
    kind = os.environ.get("KICK", "")
    if kind not in ("greet", "repost", "repost_conv"):
        print("::error::KICK 은 greet·repost·repost_conv"); return 1
    log = load(K, [])
    # 12-10 운영자 "독립 에이전트 불러서 트래픽 점검받고 반영해": 12-09 하루 인용 리포스트 12건 뒤 조회가 무너짐(스팸 신호 우려) → repost_conv 도 하루 1번
    if done_today(log, kind):
        print(f"::notice::오늘 {kind} 이미 함"); return 0
    try:
        e = greet(log) if kind == "greet" else repost(log) if kind == "repost" else repost_conv(log)
    except urllib.error.HTTPError as x:
        print(f"::error::{kind} 실패 HTTP {x.code}: {x.read().decode('utf-8', 'replace')[:300]}"); return 1
    if not e:
        return 0
    e.update(at=now.isoformat(timespec="minutes"), kst_day=(now + timedelta(hours=9)).date().isoformat())
    log.append(e); K.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n")
    Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{K.relative_to(ROOT)}\n")
    print(f"::notice::{kind} 완료 {e.get('key')} id={e.get('id')}"); return 0


if __name__ == "__main__":
    sys.exit(main())
