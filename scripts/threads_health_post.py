#!/usr/bin/env python3
"""건강월드 Threads 정해진 시각 자동 게시(운영자 2026-11-27 30일 루틴 '하루 2~3개 같은 시각' + 토큰 절약).
대기열 social/threads_health/queue.json 맨 위 글을 올리고(text 원글, reply 를 '\\n===\\n'으로 나눈 이어지는 글, 링크는 마지막 조각만),
원글에 first_comment 를 단 뒤 대기열에서 빼고 social/threads_health/posted.json 에 기록. 대기열이 비면 아무것도 안 함.
대기열 채우기는 세션(운영 저장소 tools/hw_threads_llm.py — 공용 API 초안 + 검사) 몫. 값·토큰은 출력하지 않는다.
"""
import random, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
Q = ROOT / "social/threads_health/queue.json"
P = ROOT / "social/threads_health/posted.json"
API = "https://graph.threads.net/v1.0"
TOK = os.environ.get("DRKIM_THREADS_ACCESS_TOKEN", "")
# 운영자 11-27 빌리쌤 팁 "자신만의 시그니처 장착": 모든 원글 끝에 같은 서명 한 줄(이미 있거나 500자 넘으면 생략)
SIG = "— 영양제 뒷면 읽어 주는 김박사 —"
LINK_OK = re.compile(r"https://(link\.coupang\.com/a/|health\.drkimworld\.com/)")


