#!/usr/bin/env python3
"""Threads @drkimworld(건강월드) 댓글 자동 관리 — 운영자 2026-11-27 "댓글 체크 자주 하되 토큰 사용 줄일 방법".

세션을 깨우지 않고 GitHub Actions 가 20분마다 돈다:
  1) 최근 14일 우리 원글의 대화(conversation)에서 남이 단 글 중 아직 답 안 한 것만 고른다 — 새 글이 없으면 모델을 부르지 않고 끝(비용 0).
  2) 약·질환·임신·아이·진단 등 개인 의료 판단이 필요한 글, 너무 길거나 링크가 있는 글은 답하지 않고 '세션 확인' 목록(flagged)에 남긴다.
  3) 나머지는 저가 모델이 합쇼체로 짧게 답 → 규칙 검사(길이·링크·금지어·질병 효능·숫자가 식약처 근거에 있는지) 통과분만 게시.
장부: social/llm/threads_health/state.json {answered: {답글id: 우리답id}, flagged: {답글id: 사유·글}, skipped: {...}}
세션(건강월드 매일 운영)은 flagged 만 읽는다. 값·토큰은 출력하지 않는다.
"""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import llm  # noqa: E402
from llm_jobs import Caller, secret_hits  # noqa: E402

API = "https://graph.threads.net/v1.0"
STATE = ROOT / "social/llm/threads_health/state.json"
# 12-01 운영자 "앞으로는 댓글 달리는 것들 잘 저장해 뒀다가 추후 주제로 삼아": 광고·짧은 댓글을 뺀 모든 댓글 원문을 주제 후보로 쌓는다(아이디는 남기지 않음).
IDEAS = ROOT / "social/health_comments/threads.json"


def keep_idea(t, x, txt, how):
    log = json.loads(IDEAS.read_text()) if IDEAS.exists() else []
    if any(e["id"] == x["id"] for e in log):
        return
    log.append({"id": x["id"], "at": (x.get("timestamp") or "")[:16], "post": (t.get("text") or "").split("\n")[0][:60],
                "text": txt[:400], "how": how, "used": None})
    IDEAS.parent.mkdir(parents=True, exist_ok=True)
    IDEAS.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n")
