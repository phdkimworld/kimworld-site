"""건강 채널 SNS 게시물별 성과(2026-11-30 운영자 "구글 드라이브로 … 소통해", 제미나이가 Threads·인스타를 직접 못 열어서).
Threads @drkimworld(DRKIM_THREADS_ACCESS_TOKEN) 최근 25개 + 인스타 @drkim_world(HEALTH_IG_ACCESS_TOKEN) 최근 50개(릴스는 평균 시청 초·건너뛴 비율까지)의
글 첫 줄·시각·조회·좋아요·답글·리포스트·공유를 social_metrics.json 으로. 토큰은 출력하지 않는다. 공개 게시물의 공개 지표만."""
import json, os, urllib.parse, urllib.request


def get(url, **p):
    try:
        with urllib.request.urlopen(url + "?" + urllib.parse.urlencode(p), timeout=40) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return {"_err": e.code, **json.load(e)}
        except Exception:
            return {"_err": e.code}


def threads(tok):
    G = "https://graph.threads.net/v1.0"
    me = get(f"{G}/me", fields="username", access_token=tok)
    posts = get(f"{G}/me/threads", fields="id,text,timestamp,permalink,media_type", limit=25, access_token=tok).get("data", [])
    out = []
    for p in posts:
        ins = get(f"{G}/{p['id']}/insights", metric="views,likes,replies,reposts,quotes,shares", access_token=tok)
        m = {d["name"]: (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value")) for d in ins.get("data", [])}
        out.append({"at": p.get("timestamp"), "text": (p.get("text") or "")[:300], "url": p.get("permalink"), **m})
    return {"account": me.get("username"), "posts": out, "err": me.get("_err")}


def instagram(tok):
    G = "https://graph.instagram.com/v23.0"
    me = get(f"{G}/me", fields="username,followers_count,media_count", access_token=tok)
    media = get(f"{G}/me/media", fields="id,caption,timestamp,permalink,media_type,like_count,comments_count,media_product_type", limit=50, access_token=tok).get("data", [])
    out = []
    for m in media:
        ins = get(f"{G}/{m['id']}/insights", metric="reach,views,saved,shares", access_token=tok)
        v = {d["name"]: (d.get("values") or [{}])[0].get("value") for d in ins.get("data", [])}
        if m.get("media_product_type") == "REELS":  # 12-23 릴스 판정용. 항목마다 따로 불러 하나가 안 돼도 나머지는 남김
            for k in ("ig_reels_avg_watch_time", "ig_reels_video_view_total_time", "reels_skip_rate"):
                x = get(f"{G}/{m['id']}/insights", metric=k, access_token=tok)
                v.update({d["name"]: (d.get("values") or [{}])[0].get("value") for d in x.get("data", [])})
        out.append({"at": m.get("timestamp"), "type": m.get("media_type"), "caption": (m.get("caption") or "")[:200],
                    "url": m.get("permalink"), "likes": m.get("like_count"), "comments": m.get("comments_count"), **v})
    return {"account": me.get("username"), "followers": me.get("followers_count"), "media_count": me.get("media_count"), "posts": out, "err": me.get("_err")}


res = {}
if os.environ.get("TH"):
    res["threads"] = threads(os.environ["TH"])
if os.environ.get("IG"):
    res["instagram"] = instagram(os.environ["IG"])
json.dump(res, open("social_metrics.json", "w"), ensure_ascii=False, indent=1)
for k, v in res.items():
    print(f"::notice::{k} @{v.get('account')} 게시물 {len(v.get('posts', []))}개{' 오류 ' + str(v.get('err')) if v.get('err') else ''}")