def call(method, path, params):
    q = urllib.parse.urlencode(dict(params, access_token=TOK))
    qs = method in ("GET", "DELETE")
    req = urllib.request.Request(f"{API}/{path}?{q}" if qs else f"{API}/{path}", data=None if qs else q.encode(), method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def pub(text, reply_to=None, topic=None, image=None, quote=None):
    # 11-30: 비교표·성분표 이미지형(저장·리포스트가 가장 많은 포맷) — static/social/health/ 아래 그림을 첫 글에 한 장
    p = {"media_type": "IMAGE", "image_url": image if image.startswith("https://") else "https://drkimworld.com/" + image, "text": text} if image else {"media_type": "TEXT", "text": text}
    if reply_to:
        p["reply_to_id"] = reply_to
    if topic:
        p["topic_tag"] = topic
    if quote:  # 12-08 인용 게시(옛 원글을 요약 글 아래 붙임)
        p["quote_post_id"] = quote
    c = call("POST", "me/threads", p)
    if not (reply_to and re.search(r"https?://", text)):
        time.sleep(5); return call("POST", "me/threads_publish", {"creation_id": c["id"]})["id"]
    # 12-24: 링크 답글은 거절(HTTP 400) 뒤 새로 만들어 올리면 타래에서 떨어졌다(재시도 7편 모두, 한 번에 올라간 15편은 모두 이어짐 — 간격이 아니라 거절이 갈랐다).
    #   5초 만에 게시하면 링크 준비가 덜 끝날 수 있음 → 20초 넘게 두고 준비 상태를 본 뒤 게시, 그래도 거절되면 새로 만들지 않고 같은 것을 다시 게시
    ready(c["id"])
    for i in range(3):
        try:
            return call("POST", "me/threads_publish", {"creation_id": c["id"]})["id"]
        except urllib.error.HTTPError as e:
            if e.code >= 500 or i == 2:  # 5xx 는 이미 올라갔을 수 있어 여기서 되풀이하지 않는다
                raise
            body = e.read().decode("utf-8", "replace")
            print(f"::warning::링크 답글 게시 단계 거절 HTTP {e.code} {err_code(body)} — 같은 컨테이너로 10초 뒤 다시({i + 1}/2)"); time.sleep(10)


def err_code(body):
    """오류 본문에서 번호와 짧은 설명만(주석은 공개라 원문을 다 남기지 않는다)."""
    try:
        e = json.loads(body).get("error", {}); return f"code={e.get('code')} sub={e.get('error_subcode')} {str(e.get('error_user_title') or e.get('message') or '')[:80]}"
    except ValueError:
        return "본문 없음"


def ready(cid, first=20, step=5, tries=8):
    """컨테이너가 FINISHED 가 될 때까지(처음 20초, 그 뒤 5초마다, 길어야 1분). 상태를 못 읽으면 그대로 진행."""
    time.sleep(first); st = ""
    for i in range(tries):
        try:
            st = call("GET", cid, {"fields": "status"}).get("status", "")
        except urllib.error.HTTPError as e:
            st = f"HTTP {e.code}"; break
        if st != "IN_PROGRESS":
            break
        time.sleep(step)
    print(f"::notice::링크 답글 준비 상태 {st or '없음'} · {first + i * step}초")
    return st


def url_ok(text, wait=300):
    """12-01 결말 글 링크 첨부 실패(HTTP 400 invalid link attachment, 사이트 배포 중으로 추정) → 링크가 열릴 때까지 최대 5분 기다림."""
    m = re.search(r"https?://\S+", text)
    if not m:
        return True
    end = time.time() + wait
    while True:
        try:
            req = urllib.request.Request(m.group(0), headers={"User-Agent": "facebookexternalhit/1.1"})
            with urllib.request.urlopen(req, timeout=20) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        if time.time() > end:
            print("::warning::링크가 5분 동안 열리지 않음 — 그래도 시도"); return False
        time.sleep(min(20, max(1, wait)))


def pub_retry(text, **kw):
    """링크 첨부 오류·일시 오류(400 subcode 4279047, 5xx)는 10초·30초·90초·3분 뒤 다시 시도. 그래도 안 되면 예외를 그대로 올림."""
    for i, wait in enumerate((10, 30, 90, 180, None)):
        try:
            return pub(text, **kw)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            again = e.code >= 500 or "4279047" in body or "link attachment" in body.lower() or '"is_transient":true' in body
            if not again or wait is None:
                raise urllib.error.HTTPError(e.url, e.code, body, e.hdrs, None)
            print(f"::warning::게시 일시 실패 HTTP {e.code} {err_code(body)} — {wait}초 뒤 다시({i + 1}/4)"); time.sleep(wait)


def pub_link(p, prev, image=None):
    """12-24 운영자 "이거좀 어떻게 해봐"(보리 글: 짧은 주소로도 링크 답글이 타래에서 떨어짐): 접힌 답글에는 늘 링크 미리보기 카드가 붙어 있었다
    → 대기열에 link_image(static/social/health/…)가 있으면 링크 답글을 그림 글로 올려 카드가 안 붙게 한다. 그림이 없거나 거절되면 글만."""
    if image and re.search(r"https?://", p):
        if image.startswith("static/social/health/") and (ROOT / image).exists() and url_ok("https://drkimworld.com/" + image, wait=60):
            try:
                return pub(p, reply_to=prev, image=image)
            except urllib.error.HTTPError as e:
                if e.code >= 500:  # 이미 올라갔을 수 있음 → 겹쳐 달지 않게 실패로 넘긴다(다음 실행이 이어 단다)
                    raise
                print(f"::warning::링크 답글 그림 거절 HTTP {e.code} — 글만 올림")
        else:
            print(f"::warning::링크 답글 그림이 열리지 않음 {image} — 글만 올림")
    return pub_retry(p, reply_to=prev)


def preflight(parts, tries=5, wait=60):
    """12-02 운영자 "링크 문제 올리기 전에 사전 점검해": 원글을 올리기 전에 링크가 든 글을 미리 점검한다.
    ① 주소가 열리는지(최대 5분) ② Threads 에 게시하지 않는 컨테이너만 만들어 링크 첨부가 받아들여지는지 — 실패면 1분씩 기다려 다시(최대 5번).
    그래도 안 되면 False → 원글을 올리지 않는다(타래가 중간에 끊기지 않게). 컨테이너는 게시하지 않으면 공개되지 않는다."""
    for p in [p for p in parts if re.search(r"https?://", p)]:
        if not url_ok(p):
            return False
        for i in range(tries):
            try:
                call("POST", "me/threads", {"media_type": "TEXT", "text": short_link(p)})
                break
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")[:300]
                bad_link = "4279047" in body or "link attachment" in body.lower()
                if not bad_link and e.code < 500:
                    print(f"::warning::사전 점검 중 다른 오류 HTTP {e.code} — 링크 문제는 아님, 게시 진행: {body[:120]}"); break
                print(f"::warning::사전 점검: 링크 첨부 거절(HTTP {e.code}) — {wait}초 뒤 다시({i + 1}/{tries})"); time.sleep(wait)
        else:
            print("::error::사전 점검: 링크 첨부가 계속 거절됨 — 원글을 올리지 않음"); return False
    return True


def split_link(last, whole=None):
    """12-02 운영자 "왜 링크 포스트가 한 타래로 안 엮이고 자꾸 댓글로 접혀 — 이러면 사람들이 안 읽잖아".
    chain 진단(테아닌·칼슘철마그네슘·크레아틴·오메가3 4편): 모든 글이 앞 글에 바로 이어졌고 숨김(hide_status) 없음.
    접힌 글만 링크 미리보기 카드(link_attachment)가 붙어 있었다 → 결말 본문은 링크 없이, 링크 줄(+대가성 문구)은 따로 짧은 글로."""
    lines = last.split("\n")
    li = [i for i, l in enumerate(lines) if re.search(r"https?://|쿠팡 파트너스", l)]
    if not li:
        return [last]
    body = "\n".join(l for i, l in enumerate(lines) if i not in li).strip()
    link = "\n".join(lines[i] for i in li).strip()
    summ, link = crit_link(link, (whole + "\n" + body) if whole else body)
    if body and summ and len(body) + 2 + len(summ) <= 500:
        body = body + "\n\n" + summ
    return [body, link] if body else [last]


def crit_ok(c, story):
    """12-06 크레아틴 글(본문 하루 3g·운동 없이)에 페이지 기준 '1회 양: 5g 안팎 · 연구 조건: 근력 운동과 함께'가 붙고,
    다이어트 글에 초록에 없는 '연구 조건: 주 3번'이 붙었다. 기준 칸은 페이지(다른 연구로 만든 것) 몫이라
    → '연구 조건' 줄은 빼고, 숫자가 든 줄은 그 숫자가 이 글 본문에 있을 때만 붙인다."""
    if c.get("k") == "연구 조건":
        return False
    if story is None:
        return True
    return all(n in story for n in re.findall(r"\d+(?:\.\d+)?", c.get("v", "")))


def dose_part(c, story):
    """12-28 독립 검토: 피칸 '480g 이상(하루 45g)'·차전자피·치아씨드·타우린 글에서 봉지 크기나 연구 범위 숫자가 본문에 없다고 용량 줄이 통째로 빠졌다
    ('용량'에는 '양' 글자도 없었다). → 숫자가 모두 본문에 있는 조각을 찾아 그 하루 양만 남긴다: 쉼표 앞 → '가운데' 뒤(권하는 양) → 괄호 밖 → 괄호 안."""
    v = c["v"].strip()
    tail = v.split("가운데", 1)[1].strip() if "가운데" in v else ""
    inner = re.search(r"\(([^()]*)\)", v)
    out = lambda x: re.sub(r"\([^()]*\)", "", x).strip()
    for p in (v.split(",")[0].strip(), tail, out(tail), out(v), inner.group(1).strip() if inner else ""):
        if p.count("(") == p.count(")") and re.search(r"\d", p) and crit_ok(dict(c, v=p), story):
            return dict(c, k="하루 양", v=p[2:].strip()) if p.startswith("하루") else dict(c, v=p)
    return None


def crit_link(link, story=None):
    """12-03 운영자 "쓰레드 마지막 링크 타래에도 마지막에 기준을 요약하고. 찾아보기 어려운 분들을 위해서 이 페이지에 해당 제품들을 모아놨다고 하 아예".
    12-03 운영자 "링크가 있는 포스트가 길어지면 접는거 같아"(오메가3 짧은 링크 글은 타래로 이어짐, 글루타치온 긴 링크 글은 댓글로 접힘):
    → (기준 요약, 짧은 링크 글). 요약은 결말 본문 끝에 붙이고, 링크 글은 한 줄 안내 + 주소(+대가성 문구)만. 맞춤 페이지가 아니면 ("", 그대로)."""
    m = re.search(r"https://health\.drkimworld\.com/p/([a-z0-9-]+)/\S*", link)
    if not m:
        return "", link
    try:
        d = json.loads((Path(__file__).resolve().parent.parent / "health/post_picks.json").read_text(encoding="utf-8")).get(m.group(1)) or {}
    except Exception:
        d = {}
    # 12-20 운영자 "마지막에 용량 스펙 정리하라고. 이게 뭐가 어려워"(보스웰리아 글에 '형태'만 붙고 '연구 양'이 빠짐):
    #   용량 줄(k에 '양')은 숫자가 다 안 맞으면 쉼표 앞(성분·용량·횟수)만 다시 보고, 글 전체(story)에 있는 숫자면 붙인다.
    crit = []
    for c in d.get("crit") or []:
        if not (c.get("k") and c.get("v")):
            continue
        if crit_ok(c, story):
            crit.append(c)
        elif re.search("양|용량", c["k"]):
            crit += [x for x in [dose_part(c, story)] if x]
    summ = ("이 글의 기준을 정리하면 이렇습니다.\n" + "\n".join(f"· {c['k']}: {c['v']}" for c in crit[:4])) if crit else ""
    extra = "\n".join(l for l in link.split("\n") if "쿠팡 파트너스" in l)
    # 12-03 운영자 "저기는 딱 저 길이로": 타래로 잘 이어졌던 오메가3 링크 글('이 글에서 말씀드린 기준에 맞는 제품만 모아 둔 곳입니다: 주소')과 같은 한 줄 길이
    # 12-14 운영자 공유 "고객은 해결책·편의성·경험에 돈을 낸다": 라벨 비교 수고를 덜어 준다는 편의성을 한 줄로(검증 반영)
    # 12-15 랜딩 전환 평가 ③: 페이지엔 ✓ 없는 제품도 있어 '기준에 맞는 제품만'은 과장 → 제품명으로 확인한 기준을 표시해 둔 곳(검증 반영)
    # 12-20 운영자 "막줄 멘트가 짧을수록 안 접히는거 같아. 핵심 메시지는 남기되 최대한 짧게"
    # 12-24 운영자 "글당 클릭이 너무 안나오는데": 링크 답글이 100번 보일 때 방문이 2~3번 → 무엇이 나오는지 이름과 개수로 적는 시험(post_picks 의 link_name 이 있는 글만, 지금 문구와 번갈아).
    #   link_name 에는 페이지에 실제로 보이는 개수까지 적는다(예 "탄력밴드 6개" — items 는 페이지에서 겹치는 회사가 빠져 수가 다를 수 있음).
    # 12-26 운영자 "마지막 글 문구도 김박사가 직접 기준을 확인한 제품 목록으로 변경" → 두 문구 번갈아 시험은 여기서 끝, 모든 글 같은 문구
    lead = "김박사가 직접 기준을 확인한 제품 목록: "
    short = lead + m.group(0) + ("\n" + extra if extra else "")
    return summ, short


def short_link(p):
    """12-24 운영자 "링크 왜 자꾸 접혀": 안내 문장은 짧은데 주소의 utm 꼬리표가 길어 링크 답글이 163~191자였다.
    → 올릴 때만 이 글 맞춤 페이지 주소를 /p/<글>/?t 로 줄인다(몰 추적 mall_track.py 가 같은 값으로 풀어 읽음). 기록(body)은 긴 주소 그대로."""
    return re.sub(r"(https://health\.drkimworld\.com/p/([a-z0-9-]+)/)\?utm_source=threads&utm_medium=reply&utm_campaign=\2(?![\w&-])", r"\1?t", p)


def find_existing(text, parts):
    """최근 내 글 중 원글이 같은 것이 있으면 (원글 id, 이미 단 이어지는 글 id 목록[순서대로])."""
    r = call("GET", "me/threads", {"fields": "id,text,timestamp", "limit": 15})
    root = next((t["id"] for t in r.get("data", []) if (t.get("text") or "").strip() == text.strip()), None)
    if not root:
        return None, []
    me = call("GET", "me", {"fields": "username"}).get("username")
    conv = call("GET", f"{root}/conversation", {"fields": "id,text,username,replied_to", "reverse": "false"}).get("data", [])
    # 12-05 운영자 "뭐야 이거. 똑바로 해": 글자 그대로 비교하면 Threads 가 바꾼 공백·줄바꿈 때문에 이미 단 2편을 못 알아보고 겹쳐 달았다
    # → 공백을 뺀 앞 40자로 비교하고, 앞 글에 바로 달린 답만 다음 조각으로 인정한다.
    def key(t):
        return re.sub(r"\s+", "", t or "")[:40]
    mine = [c for c in conv if c.get("username") == me]
    out, prev = [], root
    for p in parts:
        hit = next((c["id"] for c in mine if key(c.get("text")) == key(p) and (c.get("replied_to") or {}).get("id") in (prev, None)), None)
        if not hit:
            break
        out.append(hit); prev = hit
    return root, out


def delete(slug):
    """11-30 운영자 "지우고 다시": posted.json 에 적힌 그 글(원글·이어지는 글·첫 댓글)을 지운다. 이 계정 글만."""
    done = json.loads(P.read_text()) if P.exists() else []
    hit = [d for d in done if d.get("slug") == slug and not d.get("deleted")]
    if not hit:
        print(f"::error::{slug} 게시 기록 없음"); return 1
    for d in hit:
        for mid in [d.get("first_comment")] + list(reversed(d.get("parts", []))) + [d["root"]]:
            if mid:
                try: call("DELETE", mid, {}); time.sleep(2)
                except Exception as e: print(f"::warning::{mid} 지우기 실패 {str(e)[:80]}")
        d["deleted"] = datetime.now(timezone.utc).isoformat(timespec="minutes")
    P.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n")
    Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{P.relative_to(ROOT)}\n")
    print(f"::notice::지움 {slug}"); return 0


DAY_CAP = 12  # 12-22(KST 23시 반) 운영자 "그렇게 해"(하루 12편으로 줄여 며칠 시험) ← 12-18(KST 21시) 운영자 "하루 상한 24개로 하고 매시간 올려" ← 12-17 운영자 "독립 에이전트 불러서 진단받고 반영해" → "답인거 같은걸로 정하고 바로 반영해": 12-08 이후 하루 9번째 이후 글이 같은 날 보정 약 1.9배 약함 → 8 ← 12-14 운영자 "독립 에이전트 불러서 수익성 평가 받고 반영": 12-12 상향 뒤 글당 조회 중앙값 480~590 → 120~130(모든 성분 함께) → 12로 되돌림, 4일 뒤 review.json 으로 재평가 ← 12-12 운영자 "하루 24개로 상향" ← 12-09 운영자 "알아서 반영"(독립 수익성 평가: 글 수를 늘려도 조회가 유지되지 않음, 205편 중 81% 클릭 0) → 24 → 12, 7일 뒤 재평가
# 12-15 운영자 "독립 에이전트 불러서 트래픽 개선"(④): 대기열 글은 조회가 잘 나오는 KST 시각에만(04~10시 글이 그날 중앙값의 1.1~2.2배,
#   10~16·20~24시는 0.8~0.9배), 직전 글과 90분 넘게 띄움(24시간 22편 넘게 몰린 때 중앙값 199). (12-15 뒤로 즉시 글도 시각 밖이면 대기열로 — now_deferred)
# 12-15 운영자 "쓰레드 트래픽 개선안 제안 받아서 반영": 같은 날 중앙값 대비 보정하면 04~08시 효과 0.00, 12·15·16·21시만 약함(-0.17~-0.34),
#   위 시각+90분 간격으로는 하루 약 7편밖에 못 올림(편수가 많아도 글당 조회 줄지 않음) → 약한 네 시각만 빼고 매시, 간격 60분
# 12-15 같은 날 알고리즘 분석(12-08 이후만): KST 0~5시 +0.45, 12~17시 -0.11, 18~23시 -0.22 → 대기열은 0~11시(60분 간격이면 하루 12칸)
# 12-18(KST 21시) 운영자 "하루 상한 24개로 하고 매시간 올려" → 시각 제한 없앰(매시), 간격 50분(워커가 매시 49분에 올림)
# 12-22(KST 23시 반) 운영자 "그렇게 해": 하루 12편 시험 → KST 홀수 시만, 간격 90분(워커는 매시 부르고 짝수 시는 여기서 거름)
QUEUE_HOURS_KST = set(range(1, 24, 2))
MIN_GAP_MIN = 90  # 12-22 하루 12편 시험 ← 50, 12-18 운영자 '매시간' ← 12-17 같은 진단: 하루 8편을 KST 0~11시 안에 고르게


# 12-17(KST 22시) 운영자 "쿼터 지금 초기화하고 오늘 치 시작해": 그 한국 날짜는 이 시각(UTC)부터 하루 상한을 0부터 다시 세고,
#   그날이 끝날 때까지 게시 시각(0~11시) 제한 없이 올린다(90분 간격은 그대로). 다음 날은 평소대로.
RESET_AT = {"2026-12-17": "2026-12-17T13:00:00+00:00"}


def reset_open(now_utc):
    r = RESET_AT.get((now_utc + timedelta(hours=9)).strftime("%Y-%m-%d"))
    return bool(r) and now_utc >= datetime.fromisoformat(r)


def queue_time_ok(now_utc, done):
    """대기열 글을 지금 올려도 되나 — (되면 None, 안 되면 이유)."""
    h = (now_utc + timedelta(hours=9)).hour
    if h not in QUEUE_HOURS_KST and not reset_open(now_utc):
        return f"KST {h}시는 대기열 게시 시각 아님({sorted(QUEUE_HOURS_KST)})"
    ats = [datetime.fromisoformat(d["at"].replace("Z", "+00:00")) for d in done if d.get("at") and not d.get("deleted")]
    if ats and (now_utc - max(ats)) < timedelta(minutes=MIN_GAP_MIN):
        return f"직전 글과 {int((now_utc - max(ats)).total_seconds() // 60)}분 — {MIN_GAP_MIN}분 넘게 띄움"
    return None


def now_deferred(item, now_utc):
    """즉시 글(src=now)을 지금 시각이면 대기열로 미루나. 댓글 파생 글(src=comment)·FORCE_SLOT 은 미루지 않음."""
    return item.get("src") == "now" and (now_utc + timedelta(hours=9)).hour not in QUEUE_HOURS_KST and not os.environ.get("FORCE_SLOT") and not reset_open(now_utc)


DAY_EXTRA = {"2026-12-11": 4}  # 12-11 운영자 "쿼터 외 4개 다 올려": 그 한국 날짜만 상한 + 4편(다음 날은 다시 12)


def main():
    if not TOK:
        print("::notice::토큰 없음 — 건너뜀"); return 0
    if os.environ.get("DELETE_SLUG"):
        return delete(os.environ["DELETE_SLUG"].strip())
    # 12-01 운영자 "댓글 파생 주제는 일별 쿼터와 별개로 즉시 업로드 할것. 쓰레드에 한정": 입력 story_json 으로 받은 글은
    # 대기열을 거치지 않고 바로 올린다(사이트 push·점검 20분 없이). 형식·말투·링크 검사는 정시 글과 똑같이. 기록은 posted.json(src=comment).
    # 12-02 운영자 "쓰레드는 2시간에 한번씩 새 글 … 댓글 소재 나오면 바로 … 최대 하루 24개": 정시 글 + 댓글 파생 글을 합쳐 KST 하루 24편까지
    done0 = json.loads(P.read_text()) if P.exists() else []
    kst_today = (datetime.now(timezone.utc) + timedelta(hours=9)).strftime("%Y-%m-%d")
    # 12-11: 같은 글(slug)이 기록에 두 번 남아도(원글 이미 있음 → 이어지는 글만 단 경우) 한 편으로 센다
    n_today = len({d.get("slug") for d in done0 if d.get("at") and (datetime.fromisoformat(d["at"].replace("Z", "+00:00")) + timedelta(hours=9)).strftime("%Y-%m-%d") == kst_today and not d.get("deleted") and d["at"] >= RESET_AT.get(kst_today, "")})
    cap = DAY_CAP + DAY_EXTRA.get(kst_today, 0)
    if n_today >= cap:
        print(f"::notice::오늘(KST) 이미 {n_today}편 — 하루 상한 {cap}편, 건너뜀"); return 0
    direct = os.environ.get("STORY_JSON", "").strip()
    # (12-09 짝수 시 제한은 12-12 폐지) 즉시 게시(STORY_JSON)는 간격 상관없음, 시각은 now_deferred.
    # 12-12 운영자 "하루 24개로 상향": 짝수 시 제한 없앰 — 대기열 글도 매시 49분(워커 THREADS_SLOTS_KST 24칸)
    if direct:
        try:
            q = [dict({"src": "now"}, **json.loads(direct))]  # 댓글 후속은 story_json 에 src="comment"(hw_threads_story now 가 넣음)
        except Exception:
            print("::error::story_json 이 JSON 이 아님"); return 1
        if not re.fullmatch(r"[a-z0-9-]{3,60}", q[0].get("slug", "")):
            print("::error::story_json 에 slug(영문 소문자·숫자·-) 필요"); return 1
        # 12-15 운영자 "트래픽 개선안 독립 에이전트 반영": 같은 날 비교 KST 0~11시 글 +0.49(1.6배, n=105 대 95)인데
        #   시각 제한이 대기열 글에만 걸려 12-14~15 즉시 글 23편 중 15편이 오후·밤에 올라감 → 즉시 글(src=now)도 시각 밖이면 대기열 맨 앞에 넣는다.
        #   댓글 파생 글(src=comment)은 운영자 지시대로 바로 올린다.
        h = (datetime.now(timezone.utc) + timedelta(hours=9)).hour
        if now_deferred(q[0], datetime.now(timezone.utc)):
            qq = json.loads(Q.read_text()) if Q.exists() else []
            if not any(i.get("slug") == q[0]["slug"] for i in qq):
                qq.insert(0, dict(q[0], src="deferred"))
                Q.write_text(json.dumps(qq, ensure_ascii=False, indent=1) + "\n")
                Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{Q.relative_to(ROOT)}\n")
            print(f"::notice::{q[0]['slug']} 즉시 글이지만 KST {h}시 — 게시 시각({min(QUEUE_HOURS_KST)}~{max(QUEUE_HOURS_KST)}시)에 올리게 대기열 맨 앞에 넣음"); return 0
    else:
        q = json.loads(Q.read_text()) if Q.exists() else []
        why = queue_time_ok(datetime.now(timezone.utc), done0) if q and not os.environ.get("FORCE_SLOT") else None
        if why:
            print(f"::notice::대기열 글 건너뜀 — {why}"); return 0
    if not q:
        print("::notice::대기열 비어 있음"); return 0

    def qwrite(items):  # 즉시 글은 대기열 파일을 건드리지 않는다
        if not direct:
            Q.write_text(json.dumps(items, ensure_ascii=False, indent=1) + "\n")
    x = q[0]
    parts = [p.strip() for p in (x.get("reply") or "").split("\n===\n") if p.strip()]
    if re.search(r"https?://", x["text"]) or any(re.search(r"https?://", p) for p in parts[:-1]) or \
       any(not LINK_OK.match(u) for u in re.findall(r"https?://\S+", parts[-1] if parts else "")) or len(x["text"]) > 500 or any(len(p) > 500 for p in parts) or \
       len(x["text"]) > (170 if len(x["text"].splitlines()) == 3 else 110) or len(x["text"].splitlines()) > 3 or len(parts) > (4 if x.get("kind") == "story" else 2) or (x.get("kind") == "story" and (len(parts) not in (3, 4) or not re.search(r"https?://", parts[-1]))) or SIG in x["text"]:
        # 12-23 운영자 "흥행 채널 성공공식 배워 반영": 원글 셋째 줄(원글만 읽어도 얻는 정보 하나) 시험 — 3줄이면 170자까지, 2줄은 110자 그대로
        # 12-20 운영자 "2번 타래는 tmi인거 같아 그냥 3번으로 가도 될듯": 고민형 story 는 이어지는 글 3개(원리·역할 → 연구 → 한계·기준·링크)도 허용
        # 11-30 운영자 "각 타래가 각 파트가 되도록": story 는 원글(발단)+이어지는 글 4개(전개·위기·절정·결말), 결말 끝에 링크 필수
        # 11-30 Threads 25개 점검(제미나이): 3줄·100자 이하 원글 중앙값 136뷰 vs 그보다 긴 글 38뷰, 4~6단 자기 답글은 몰 링크 전 이탈 → 원글 110자·3줄, 답글 2개까지
        print(f"::error::{x.get('slug')} 형식 위반 — 대기열 맨 뒤로"); q.append(q.pop(0)); qwrite(q); return 1
    sys.path.insert(0, str(ROOT / "scripts")); from tone_ko import bad_tone, ai_style  # 12-01 운영자 "반말 꺼드럭은 모든 채널에서 금지"
    if ai_style(x["text"] + "\n" + "\n".join(parts)):  # 12-02 운영자 "AI어체 제거 더 신경써"
        print(f"::error::{x.get('slug')} AI어체 {ai_style(x['text'] + chr(10) + chr(10).join(parts))[:3]} — 대기열 맨 뒤로"); q.append(q.pop(0)); qwrite(q); Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text("" if direct else f"{Q.relative_to(ROOT)}\n"); return 1
    if bad_tone(x["text"] + "\n" + "\n".join(parts)):
        print(f"::error::{x.get('slug')} 반말·~다체 {bad_tone(x['text'] + chr(10) + chr(10).join(parts))[:2]} — 대기열 맨 뒤로"); q.append(q.pop(0)); qwrite(q); Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text("" if direct else f"{Q.relative_to(ROOT)}\n"); return 1
    link_alt = None
    if x.get("kind") == "story":
        parts = parts[:-1] + split_link(parts[-1], x["text"] + "\n" + "\n".join(parts[:-1]))
        # 12-15~12-17 '링크 있음/없음 번갈아' 시험은 12-18(KST 09시) 운영자 "링크?" → "이런 일 없게 해"로 폐기.
        #   이야기 글은 반드시 마지막 글에 이 글 전용 제품 모음(/p/<slug>/) 링크가 있어야 올린다. 없으면 올리지 않고 대기열 맨 뒤로.
        if not re.search(r"https://health\.drkimworld\.com/p/", parts[-1] if parts else ""):
            print(f"::error::{x.get('slug')} 마지막 글에 제품 모음 링크 없음 — 올리지 않음(12-18 운영자 '이런 일 없게 해')")
            if not direct:
                q.append(q.pop(0)); qwrite(q); Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{Q.relative_to(ROOT)}\n")
            return 1
        link_alt = "link"
    # 11-29 외부 분석: 첫 글 끝 서명이 '글이 끝났다'는 인상을 줘 타래를 안 펼침 → 서명 붙이지 않음(자기소개는 마지막 글에)
    text = x["text"]
    img = x.get("image")
    if img and not (img.startswith("static/social/health/") and (ROOT / img).exists()):
        print(f"::warning::{x.get('slug')} 그림 없음 {img} — 글만"); img = None
    # 11-30: 이어지는 글 4개로 늘린 뒤 중간 실패(원글만 올라가고 기록 없음)가 나옴 → 같은 원글이 이미 있으면 이어서 단다, 실패하면 이유를 주석으로
    try:
        root, done_parts = find_existing(text, parts)
        if not root and not preflight(parts):
            if not direct:
                q.append(q.pop(0)); qwrite(q); Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(f"{Q.relative_to(ROOT)}\n")
            print(f"::error::{x.get('slug')} 링크 사전 점검 실패 — 이번 칸은 건너뜀" + ("" if direct else "(대기열 맨 뒤로)")); return 1
        if root:
            print(f"::warning::{x.get('slug')} 원글이 이미 있음({root}) — 빠진 이어지는 글 {len(parts) - len(done_parts)}개만 단다")
        else:
            root = pub(text, image=img, topic=re.sub(r"[^0-9A-Za-z가-힣]", "", x.get("topic", ""))[:50] or None)
            done_parts = []
        prev = done_parts[-1] if done_parts else root; ids = [root] + done_parts
        for p in parts[len(done_parts):]:
            # 12-02: 짧은 간격 연속 자동 답글은 스팸 탐지에 걸리기 쉬움 → 본문 사이 12~20초, 링크 글은 40~70초 뒤
            # 12-24: 링크 답글이 떨어지는 까닭은 간격이 아니라 거절 뒤 재시도(위 pub 참고). 링크 답글은 pub 안에서 20초 넘게 준비를 기다린다.
            time.sleep(random.uniform(12, 20)); p = short_link(p); url_ok(p, wait=10); prev = pub_link(p, prev, x.get("link_image")); ids.append(prev)
    except urllib.error.HTTPError as e:
        body = (e.msg if isinstance(e.msg, str) and e.msg.startswith("{") else e.read().decode("utf-8", "replace"))[:300]
        print(f"::error::{x.get('slug')} 게시 중 실패 HTTP {e.code}: {body}"); return 1
    fc = None
    fct = x.get("first_comment") or ""
    us = re.findall(r"https?://\S+", fct)
    # 12-14 링크 A/B(ops hw_threads_story link_ab, KST 홀수 날 'r1'): 원글 아래 따로 단 답글에 이 글 맞춤 페이지 링크 하나.
    #   이야기 타래(parts)는 건드리지 않는다(12-02 링크 카드 붙은 글이 접혀 타래가 끊김). 다른 주소·여러 주소면 첫 댓글을 뺀다.
    if us and (len(us) > 1 or not re.match(r"https://health\.drkimworld\.com/p/" + re.escape(x.get("slug", "")) + r"/", us[0])):
        print(f"::warning::{x.get('slug')} 첫 댓글 링크가 이 글 맞춤 페이지가 아님 — 첫 댓글 생략"); fct = ""
    if fct:
        try:
            if us:
                time.sleep(random.uniform(40, 70)); url_ok(fct); fc = pub_retry(fct, reply_to=root)
            else:
                time.sleep(4); fc = pub(fct, reply_to=root)
        except urllib.error.HTTPError as e:
            print(f"::warning::{x.get('slug')} 첫 댓글 실패 HTTP {e.code} — 타래는 그대로 기록"); fc = None
    done = json.loads(P.read_text()) if P.exists() else []
    try:  # 12-02 글 맞춤 페이지 'Threads 원글 보기' 링크용
        plink = call("GET", root, {"fields": "permalink"}).get("permalink")
    except Exception:
        plink = None
    done.append({"slug": x.get("slug"), "src": x.get("src", "queue"), "hook": x["text"].split("\n")[0][:60], "root": root, "permalink": plink, "parts": ids[1:], "first_comment": fc,
                 **({"link_ab": x["link_ab"]} if x.get("link_ab") else {}),
                 **({"link_alt": link_alt} if link_alt else {}), **({"topic": x["topic"]} if x.get("topic") else {}),  # 12-15 알고리즘 분석: 보낸 주제 태그를 기록
                 "body": [text] + parts,  # 12-05 운영자 "쓰레드 랜딩 페이지가 개별 포스트처럼 검색엔진에서 노출되도록": 글 맞춤 페이지에 글 전문을 싣는다
                 "at": datetime.now(timezone.utc).isoformat(timespec="minutes")})
    P.write_text(json.dumps(done, ensure_ascii=False, indent=1) + "\n")
    qwrite(q[1:])
    Path(os.environ.get("CHANGED_FILE", "/tmp/changed.txt")).write_text(("" if direct else f"{Q.relative_to(ROOT)}\n") + f"{P.relative_to(ROOT)}\n")
    print(f"::notice::게시 {x.get('slug')} root={root} · 남은 대기 {len(q) - 1}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