TOK = os.environ.get("DRKIM_THREADS_ACCESS_TOKEN", "")
FLAG = re.compile(r"약을|약 먹|복용|처방|진단|수술|암|당뇨|고혈압|혈압약|신장|간 수치|임신|수유|아기|아이|어린이|부작용|병원|검사 결과|수치가")
# 광고성 댓글(운영자 11-27 "광고성 댓글 다는 애들 다 차단 및 삭제"): API로는 남의 댓글 삭제·계정 차단이 안 되므로 '숨김'(manage_reply hide)으로 처리하고
# 아이디를 장부 spam 에 모아 운영자가 앱에서 차단하게 한다.
SPAM = re.compile(r"https?://|www\.|\.com|\.kr|오픈채팅|오픈톡|카톡|카카오톡|텔레그램|DM\s?주|디엠|부업|재택|수익\s?인증|월\s?\d+\s?만|투자\s?리딩|코인|리딩방|대출|협찬|체험단|공구|공동구매|할인\s?코드|쿠폰|프로필\s?(링크|확인)|맞팔|선팔|팔로우\s?(해|하면|부탁)", re.I)
BAD = re.compile(r"https?://|쿠팡|구매|추천 제품|치료|예방|완화|낫|꼭 드세요|필수|놀라운|충격|최고|완벽")
# 12-02 운영자 "댓글답변 퀄리티 높이고": 틀에 박힌 답(매번 '식약처 기준…' + '~습니까?' 질문)을 버리고, 그 사람이 한 말에 맞춰 짧고 사람답게.
# 12-05 운영자 "댓글로는 너무 새글 안내 하지 말고 상대방의 말에 공감하고 진정성 있게 답변해. 매번 질문으로 끝내는거도 하지 마. 진정성이 가장 중요해."
#   → 답은 그분 말을 받는 데서 끝낸다: 새 글·다른 글 안내 금지, 끝을 질문으로 맺지 않음(check 가 막음).
PROMO = re.compile(r"새 글|새글|글을 (올렸|썼|정리|따로)|글로 (올|정리|풀어)|(다음|후속|따로|다른|새로운|이어지는) 글|이어서 (썼|정리|올)|따로 정리|정리해 (뒀|두었|올렸)|프로필|팔로우|보러 오")
# 12-14 운영자 "숫자가 없다는 소릴 왜해. 그냥 대화를 해." — 자료에 무엇이 없다는 말은 답에서 뺀다.
DRY = re.compile(r"(초록|논문|근거|자료|연구)(에는?|엔|에서는?|만으로는?)?\s*(\S+\s*){0,3}?(없|나오지 않|나와 있지 않|안 나와|확인되지 않|밝혀지지 않)|숫자[가는]?\s*(따로\s*)?(없|나오지 않|안 나)")
SYSTEM = """너는 영양제 통 뒷면을 논문 숫자로 읽어 주는 '김박사 건강월드' 계정(의사·약사 아님)으로, 우리 글에 달린 남의 댓글에 답한다.
먼저 댓글이 무엇인지 가린다: 경험담 / 질문 / 반론 / 정보 보탬 / 인사·칭찬.
- 경험담: 그분이 말한 구체적인 내용(양·방법·제품 형태)을 짚어 받아 주고, 우리 글의 숫자와 맞는 점이나 덧붙일 확인점 하나.
- 질문: 바로 답부터. 숫자는 아래 근거나 우리 글에 있는 것만. 딱 맞는 숫자가 없으면 숫자 없이 그분 상황에 맞춰 아는 만큼 편하게 이어 말한다.
- 반론: 고맙게 받고, 맞는 부분은 인정하고, 우리 글의 숫자 하나로 차분히. 비꼬지 않고 이기려 하지 않는다.
- 정보 보탬: 무엇이 새로웠는지 한 줄로 받아 주고 필요하면 확인점 하나.
- 인사·칭찬: 한두 문장으로 따뜻하게. 정보를 억지로 붙이지 않는다.
가장 중요한 것은 진정성: 그분이 한 말을 먼저 그대로 받아 공감한다(무엇을 겪었고 어떤 마음인지). 정보는 도움이 될 때만 하나, 가르치려 들지 않는다.
그냥 대화를 한다(12-14 운영자 "답글을 너무 건조하게 다는거 같아. 숫자가 없다는 소릴 왜해. 그냥 대화를 해."): 보고서 말투 말고 마주 앉아 이야기하듯. '초록·논문·근거·자료에 ○○이 없다/나오지 않는다' 같은 자료 사정 이야기는 절대 하지 않는다 — 없는 건 말하지 않고, 있는 이야기로 이어 간다.
형식: 1~3문장, 160자 이내. 정중한 존댓말(~요·~습니다 섞어 자연스럽게). 끝은 질문이 아니라 그분 말을 받는 문장으로 맺는다(물음표로 끝내지 않음).
새 글·다른 글·후속 글·프로필 안내 금지 — 답글은 그분과의 대화일 뿐 홍보 자리가 아니다.
금지: 링크, '쿠팡'·'구매'·제품 추천, 질병 치료·예방·완화·개선 암시, 근거와 우리 글에 없는 숫자, 개인 진단, 과장어, 이모지, '식약처'(쓰려면 '공식 기준'), 자기소개, 사람인지 AI인지에 관한 말.
쉬운 말: 시험·무작위·이중맹검·위약·메타분석 같은 말 대신 연구·가짜 알약·여러 연구를 모아 보니.
AI어체 금지: 흥미로운·주목할 만한·정리하면·결론적으로·그렇다면·결국·즉·~라는 점입니다·~다는 것입니다·~셈입니다·핵심은·중요한 것은·~를 통해·다양한·효과적인·여러분·좋은 질문입니다·공유해 주셔서 감사합니다. 옆 사람에게 말하듯."""
# 12-02 운영자 "ai냐고 묻는 질문은 삭제후 차단": API로는 남의 Threads 댓글 삭제·계정 차단이 안 된다 → 숨김(manage_reply hide) + 아이디를 장부 ai_q 에 모아 운영자가 앱에서 삭제·차단.
# 유튜브는 거절(삭제) + 작성자 차단(banAuthor), 인스타는 댓글 삭제까지 API로 한다(health_comments.py).
AIQ = re.compile(r"(?i)((?<![a-z])ai(?![a-z])|에이아이|인공\s?지능|챗\s?gpt|(?<![a-z])gpt(?![a-z])|지피티|클로드|claude|제미나이|gemini|(?<![가-힣])봇(?=이|인|아니|\s|\?|$)|로봇(?=이|인|아니|\?|$)|자동\s?(답|댓글|응답|생성)|기계가 쓴|사람 맞)")
AIQ_ASK = re.compile(r"\?|냐|니|나요|인가|이죠|맞죠|맞나|아닌가|같은데|같아요|같네|이네|티 나|티나|쓴 거|쓴거|돌리|답변|글이")


def is_ai_question(txt):
    return bool(AIQ.search(txt) and AIQ_ASK.search(txt))



def call(method, path, params):
    params = dict(params, access_token=TOK)
    q = urllib.parse.urlencode(params)
    url = f"{API}/{path}?{q}" if method == "GET" else f"{API}/{path}"
    req = urllib.request.Request(url, data=None if method == "GET" else q.encode(), method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def facts_for(text):
    import yaml
    y = yaml.safe_load(open(ROOT / "health/health.yaml"))
    gs = y.get("guides") or y.get("ingredients")
    gs = gs if isinstance(gs, list) else list(gs.values())
    out = []
    for g in gs:
        names = [g.get("name", "")] + re.split(r"[,(·)]", g.get("aka", "") or "")
        if any(n and n.strip() and n.strip() in text for n in names):
            f = "; ".join(f"{x['text']} — {x['dose']}" for x in g.get("functions", []))
            out.append(f"[{g.get('name')}] 식약처 기능: {f} / 고를 때: {' '.join(g.get('choose', []))} / 주의: {' '.join(g.get('cautions', []))}")
    out = out[:4]
    # 12-07 운영자 "지식 아카이브를 만들어서 … 질문이 들어오면 그 범위내에서 좀더 깊은 답변": 우리가 읽고 쓴 연구 카드(ops hw_archive.py export)
    #   에서 같은 성분 카드를 붙인다. 카드 줄은 PubMed 초록 숫자만 정리한 것 — 답의 숫자 검사(check)도 이 줄을 근거로 인정한다.
    cp = ROOT / "health/evidence_cards.json"
    if cp.exists():
        cards = json.loads(cp.read_text()).get("cards", [])
        words = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", text))
        scored = []
        for c in cards:
            hit = [i for i in c.get("ings", []) if i and i in text]
            if not hit:
                continue
            body = " ".join(c.get("notes", []))
            scored.append((len(hit) * 5 + sum(1 for w in words if w in body), c))
        scored.sort(key=lambda x: -x[0])
        for _, c in scored[:3]:
            out.append(f"[연구 {c.get('cite', '')} PMID {c['pmid']}] " + " / ".join(c.get("notes", []))[:700])
    return "\n".join(out)


def check(ans, facts):
    """facts 에는 공식 근거 + 우리 글 본문이 함께 들어온다(숫자는 둘 중 어디에든 있어야 함)."""
    if not ans or len(ans) > 300 or BAD.search(ans) or secret_hits(ans):
        return "길이·링크·금지어"
    from tone_ko import bad_tone, ai_style  # 12-01 운영자 "반말 꺼드럭은 모든 채널에서 금지"
    if bad_tone(ans):
        return "반말·~다체"
    if ai_style(ans):  # 12-02 운영자 "AI어체 제거 더 신경써"
        return "AI어체 " + ai_style(ans)[0]
    if PROMO.search(ans):
        return "새 글 안내(12-05 금지)"
    if ans.rstrip().endswith(("?", "？")):
        return "질문으로 끝남(12-05 금지)"
    if DRY.search(ans):
        return "자료 사정 말(12-14 금지)"
    for n in re.findall(r"\d[\d,.]*", ans):
        if n.replace(",", "") not in facts.replace(",", "") and n not in ("1", "2", "3", "4"):
            return f"근거에 없는 숫자 {n}"
    return ""


def my_roots(days=14):
    """12-05 운영자 "고정글 댓글에 답해. 댓글 모니터 강화": 예전엔 me/threads 최신 40개만 봐서(하루 12편↑ → 약 3일치)
    12-02 고정글 댓글을 8시간 놓쳤다. 이제 14일 안 원글을 모두(100개씩 넘겨 가며) + 고정글(posted.json slug 'pinned-…')은 날짜와 상관없이 늘 본다."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    out, seen, after = [], set(), None
    for _ in range(6):
        prm = {"fields": "id,text,timestamp", "limit": 100}
        if after:
            prm["after"] = after
        r = call("GET", "me/threads", prm)
        old = False
        for t in r.get("data", []):
            if datetime.strptime(t["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc) < since:
                old = True; continue
            if t["id"] not in seen:
                seen.add(t["id"]); out.append(t)
        after = ((r.get("paging") or {}).get("cursors") or {}).get("after")
        if old or not after or not r.get("data"):
            break
    try:
        posted = json.loads((ROOT / "social/threads_health/posted.json").read_text())
    except Exception:
        posted = []
    for d in posted:
        rid = d.get("root")
        if rid and str(d.get("slug", "")).startswith("pinned") and rid not in seen:
            try:
                t = call("GET", rid, {"fields": "id,text,timestamp"})
                if t.get("id"):
                    seen.add(t["id"]); out.append(t)
            except Exception as e:
                print(f"::warning::고정글 {rid} 못 읽음: {e}")
    return out


SHORT_REPLIES = [  # 12-22 독립 검증 반영
    "들러 주셔서 고맙습니다. 오늘도 편안한 하루 보내세요.",
    "반응 남겨 주셔서 고맙습니다. 건강 잘 챙기세요.",
    "읽어 주셔서 감사합니다. 따뜻한 하루 보내세요.",
    "함께해 주셔서 고맙습니다. 오늘은 무리하지 마시고 편히 쉬세요.",
    "고맙습니다. 몸도 마음도 편한 하루 보내세요.",
]


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else {"answered": {}, "flagged": {}, "skipped": {}}


def keep_24h(rows, out, now):
    """12-15 운영자 "트래픽 개선안 독립 에이전트 반영": 조회는 모을 때까지 쌓인 값이라 글마다 나이가 달라 견주기 어렵다 →
    게시 24~36시간 사이 처음 모은 조회를 views_24h(그때 나이 views_24h_age 시간)로 남기고 다음 복기에도 그대로 옮긴다."""
    try:
        prev_all = {r["id"]: r for r in json.loads(out.read_text()).get("posts", [])}
        prev = {k: r for k, r in prev_all.items() if r.get("views_24h") is not None}
    except Exception:
        prev, prev_all = {}, {}
    for r in rows:
        if r["id"] in prev:
            r["views_24h"], r["views_24h_age"] = prev[r["id"]]["views_24h"], prev[r["id"]].get("views_24h_age")
            continue
        try:
            age = (now - datetime.strptime(r["at"], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)).total_seconds() / 3600
        except Exception:
            continue
        if 24 <= age < 36 and r.get("views") is not None:
            r["views_24h"], r["views_24h_age"] = r["views"], round(age, 1)
    # 12-17 운영자 "독립 에이전트 불러서 진단받고 반영해": 첫 반응을 같은 나이로 견주려고 1시간·3시간 조회도 남긴다(그 구간에 처음 모은 값)
    for key, lo, hi in (("views_1h", 0.75, 2), ("views_3h", 2.5, 5)):
        for r in rows:
            if r["id"] in prev_all and prev_all[r["id"]].get(key) is not None:
                r[key], r[key + "_age"] = prev_all[r["id"]][key], prev_all[r["id"]].get(key + "_age")
                continue
            try:
                age = (now - datetime.strptime(r["at"], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)).total_seconds() / 3600
            except Exception:
                continue
            if lo <= age < hi and r.get("views") is not None:
                r[key], r[key + "_age"] = r["views"], round(age, 1)


def review():
    """복기(운영자 11-27 '30일 루틴' — 전날 성과 매일 10분 복기·잘된 훅 모아두기): 최근 14일 원글 지표를 표로. 모델 안 부름."""
    rows = []
    for t in my_roots(14):
        try:
            m = {d["name"]: (d.get("values") or [{}])[0].get("value", d.get("total_value", {}).get("value", 0))
                 for d in call("GET", f"{t['id']}/insights", {"metric": "views,likes,replies,reposts,quotes,shares"}).get("data", [])}
        except Exception:
            m = {}
        rows.append({"id": t["id"], "at": t["timestamp"][:16], "hook": (t.get("text") or "").split("\n")[0][:60], **m})
    # 12-01 운영자 "유튜브는 아무거나 만들지 말고 쓰레드에서 잘된거로 골라서 만들어": 정시 게시 기록(slug)과 잇고 전부 남긴다
    posted = json.loads((ROOT / "social/threads_health/posted.json").read_text()) if (ROOT / "social/threads_health/posted.json").exists() else []
    slug = {d.get("root"): d.get("slug") for d in posted}
    own = {d.get("root"): len(d.get("parts") or []) + (1 if d.get("first_comment") else 0) for d in posted}
    for r in rows:
        r["slug"] = slug.get(r["id"])
        r["their_replies"] = max(0, (r.get("replies") or 0) - own.get(r["id"], 0))  # 내 이어지는 글·첫 댓글 빼고 남이 단 답글
        r["score"] = (r.get("views") or 0) + 30 * r["their_replies"] + 20 * (r.get("likes") or 0) + 50 * ((r.get("reposts") or 0) + (r.get("quotes") or 0) + (r.get("shares") or 0))
    rows.sort(key=lambda r: -(r.get("views") or 0))
    out = ROOT / "social/llm/threads_health/review.json"
    keep_24h(rows, out, datetime.now(timezone.utc))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "posts": rows}, ensure_ascii=False, indent=1) + "\n")
    cf = os.environ.get("CHANGED_FILE")
    if cf:
        Path(cf).write_text(str(out.relative_to(ROOT)) + "\n")
    for r in rows[:5]:
        print(f"  조회 {r.get('views')} 좋아요 {r.get('likes')} 댓글 {r.get('replies')} | {r['hook']}")
    return 0


def snap():
    """12-17 운영자 "독립 에이전트 불러서 진단받고 반영해": 복기표(6시간마다)로는 1시간·3시간 조회를 못 잡는다 →
    20분 실행마다 게시 5시간 안 된 원글만 조회를 불러 review.json 의 views_1h·views_3h 를 채운다(가벼움: 보통 1~3편)."""
    out = ROOT / "social/llm/threads_health/review.json"
    if not out.exists():
        return 0
    d = json.loads(out.read_text())
    rows = {r["id"]: r for r in d.get("posts", [])}
    now = datetime.now(timezone.utc); changed = False
    for t in my_roots(1):
        age = (now - datetime.strptime(t["timestamp"][:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)).total_seconds() / 3600
        for key, lo, hi in (("views_1h", 0.75, 2), ("views_3h", 2.5, 5)):
            r = rows.get(t["id"])
            if not (lo <= age < hi) or (r and r.get(key) is not None):
                continue
            try:
                v = next((x.get("values") or [{}])[0].get("value", x.get("total_value", {}).get("value", 0))
                         for x in call("GET", f"{t['id']}/insights", {"metric": "views"}).get("data", []) if x.get("name") == "views")
            except Exception:
                continue
            if r is None:
                r = rows[t["id"]] = {"id": t["id"], "at": t["timestamp"][:16], "hook": (t.get("text") or "").split("\n")[0][:60]}
                d.setdefault("posts", []).append(r)
            r[key], r[key + "_age"] = v, round(age, 1); changed = True
    if changed:
        out.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
        cf = os.environ.get("CHANGED_FILE")
        if cf:
            Path(cf).write_text(str(out.relative_to(ROOT)) + "\n")
    return 0


def main():
    dry = "--dry" in sys.argv
    if "--review" in sys.argv and TOK:
        return review()
    if "--snap" in sys.argv and TOK:
        return snap()
    if not TOK:
        print("::notice::DRKIM_THREADS_ACCESS_TOKEN 없음 — 건너뜀"); return 0
    st = load(); seen = set(st["answered"]) | set(st["flagged"]) | set(st["skipped"]) | set(st.get("spam", {})) | set(st.get("ai_q", {}))
    me = call("GET", "me", {"fields": "id,username"})
    roots = my_roots(14)
    new, ctx, byid, already = [], {}, {}, False
    for t in roots:
        conv = call("GET", f"{t['id']}/conversation", {"fields": "id,text,username,timestamp,replied_to", "reverse": "false"}).get("data", [])
        byid.update({c["id"]: c for c in conv})
        # 12-02 답 품질: 원글 한 줄만이 아니라 우리 타래 본문 전체를 맥락으로 준다
        ctx[t["id"]] = ((t.get("text") or "") + "\n" + "\n".join((c.get("text") or "") for c in conv if c.get("username") == me.get("username")))[:2500]
        # 2027-01-01: 세션이 직접 답한 댓글은 장부에 늦게 들어와 두 번 답할 수 있음 → 내 답이 이미 달린 댓글은 장부에 적고 넘어간다
        mine = {(c.get("replied_to") or {}).get("id"): c["id"] for c in conv if c.get("username") == me.get("username")}
        for x in conv:
            if x.get("username") != me.get("username") and x["id"] not in seen:
                if x["id"] in mine:
                    st["answered"][x["id"]] = {"answer": mine[x["id"]], "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "by": "session"}; already = True; continue
                new.append((t, x))
    print(f"원글 {len(roots)} · 새 답글 {len(new)}")
    if not new and not already:
        return 0
    caller = Caller("hwcomments", mock=dry); changed = already  # 12-01: shared 는 실행당 1회라 두 번째 댓글부터 실패로 표시됐음
    for t, x in new[:6]:
        txt = (x.get("text") or "").strip()
        if SPAM.search(txt):
            if not dry:
                try:
                    call("POST", f"{x['id']}/manage_reply", {"hide": "true"})
                    hid = True
                except Exception:
                    hid = False
            else:
                hid = False
            st.setdefault("spam", {})[x["id"]] = {"who": x.get("username"), "text": txt[:200], "hidden": hid, "at": x.get("timestamp")}
            changed = True; print(f"::notice::광고성 댓글 숨김 @{x.get('username')} ({'숨김' if hid else '숨김 실패'})"); continue
        if is_ai_question(txt):
            hid = False
            if not dry:
                try:
                    call("POST", f"{x['id']}/manage_reply", {"hide": "true"}); hid = True
                except Exception:
                    pass
            st.setdefault("ai_q", {})[x["id"]] = {"who": x.get("username"), "text": txt[:200], "hidden": hid, "at": x.get("timestamp"), "todo": "앱에서 삭제·차단"}
            changed = True; print(f"::warning::AI 질문 댓글 숨김 @{x.get('username')} ({'숨김' if hid else '숨김 실패'}) — 앱에서 삭제·차단 필요"); continue
        if len(txt) < 4 or re.fullmatch(r"[\W\d_ㅋㅎ]+", txt):
            # 12-22 운영자 "모든 댓글에 뭐라도 답해": 짧은 반응·이모지에도 독립 검증 받은 짧은 인사로 답한다
            ans = SHORT_REPLIES[int(x["id"]) % len(SHORT_REPLIES)]
            if dry:
                print(f"[dry] {x['id']} → {ans}"); continue
            c = call("POST", "me/threads", {"media_type": "TEXT", "text": ans, "reply_to_id": x["id"]})
            time.sleep(5)
            p = call("POST", "me/threads_publish", {"creation_id": c["id"]})
            st["answered"][x["id"]] = {"answer": p.get("id"), "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "by": "short"}
            changed = True; print(f"::notice::짧은 반응에 답함 {x['id']} → {p.get('id')}"); continue
        if FLAG.search(txt) or re.search(r"https?://", txt) or len(txt) > 400:
            st["flagged"][x["id"]] = {"why": "의료 판단·링크·긴 글 — 세션 확인", "who": x.get("username"), "text": txt[:300], "root": t["id"]}; changed = True
            dry or keep_idea(t, x, txt, "flagged"); continue
        # 12-02 운영자 "댓글 퀄리티 높여"(@ninjabe_sunshine 한 분께 자동 답이 6번 연달아 같은 걸 물어 'AI신가요?'까지 나옴):
        # 그분과 우리 사이에 이미 오간 대화를 거슬러 모아 맥락으로 주고, 같은 대화에서 자동 답은 2번까지만, 이어지는 답에서는 묻지 않는다.
        hist, cur, mine_n = [], x, 0
        while len(hist) < 8:
            pid = (cur.get("replied_to") or {}).get("id")
            if not pid or pid == t["id"] or pid not in byid:
                break
            par = byid[pid]
            ours = par.get("username") == me.get("username")
            if ours:
                gp = (par.get("replied_to") or {}).get("id")
                if gp == t["id"] or gp not in byid or byid[gp].get("username") == me.get("username"):
                    break  # 우리 타래 본문(이어지는 글)에 단 댓글 — 대화 이력 아님
                mine_n += 1
            hist.append(("우리" if ours else "그분") + ": " + (par.get("text") or "")[:200])
            cur = par
        hist = hist[::-1]
        if mine_n >= 2:
            # 12-22 운영자 "모든 댓글에 뭐라도 답해": 넘기지 않고 세션이 직접 답하도록 flagged 로
            st["flagged"][x["id"]] = {"why": "같은 분과 자동 답 2번 넘음 — 세션이 직접 답", "who": x.get("username"), "text": txt[:300], "root": t["id"]}
            changed = True; dry or keep_idea(t, x, txt, "flagged"); continue
        dry or keep_idea(t, x, txt, "answered")
        facts = facts_for((t.get("text") or "") + " " + txt) or facts_for("오메가3 비타민D 마그네슘")
        body = ctx.get(t["id"]) or (t.get("text") or "")
        prev = ("\n\n이 분과 이미 나눈 대화(오래된 것부터):\n" + "\n".join(hist) + "\n→ 이어지는 답입니다. 그분이 이미 답한 것을 다시 묻지 말고, 이번 답은 질문 없이 1~2문장으로 받아 주세요.") if hist else ""
        r = caller.ask(system=SYSTEM, user=f"우리 글(원글과 이어지는 글):\n{body}{prev}\n\n댓글: {txt}\n\n공식 근거:\n{facts}", tier="top", max_tokens=1200)  # 12-02 답 품질: Opus
        facts = facts + "\n" + body
        if r["status"] in ("run_cap", "daily_cap", "no_key", "no_credit", "budget", "bad_key"):
            print(f"::notice::모델 상한·키 없음({r['status']}) — 남은 댓글은 다음 실행"); break
        ans = (r.get("text") or "").strip()
        why = r["status"] if r["status"] != "ok" else check(ans, facts)
        if not why and hist and "?" in ans:
            why = "이어지는 답에 질문"
        if why:
            st["flagged"][x["id"]] = {"why": f"자동 답 실패: {why}", "who": x.get("username"), "text": txt[:300], "draft": ans[:300], "root": t["id"]}; changed = True; continue
        if dry:
            print(f"[dry] {x['id']} → {ans}"); continue
        c = call("POST", "me/threads", {"media_type": "TEXT", "text": ans, "reply_to_id": x["id"]})
        time.sleep(5)
        p = call("POST", "me/threads_publish", {"creation_id": c["id"]})
        st["answered"][x["id"]] = {"answer": p.get("id"), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        changed = True
        print(f"::notice::답함 {x['id']} → {p.get('id')}")
    if changed and not dry:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n")
        cf = os.environ.get("CHANGED_FILE")
        if cf:
            Path(cf).write_text(str(STATE.relative_to(ROOT)) + "\n" + (str(IDEAS.relative_to(ROOT)) + "\n" if IDEAS.exists() else ""))
    caller.log(ROOT / "social/llm/threads_health/last.json", caller.last or "ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
