// API 검사: node worker/test/test_worker.mjs
// Cloudflare D1과 같은 모양(prepare/bind/first/all/run/batch)을 node 내장 SQLite로 흉내 내어 실제 코드를 돌린다.
import { DatabaseSync } from "node:sqlite";
import { readFileSync } from "node:fs";
import worker, { needsHold, threadsSlot, slotJobs } from "../src/index.js";

const sqlite = new DatabaseSync(":memory:");
import { readdirSync } from "node:fs";
for (const f of readdirSync(new URL("../migrations/", import.meta.url)).filter((x) => x.endsWith(".sql")).sort())
  sqlite.exec(readFileSync(new URL("../migrations/" + f, import.meta.url), "utf8"));
// 사이트 배포가 넣는 업데이트 요청 기준 시각 흉내(0029): RGTI는 이틀 전 리포트, MSTR은 닷새 뒤 공개 예약
sqlite.prepare("INSERT INTO req_open (ticker, opens) VALUES (?, ?), (?, ?)").run("RGTI", Date.now() - 2 * 864e5, "MSTR", Date.now() + 5 * 864e5);
function stmt(sql, args = []) {
  return {
    bind: (...a) => stmt(sql, a),
    first: async () => sqlite.prepare(sql).get(...args) ?? null,
    all: async () => ({ results: sqlite.prepare(sql).all(...args) }),
    run: async () => {
      const r = sqlite.prepare(sql).run(...args);
      return { meta: { changes: Number(r.changes), last_row_id: Number(r.lastInsertRowid) } };
    },
  };
}
const DB = { prepare: (sql) => stmt(sql), batch: async (list) => Promise.all(list.map((s) => s.run())) };
const env = { DB, SALT: "test-salt", ADMIN_TOKEN: "adm", GOOGLE_CLIENT_ID: "gid", GOOGLE_CLIENT_SECRET: "gsec", KAKAO_REST_KEY: "kkey", NAVER_CLIENT_ID: "nid", NAVER_CLIENT_SECRET: "nsec", NAVER_LIVE: "1" };
// 구글·카카오 서버 흉내
const b64u = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");
const PUSHED = [];
const ASKED = { report: 0, calls: [] };
globalThis.fetch = async (u, opt = {}) => {
  u = String(u);
  if (u.startsWith("https://oauth2.googleapis.com/token")) {
    const code = new URLSearchParams(String(opt.body)).get("code");
    if (code === "bad") return new Response(JSON.stringify({ error: "invalid_grant" }));
    const aud = code === "wrongaud" ? "other" : "gid";
    return new Response(JSON.stringify({ id_token: "h." + b64u({ iss: "https://accounts.google.com", aud, sub: "g-" + code }) + ".s" }));
  }
  if (u.startsWith("https://kauth.kakao.com/oauth/token")) return new Response(JSON.stringify({ access_token: "at-" + new URLSearchParams(String(opt.body)).get("code") }));
  if (u.startsWith("https://kapi.kakao.com/v2/user/me")) return new Response(JSON.stringify({ id: 4242 }));
  if (u.startsWith("https://nid.naver.com/oauth2.0/token")) return new Response(JSON.stringify({ access_token: "nat-" + new URLSearchParams(String(opt.body)).get("code") }));
  if (u.startsWith("https://openapi.naver.com/v1/nid/me")) return new Response(JSON.stringify({ resultcode: "00", message: "success", response: { id: "nv-" + String((opt.headers || {}).Authorization || "").slice(-5), nickname: "네이버별명!" } }));
  if (u.startsWith("https://fcm.googleapis.com/") || u.startsWith("https://web.push.apple.com/")) { // 푸시 서비스 흉내: 받은 요청을 모은다
    PUSHED.push({ u, headers: opt.headers, body: new Uint8Array(opt.body) });
    return new Response("", { status: u.includes("/gone") ? 410 : 201 });
  }
  if (u.startsWith("https://drkimworld.com/r/")) { // 사이트가 내보낸 리포트 원문 흉내
    ASKED.report++;
    return u.endsWith("/askt-2026-11.md") ? new Response("# 시험 리포트\n\n## 1부\n\n현금은 12억 달러입니다(2026-11-01 기준).\n") : new Response("not found", { status: 404 });
  }
  if (u === "https://api.anthropic.com/v1/messages") { // 메시지 API 흉내: 받은 요청을 모으고 질문에 따라 답한다
    const b = JSON.parse(opt.body); ASKED.calls.push({ headers: opt.headers, body: b });
    const q = b.messages[0].content;
    if (q.includes("크레딧")) return new Response(JSON.stringify({ type: "error", error: { type: "invalid_request_error", message: "Your credit balance is too low to access the Anthropic API." } }), { status: 400 });
    if (q.includes("고장")) return new Response(JSON.stringify({ type: "error", error: { type: "overloaded_error" } }), { status: 529 });
    const text = q.includes("인공지능") ? "저는 AI라서 잘 모릅니다." : "1부에 따르면 현금은 12억 달러입니다(2026-11-01 기준).";
    return new Response(JSON.stringify({ content: [{ type: "thinking", thinking: "" }, { type: "text", text }], stop_reason: "end_turn",
      usage: { input_tokens: 100, output_tokens: 200, cache_creation_input_tokens: 40000, cache_read_input_tokens: 0 } }));
  }
  throw new Error("unexpected fetch " + u);
};

let fails = 0;
const check = (cond, msg) => { console.log((cond ? "  ok  " : "  FAIL ") + msg); if (!cond) fails++; };
// 기기 번호(d=)는 따로 주지 않으면 IP마다 다른 기기로 본다(기존 검사가 "IP = 사람"으로 짜여 있어서)
const devOf = (ip) => ("dev" + ip.replace(/\./g, "_") + "_".repeat(30)).slice(0, 30);
async function call(method, path, { body, ip = "1.1.1.1", dev, auth, cookie, origin = "https://drkimworld.com", ua = "Mozilla/5.0 (Linux; Android 14) Chrome/129.0 Mobile Safari/537.36", cf } = {}) {
  const headers = { "CF-Connecting-IP": ip, Origin: origin, "Content-Type": "application/json" };
  if (ua) headers["User-Agent"] = ua;
  if (auth) headers.Authorization = auth;
  if (cookie) headers.Cookie = cookie;
  const d = dev === null ? "" : (dev || devOf(ip));
  const u = "https://api.drkimworld.com" + path + (d ? (path.includes("?") ? "&" : "?") + "d=" + d : "");
  const rq = new Request(u, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (cf) Object.defineProperty(rq, "cf", { value: cf });
  const res = await worker.fetch(rq, env);
  return { status: res.status, data: await res.json().catch(() => null), headers: res.headers };
}
// 소셜 로그인: 시작 → (구글·카카오 화면) → 돌아오기. 쿠키를 돌려준다
async function login(prov, code, ip = "80.0.0.1", ret = "/t/xndu/#board") {
  const st = await call("GET", `/v1/auth/${prov}/start?return=${encodeURIComponent(ret)}`, { ip, dev: null });
  const state = new URL(st.headers.get("Location")).searchParams.get("state");
  const cb = await call("GET", `/v1/auth/${prov}/callback?code=${code}&state=${state}`, { ip, dev: null });
  const sc = cb.headers.get("Set-Cookie") || "";
  return { cookie: (sc.match(/kw_s=[0-9a-f]{64}/) || [""])[0], location: cb.headers.get("Location"), start: st.headers.get("Location") };
}

console.log("조회수");
let r = await call("POST", "/v1/view", { body: { slug: "rgti-2026-10" } });
check(r.data.views === 1, "첫 조회 1");
r = await call("POST", "/v1/view", { body: { slug: "rgti-2026-10" } });
check(r.data.views === 1, "같은 사람 같은 날 다시 보면 그대로");
r = await call("POST", "/v1/view", { body: { slug: "rgti-2026-10" }, ip: "2.2.2.2" });
check(r.data.views === 2, "다른 사람이면 2");
await call("POST", "/v1/view", { body: { slug: "soun-2026-10" }, ip: "3.3.3.3" });
r = await call("POST", "/v1/view", { body: { slug: "../etc" } });
check(r.status === 400, "이상한 주소는 거절");
r = await call("GET", "/v1/popular?days=7&limit=5");
check(r.data.items[0].slug === "rgti-2026-10" && r.data.items[0].n === 2 && r.data.items.length === 2, "7일 인기 순서");
check(r.headers.get("Access-Control-Allow-Origin") === "https://drkimworld.com", "사이트 주소에서만 읽기 허용(CORS)");
r = await call("GET", "/v1/stats?slugs=rgti-2026-10,soun-2026-10,none-2026-01");
check(r.data.stats["rgti-2026-10"].views === 2 && r.data.stats["none-2026-01"].views === 0, "여러 글 조회수 한 번에");
const ipRow = (await DB.prepare("SELECT * FROM view_seen").all()).results.map((x) => JSON.stringify(x)).join();
check(!ipRow.includes("1.1.1.1"), "IP 원문은 저장하지 않음");

console.log("댓글");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", nick: "개미1", body: "정부 지분 얘기 흥미롭네요", t: 8000 } });
check(r.data.ok && r.data.status === "ok", "일반 댓글 바로 게시");
const c1 = r.data.id;
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", nick: "홍보", body: "무료 종목 추천 카톡 문의주세요 010-1234-5678", t: 8000 }, ip: "4.4.4.4" });
check(r.data.status === "held" && /확인 뒤/.test(r.data.message), "연락처·추천 문구는 자동 보류");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "링크 https://x.example 확인", t: 8000 }, ip: "5.5.5.5" });
check(r.data.status === "held", "링크는 자동 보류");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "봇", website: "spam", t: 9000 }, ip: "6.6.6.6" });
const bot = (await DB.prepare("SELECT COUNT(*) AS n FROM comments WHERE ih IN (SELECT ih FROM comments) AND body = '봇'").first()).n;
check(bot === 0, "숨은 칸을 채운 로봇 글은 저장 안 함");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "너무 빠름", t: 500 }, ip: "7.7.7.7" });
check(r.status === 429, "쓰기 시작 3초 안에 보내면 거절");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", nick: "운영자", body: "운영자 사칭 시험", t: 8000 }, ip: "8.8.8.8" });
let list = await call("GET", "/v1/comments?slug=b-rgti", { ip: "8.8.8.8" });
check(list.data.comments.some((c) => c.nick.startsWith("익명#") && c.body.includes("사칭")), "운영자·김박사 닉네임은 익명으로 바뀜");
check(list.data.comments.every((c) => !("ih" in c)), "해시값은 화면에 보내지 않음");
await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "두 번째", t: 8000 }, ip: "9.9.9.9" });
await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "세 번째", t: 8000 }, ip: "9.9.9.9" });
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "네 번째", t: 8000 }, ip: "9.9.9.9" });
check(r.status === 429, "1분에 2개 넘으면 잠시 막음");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "<script>alert(1)</script> 그대로 글자로", t: 8000 }, ip: "10.0.0.1" });
list = await call("GET", "/v1/comments?slug=b-rgti");
check(list.data.comments.length === 5 && !list.data.comments.some((c) => /010|https/.test(c.body)), "보류 글은 목록에 안 나옴(게시 5, 보류 2)");

console.log("좋아요·인기 댓글");
for (const ip of ["11.0.0.1", "11.0.0.2", "11.0.0.3"]) await call("POST", `/v1/comments/${c1}/like`, { ip });
r = await call("POST", `/v1/comments/${c1}/like`, { ip: "11.0.0.3" });
check(r.data.likes === 2 && r.data.liked === false, "같은 사람이 다시 누르면 취소");
r = await call("POST", `/v1/comments/${c1}/like`, { ip: "11.0.0.3" });
check(r.data.likes === 3 && r.data.liked === true, "다시 누르면 좋아요");
r = await call("POST", `/v1/comments/${c1}/like`, { ip: "1.1.1.1" });
check(r.status === 400, "내 댓글에는 좋아요 불가");
list = await call("GET", "/v1/comments?slug=b-rgti&sort=top", { ip: "11.0.0.1" });
check(list.data.best.length === 1 && list.data.best[0].id === c1, "좋아요 3개 이상이면 베스트 댓글");
check(list.data.comments[0].id === c1, "인기순 정렬");
check(list.data.liked.includes(c1), "내가 누른 좋아요 표시");

console.log("신고·삭제·관리");
const victim = list.data.comments.find((c) => c.body.includes("두 번째")).id;
for (const ip of ["12.0.0.1", "12.0.0.2"]) await call("POST", `/v1/comments/${victim}/report`, { ip });
await call("POST", `/v1/comments/${victim}/report`, { ip: "12.0.0.2" });
list = await call("GET", "/v1/comments?slug=b-rgti");
check(list.data.comments.some((c) => c.id === victim), "같은 사람 중복 신고는 한 번만(2건이면 유지)");
await call("POST", `/v1/comments/${victim}/report`, { ip: "12.0.0.3" });
list = await call("GET", "/v1/comments?slug=b-rgti");
check(!list.data.comments.some((c) => c.id === victim), "신고 3건이면 숨김");
r = await call("POST", `/v1/comments/${c1}/delete`, { ip: "9.9.9.9" });
check(r.data.ok === false, "남의 댓글은 삭제 불가");
r = await call("GET", "/v1/admin/queue");
check(r.status === 401, "관리 기능은 토큰 없으면 거절");
r = await call("GET", "/v1/admin/queue", { auth: "Bearer adm" });
check(r.data.items.length === 3, "관리 대기열: 보류 2 + 숨김 1");
r = await call("POST", `/v1/admin/comments/${victim}`, { auth: "Bearer adm", body: { status: "ok" } });
list = await call("GET", "/v1/comments?slug=b-rgti");
check(r.data.ok && list.data.comments.some((c) => c.id === victim), "관리자가 다시 게시");
r = await call("POST", `/v1/comments/${c1}/delete`, { ip: "1.1.1.1" });
list = await call("GET", "/v1/comments?slug=b-rgti");
check(r.data.ok && !list.data.comments.some((c) => c.id === c1), "내 댓글은 내가 삭제");

console.log("홈 화면용");
r = await call("GET", "/v1/comments/recent?limit=3");
check(r.data.items.length === 3 && r.data.items.every((c) => !("ih" in c) && c.slug && !/010|https/.test(c.body)), "최근 댓글 3개(보류·숨김 제외, 해시 없음)");
check(r.data.items[0].created >= r.data.items[1].created, "최근 댓글은 새 글 먼저");
r = await call("GET", "/v1/popular?days=1&limit=50");
check(r.data.items[0].today === 2 && r.data.days === 1, "오늘 조회수(today) 함께 보냄");

console.log("리포트 좋아요·답글·피드 숫자");
r = await call("POST", "/v1/like", { body: { slug: "rgti-2026-10" }, ip: "30.0.0.1" });
check(r.data.likes === 1 && r.data.liked === true, "리포트 좋아요");
await call("POST", "/v1/like", { body: { slug: "rgti-2026-10" }, ip: "30.0.0.2" });
r = await call("POST", "/v1/like", { body: { slug: "rgti-2026-10" }, ip: "30.0.0.1" });
check(r.data.likes === 1 && r.data.liked === false, "다시 누르면 취소");
list = await call("GET", "/v1/comments?slug=b-rgti");
const root = list.data.comments.find((c) => !c.parent).id;
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "답글입니다", parent: root, t: 8000 }, ip: "31.0.0.1" });
check(r.data.ok, "답글 등록");
const reply = r.data.id;
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "답글의 답글", parent: reply, t: 8000 }, ip: "31.0.0.2" });
list = await call("GET", "/v1/comments?slug=b-rgti");
check(list.data.comments.filter((c) => c.parent === root).length === 1 && list.data.comments.some((c) => c.parent === reply), "답글의 답글은 그 답글 아래로(쓰레드)");
r = await call("POST", "/v1/comments", { body: { slug: "b-soun", body: "다른 글 답글", parent: root, t: 8000 }, ip: "31.0.0.3" });
check(r.status === 400, "다른 글의 댓글에는 답글 불가");
// 커뮤니티 하나: 리포트에 바로 다는 댓글은 없고, 리포트를 공유(문장 없이)·인용한 커뮤니티 글이 '이 리포트 이야기'
r = await call("POST", "/v1/comments", { body: { slug: "rgti-2026-10", body: "리포트에 바로 다는 댓글", t: 8000 }, ip: "32.0.0.1" });
check(r.status === 400 && r.data.error === "community", "리포트 주소로는 글을 못 씀(커뮤니티 글로)");
r = await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "이 리포트 정리 좋네요", quote: { kind: "r", ref: "rgti-2026-10", text: "" }, t: 8000 }, ip: "32.0.0.2" });
check(r.data.ok && r.data.status === "ok", "리포트 공유 글(인용 문장 없이)");
const shareId = r.data.id;
await call("POST", `/v1/comments/${shareId}/like`, { ip: "32.0.0.3" });
r = await call("POST", "/v1/comments", { body: { slug: "b-talk", body: "핵심은 여기", quote: { kind: "r", ref: "rgti-2026-10", text: "정부 지분 참여 가능성" }, t: 8000 }, ip: "32.0.0.4" });
check(r.data.ok, "리포트 인용 글(종목 없이 올려도 됨)");
await call("POST", "/v1/comments", { body: { slug: "b-rgti", body: "공유 글에 단 답글", parent: shareId, t: 8000 }, ip: "32.0.0.5" });
r = await call("POST", "/v1/comments", { body: { slug: "b-talk", body: "빈 인용", quote: { kind: "p", ref: shareId, text: "" }, t: 8000 }, ip: "32.0.0.6" });
check(r.status === 400, "남의 글 인용은 문장이 있어야 함");
r = await call("GET", "/v1/feed?about=rgti-2026-10");
check(r.data.items.length === 2 && r.data.items.every((x) => x.quote && x.quote.ref === "rgti-2026-10") && r.data.items.some((x) => x.quote.text === ""), "리포트 이야기 목록 = 그 리포트를 공유·인용한 글(답글 제외)");
r = await call("GET", "/v1/feed?board=b-rgti");
check(r.data.items.length >= 2 && r.data.items.every((x) => x.slug === "b-rgti"), "종목 커뮤니티 목록");
r = await call("GET", "/v1/stats?slugs=rgti-2026-10,soun-2026-10", { ip: "30.0.0.2" });
const st = r.data.stats["rgti-2026-10"];
check(st.likes === 1 && st.liked === true && st.comments === 2 && st.top && st.top.id === shareId, "리포트 숫자: 좋아요·내 좋아요·이야기 글 수·대표 글(좋아요 많은 것)");
check(r.data.stats["soun-2026-10"].top === null && r.headers.get("Cache-Control") === "no-store", "댓글 없으면 대표 댓글 없음, 개인별 값이라 캐시 안 함");

console.log("통신사 공용 IP(여러 사람이 같은 IP)");
r = await call("POST", "/v1/comments", { body: { slug: "b-cgnat", body: "A가 쓴 댓글", t: 8000 }, ip: "50.0.0.1", dev: "deviceA_aaaaaaaaaaaaaaaaaaaa" });
const ca = r.data.id;
list = await call("GET", "/v1/comments?slug=b-cgnat", { ip: "50.0.0.1", dev: "deviceB_bbbbbbbbbbbbbbbbbbbb" });
check(list.data.comments[0].mine === false, "같은 IP의 다른 사람에게는 '내 댓글'로 안 보임");
r = await call("POST", `/v1/comments/${ca}/delete`, { ip: "50.0.0.1", dev: "deviceB_bbbbbbbbbbbbbbbbbbbb" });
check(r.data.ok === false, "같은 IP의 다른 사람은 삭제 불가");
r = await call("POST", `/v1/comments/${ca}/like`, { ip: "50.0.0.1", dev: "deviceB_bbbbbbbbbbbbbbbbbbbb" });
check(r.data.likes === 1, "같은 IP의 다른 사람도 좋아요 가능");
r = await call("POST", "/v1/comments", { body: { slug: "b-cgnat", body: "B도 씀", t: 8000 }, ip: "50.0.0.1", dev: "deviceB_bbbbbbbbbbbbbbbbbbbb" });
check(r.data.ok, "같은 IP의 다른 사람도 댓글 가능(1분 2개는 기기 기준)");
list = await call("GET", "/v1/comments?slug=b-cgnat", { ip: "50.0.0.1", dev: "deviceA_aaaaaaaaaaaaaaaaaaaa" });
check(list.data.comments.find((c) => c.id === ca).mine === true, "쓴 사람에게는 '내 댓글'");
await call("POST", `/v1/comments/${ca}/report`, { ip: "60.0.0.1", dev: "rep1_xxxxxxxxxxxxxxxxxxxxxxx" });
await call("POST", `/v1/comments/${ca}/report`, { ip: "60.0.0.1", dev: "rep2_xxxxxxxxxxxxxxxxxxxxxxx" });
await call("POST", `/v1/comments/${ca}/report`, { ip: "60.0.0.1", dev: "rep3_xxxxxxxxxxxxxxxxxxxxxxx" });
list = await call("GET", "/v1/comments?slug=b-cgnat");
check(list.data.comments.some((c) => c.id === ca), "기기 번호만 바꿔 같은 IP에서 신고 3번 해도 숨겨지지 않음");
const rows = JSON.stringify((await DB.prepare("SELECT * FROM comments").all()).results) + JSON.stringify((await DB.prepare("SELECT * FROM view_seen").all()).results);
check(!rows.includes("50.0.0.1") && !rows.includes("deviceA"), "IP·기기 번호 원문은 저장 안 함");
const pep = await DB.prepare("SELECT COUNT(*) AS n FROM peppers").first();
check(pep.n === 1, "그날의 무작위 값 하나만 보관");
r = await call("GET", "/v1/admin/queue", { auth: "Bearer adx" });
check(r.status === 401, "관리 토큰이 한 글자만 달라도 거절");

console.log("소셜 로그인·계정·종토방·팔로우·알림");
let r0 = await call("GET", "/v1/me", { ip: "80.0.0.1" });
check(r0.data.user === null && r0.data.loggedIn === false && r0.data.providers.join() === "google,kakao,naver", "처음엔 로그인 안 됨, 켜진 로그인 종류");
const LA = await login("google", "alice");
check(LA.start.startsWith("https://accounts.google.com/") && LA.start.includes("scope=openid&") && !LA.start.includes("email"), "구글은 회원 번호(openid)만 요청");
check(/^kw_s=[0-9a-f]{64}$/.test(LA.cookie) && LA.location === "https://drkimworld.com/t/xndu/?login=ok#board", "로그인 뒤 쿠키를 받고 원래 자리로");
const bad = await login("google", "wrongaud");
check(!bad.cookie && bad.location.includes("login=fail"), "다른 앱의 토큰은 거절");
let r1 = await call("GET", `/v1/auth/google/callback?code=alice&state=forged`, { ip: "80.0.0.1" });
check(!r1.headers.get("Set-Cookie") && r1.headers.get("Location").includes("login=fail"), "위조한 state 거절");
r1 = await call("POST", "/v1/me", { body: { nick: "퀀텀개미" }, ip: "80.0.0.1" });
check(r1.status === 401, "로그인 없이 계정 만들기 불가");
await call("POST", "/v1/comments", { body: { slug: "b-pre", body: "로그인 전 익명 댓글", t: 8000 }, ip: "80.0.0.1", dev: "devAlice_aaaaaaaaaaaaaaaaaa" });
r1 = await call("POST", "/v1/me", { body: { nick: "운영자" }, ip: "80.0.0.1", cookie: LA.cookie, dev: "devAlice_aaaaaaaaaaaaaaaaaa" });
check(r1.status === 400, "운영자 사칭 닉네임 거절");
r1 = await call("POST", "/v1/me", { body: { nick: "퀀텀개미", bio: "양자컴퓨팅 공부 중" }, ip: "80.0.0.1", cookie: LA.cookie, dev: "devAlice_aaaaaaaaaaaaaaaaaa" });
check(r1.data.ok && r1.data.user.nick === "퀀텀개미", "로그인 후 닉네임 정하기");
const uA = r1.data.user.id;
r1 = await call("POST", "/v1/me", { body: { nick: "퀀텀개미" }, ip: "80.0.0.1", cookie: LA.cookie, origin: "https://evil.example" });
check(r1.status === 403, "다른 사이트에서 보낸 로그인 요청 거절");
list = await call("GET", "/v1/comments?slug=b-pre", { ip: "80.0.0.1", cookie: LA.cookie });
check(list.data.comments.some((c) => c.uid === uA && c.nick === "퀀텀개미" && c.mine), "로그인 전 이 기기의 댓글이 계정으로 이어지고 '내 글'");
sqlite.exec("DELETE FROM comments"); // 앞의 시험 글은 지운다(아래 피드 순위·새 계정 제한 시험이 깨끗한 상태에서 돌게)
const LA2 = await login("google", "alice", "80.0.0.9");
r1 = await call("GET", "/v1/me", { ip: "80.0.0.9", cookie: LA2.cookie, dev: "otherdevice_xxxxxxxxxxxxxx" });
check(r1.data.user && r1.data.user.id === uA, "다른 기기에서 같은 구글 계정으로 로그인하면 같은 계정");
const LB = await login("kakao", "bob", "80.0.0.2");
check(LB.start.startsWith("https://kauth.kakao.com/oauth/authorize?") && !LB.start.includes("scope"), "카카오는 동의 항목 없이(회원 번호만)");
env.NAVER_LIVE = "";
r1 = await call("GET", "/v1/me", { ip: "80.0.0.4" });
const r1t = await call("GET", "/v1/me?nt=1", { ip: "80.0.0.4" });
check(!r1.data.providers.includes("naver") && r1t.data.providers.includes("naver"), "네이버 검수 전: ?nt=1 화면에만 버튼");
const LN = await login("naver", "dave1", "80.0.0.4");
env.NAVER_LIVE = "1";
check(LN.start.startsWith("https://nid.naver.com/oauth2.0/authorize?") && /^kw_s=[0-9a-f]{64}$/.test(LN.cookie) && LN.location.includes("login=ok"), "네이버 로그인(회원 번호만)");
r1 = await call("POST", "/v1/me", { body: { auto: true }, ip: "80.0.0.4", cookie: LN.cookie });
check(r1.data.ok && r1.data.user.nick === "네이버별명" && r1.data.user.nickNext === 0, "네이버 별명을 첫 닉네임으로(쓸 수 없는 글자는 빼고, 바로 바꿀 수 있음)");
check(!(await env.DB.prepare("SELECT 1 AS y FROM oauth_nick").first()), "가입하면 보관한 별명은 지운다");
const LN2 = await login("naver", "erin2", "80.0.0.6");
r1 = await call("POST", "/v1/me", { body: { auto: true }, ip: "80.0.0.6", cookie: LN2.cookie });
check(r1.data.ok && r1.data.user.nick !== "네이버별명", "같은 별명이 이미 있으면 자동 닉네임");
r1 = await call("POST", "/v1/me", { body: { nick: "장투러" }, ip: "80.0.0.2", cookie: LB.cookie });
const uB = r1.data.user.id;
// 자동 가입: 닉네임·소개를 묻지 않고 지어 주며, 첫 변경은 바로 가능
const LC = await login("google", "carol", "80.0.0.3");
r1 = await call("POST", "/v1/me", { body: { auto: true, nick: "무시됨" }, ip: "80.0.0.3", cookie: LC.cookie });
check(r1.data.ok && r1.data.auto && /^[가-힣]{2,4}[가-힣]{1,3}\d{4}$/.test(r1.data.user.nick) && r1.data.user.nick.length <= 12, "자동 가입: 무작위 닉네임(형용사+동물+숫자)");
check(r1.data.user.nickNext <= Date.now(), "자동 닉네임은 바로 바꿀 수 있음");
r1 = await call("POST", "/v1/me", { body: { auto: true }, ip: "80.0.0.3", cookie: LC.cookie });
check(r1.data.ok && !r1.data.auto, "자동 가입 두 번 눌러도 계정은 하나");
r1 = await call("POST", "/v1/me", { body: { nick: "캐롤투자" }, ip: "80.0.0.3", cookie: LC.cookie });
check(r1.data.ok && r1.data.user.nick === "캐롤투자" && r1.data.user.nickNext > Date.now() + 13 * 864e5, "자동 닉네임 첫 변경 뒤에는 14일 규칙");
// 닉네임 변경: 14일에 한 번, 규칙·중복 검사, 지난 글 이름도 함께
r1 = await call("POST", "/v1/me", { body: { nick: "장기투자자" }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.status === 429 && r1.data.error === "nick_wait", "가입 직후에는 14일 동안 닉네임 변경 불가");
sqlite.exec(`UPDATE users SET created = created - 15 * 86400000 WHERE id = ${uB}`);
r1 = await call("POST", "/v1/me", { body: { nick: "퀀텀개미" }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.status === 409, "남이 쓰는 닉네임으로는 못 바꿈");
r1 = await call("POST", "/v1/me", { body: { nick: "김박사짱" }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.status === 400, "운영자 흉내 닉네임으로는 못 바꿈");
r1 = await call("POST", "/v1/me", { body: { nick: "장기투자자", bio: "소개" }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.data.ok && r1.data.user.nick === "장기투자자" && r1.data.user.nickNext > Date.now() + 13 * 864e5, "14일 지나면 바꿀 수 있고 다음 변경은 14일 뒤");
r1 = await call("POST", "/v1/me", { body: { nick: "장투러" }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.status === 429, "바꾼 뒤 14일 안에는 다시 못 바꿈");
r1 = await call("POST", "/v1/me", { body: { bio: "소개만 바꾸기" }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.data.ok && r1.data.user.bio === "소개만 바꾸기", "소개는 언제든 바꿈");
sqlite.exec(`UPDATE users SET nick = '장투러', nick_lc = '장투러' WHERE id = ${uB}`); // 이후 검사를 위해 원래대로
r1 = await call("POST", "/v1/comments", { body: { slug: "b-xndu", body: "로그인 없이 종토방 글", t: 8000 }, ip: "80.0.0.3" });
check(r1.data.ok && r1.data.status === "ok", "로그인 없이도 종토방에 익명 글");
const savedKeys = [env.GOOGLE_CLIENT_ID, env.KAKAO_REST_KEY, env.NAVER_CLIENT_ID];
env.GOOGLE_CLIENT_ID = ""; env.KAKAO_REST_KEY = ""; env.NAVER_CLIENT_ID = "";
r1 = await call("POST", "/v1/comments", { body: { slug: "b-anon", nick: "지나가던개미", body: "로그인 준비 중에는 익명 글", t: 8000 }, ip: "80.0.0.4" });
check(r1.data.ok && r1.data.status === "ok", "로그인을 아직 안 켰으면 종토방도 익명으로 씀");
[env.GOOGLE_CLIENT_ID, env.KAKAO_REST_KEY, env.NAVER_CLIENT_ID] = savedKeys;
r1 = await call("POST", "/v1/comments", { body: { slug: "b-xndu", body: "요크빌 매각 규모가 관건이네요", t: 8000 }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.ok, "계정으로 종토방 글");
const post = r1.data.id;
r1 = await call("POST", "/v1/comments", { body: { slug: "b-xndu", body: "두 번째 글", t: 8000 }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.status === 429, "새 계정은 종토방 글 10분에 한 번");
await call("POST", "/v1/comments", { body: { slug: "b-xndu", body: "동의합니다", parent: post, t: 8000 }, ip: "80.0.0.2", cookie: LB.cookie });
await call("POST", `/v1/comments/${post}/like`, { ip: "80.0.0.2", cookie: LB.cookie });
r1 = await call("POST", "/v1/follow", { body: { uid: uA }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.data.following === true && r1.data.followers === 1, "팔로우");
r1 = await call("GET", "/v1/me", { ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.unread === 3, "알림 3개: 답글·좋아요·팔로우");
await call("POST", "/v1/notifications/read", { ip: "80.0.0.1", cookie: LA.cookie });
r1 = await call("GET", "/v1/feed/following", { ip: "80.0.0.2", cookie: LB.cookie });
check(r1.data.items.length >= 1 && r1.data.items.every((x) => x.uid === uA), "팔로잉 소식");
r1 = await call("GET", `/v1/users/${uA}`, { ip: "80.0.0.2", cookie: LB.cookie });
check(r1.data.user.nick === "퀀텀개미" && r1.data.following === true && !("actor" in r1.data.user), "프로필(로그인 정보는 안 보냄)");
sqlite.exec("INSERT INTO comments (slug, nick, body, ih, did, created, status, pinned) VALUES ('b-xndu', '김박사 월드', '[공지] 종토방 규칙', 'notice', 'notice', 1, 'ok', 1)");
list = await call("GET", "/v1/comments?slug=b-xndu&sort=new");
check(list.data.comments[0].pinned === true && list.data.comments[0].nick === "김박사 월드", "공지는 맨 위");
r1 = await call("GET", "/v1/comments/recent?kind=board&limit=5");
check(r1.data.items.length >= 1 && !r1.data.items.some((x) => x.body.includes("공지")), "홈 종토방 새 글에는 공지 제외");
// 홈 피드: 종토방·라운지 원글만(답글·공지·리포트 댓글 제외), 팔로잉 탭, 더 보기, 새 글 수, 글 상세, 팔로우 추천
sqlite.exec(`UPDATE users SET created = created - 3 * 86400000 WHERE id = ${uB}`); // 새 계정 제한이 끝난 뒤로
r1 = await call("POST", "/v1/comments", { body: { slug: "b-talk", body: "라운지 첫 글입니다", t: 8000 }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.data.ok, "라운지(종목 없는 글)도 계정으로 씀");
const talk = r1.data.id;
let fd = await call("GET", "/v1/feed?tab=all", { ip: "80.0.0.7" });
check(fd.data.items.length >= 2 && fd.data.items[0].id === talk && fd.data.items.every((x) => x.slug.startsWith("b-")), "피드: 최신 원글부터, 종토방·라운지만");
check(!fd.data.items.some((x) => /공지|동의합니다/.test(x.body)), "피드에 공지·답글은 안 나옴");
const fp = fd.data.items.find((x) => x.id === post);
check(fp && fp.replies === 1 && fp.likes === 1 && fp.liked === false, "피드 글마다 답글 수·좋아요 수");
fd = await call("GET", "/v1/feed?tab=all", { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.items.find((x) => x.id === post).liked === true && fd.data.items.find((x) => x.id === talk).mine === true, "내가 누른 좋아요·내 글 표시");
fd = await call("GET", "/v1/feed?tab=all&rank=hot", { ip: "80.0.0.7" });
check(fd.data.hot === true && fd.data.items[0].id === post && fd.data.items[0].top && fd.data.items[0].top.body === "동의합니다", "추천 순위: 반응 많은 글이 위, 대표 답글 미리보기");
const hot2 = await call("GET", "/v1/feed?tab=all&rank=hot&limit=1&offset=1", { ip: "80.0.0.7" });
check(hot2.data.items.length === 1 && hot2.data.items[0].id !== post, "추천 순위 더 보기는 순번으로");
fd = await call("GET", "/v1/feed?tab=all&limit=1", { ip: "80.0.0.7" });
check(fd.data.items.length === 1 && fd.data.more === true, "한 번에 정한 개수만, 더 있으면 more");
const fd2 = await call("GET", `/v1/feed?tab=all&limit=1&before=${fd.data.items[0].created}`, { ip: "80.0.0.7" });
check(fd2.data.items.length === 1 && fd2.data.items[0].id !== fd.data.items[0].id, "더 보기는 그 앞 시각부터");
fd = await call("GET", "/v1/feed?tab=following", { ip: "80.0.0.7" });
check(fd.data.items.length === 0, "로그인 안 하면 팔로잉 탭은 비어 있음");
fd = await call("GET", "/v1/feed?tab=following", { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.items.some((x) => x.uid === uA) && fd.data.items.some((x) => x.id === talk) && fd.data.items.every((x) => x.uid === uA || x.uid === uB), "팔로잉 탭: 팔로우한 사람 + 내 글");
fd = await call("GET", "/v1/feed/new?tab=all&since=0", { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.n >= 1 && fd.data.n < 4, "새 글 수(내 글은 빼고 셈)");
fd = await call("GET", "/v1/feed/new?tab=all&since=" + (Date.now() + 1000), { ip: "80.0.0.7" });
check(fd.data.n === 0, "그 뒤 새 글 없으면 0");
const rpl = (await call("GET", `/v1/comments?slug=b-xndu&sort=new`)).data.comments.find((c) => c.body === "동의합니다");
fd = await call("GET", `/v1/post/${rpl.id}`, { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.post.id === rpl.id && fd.data.post.mine && fd.data.ancestors.length === 1 && fd.data.ancestors[0].id === post && fd.data.ancestors[0].liked, "글 상세: 답글도 하나의 글로 열림(위 글 맥락 + 내 좋아요)");
fd = await call("GET", `/v1/post/${post}`, { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.post.id === post && fd.data.ancestors.length === 0 && fd.data.replies.length === 1 && fd.data.replies[0].mine && "views" in fd.data.replies[0] && "reposts" in fd.data.replies[0], "원글 상세: 답글마다 조회·리포스트 수");
// 답글에 답글(쓰레드), 답글 리포스트, 조회수
let r2 = await call("POST", "/v1/comments", { body: { slug: "b-xndu", body: "답글에 다는 답글", parent: rpl.id, t: 8000 }, ip: "80.0.0.31" });
check(r2.data.ok, "답글에 답글");
fd = await call("GET", `/v1/post/${r2.data.id}`);
check(fd.data.ancestors.map((x) => x.id).join() === [post, rpl.id].join(), "쓰레드 맥락: 원글 → 답글 → 지금 글");
fd = await call("GET", `/v1/post/${rpl.id}`);
check(fd.data.post.replies === 1 && fd.data.replies[0].id === r2.data.id, "답글의 답글 수·목록");
r2 = await call("POST", "/v1/repost", { body: { kind: "p", ref: rpl.id }, ip: "80.0.0.1", cookie: LA.cookie });
check(r2.data.reposted === true && r2.data.count === 1, "답글도 리포스트");
r2 = await call("POST", "/v1/post-views", { body: { ids: [post, rpl.id, rpl.id, "x"] }, ip: "81.0.0.1" });
await call("POST", "/v1/post-views", { body: { ids: [post] }, ip: "81.0.0.1" });
await call("POST", "/v1/post-views", { body: { ids: [post] }, ip: "81.0.0.2" });
fd = await call("GET", `/v1/post/${post}`);
check(r2.data.counted === 2 && fd.data.post.views === 2 && fd.data.replies[0].views === 1, "조회수: 보인 글마다, 같은 사람·같은 글은 하루 한 번(답글도)");
fd = await call("GET", "/v1/feed?tab=all");
check(fd.data.items.find((x) => x.id === post).views === 2, "피드 글에도 조회수");
fd = await call("GET", `/v1/post/999999`);
check(fd.status === 404, "없는 글은 404");
// 리포스트: 리포트·남의 글, 다시 누르면 취소, 내 글 불가, 로그인 필요, 알림·프로필·팔로잉 피드
r1 = await call("POST", "/v1/repost", { body: { kind: "r", ref: "xndu-2026-10" }, ip: "80.0.0.7" });
check(r1.status === 401, "로그인 없이 리포스트 불가");
r1 = await call("POST", "/v1/repost", { body: { kind: "p", ref: talk }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.status === 400, "내 글은 리포스트 불가");
r1 = await call("POST", "/v1/repost", { body: { kind: "p", ref: talk }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.reposted === true && r1.data.count === 1, "남의 글 리포스트");
r1 = await call("POST", "/v1/repost", { body: { kind: "r", ref: "xndu-2026-10" }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.reposted === true, "리포트 리포스트");
r1 = await call("POST", "/v1/repost", { body: { kind: "r", ref: "b-xndu" }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.status === 400, "종토방 묶음 이름은 리포트로 리포스트 불가");
fd = await call("GET", "/v1/stats?slugs=xndu-2026-10", { ip: "80.0.0.1", cookie: LA.cookie });
check(fd.data.stats["xndu-2026-10"].reposts === 1 && fd.data.stats["xndu-2026-10"].reposted === true, "리포트 리포스트 수·내가 했는지");
fd = await call("GET", "/v1/feed?tab=all", { ip: "80.0.0.1", cookie: LA.cookie });
check(fd.data.items.find((x) => x.id === talk).reposts === 1 && fd.data.items.find((x) => x.id === talk).reposted === true, "피드 글에 리포스트 수·내가 했는지");
fd = await call("GET", "/v1/feed?tab=following", { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.reposts.some((x) => x.type === "report" && x.slug === "xndu-2026-10" && x.rp.uid === uA) && fd.data.reposts.some((x) => x.id === talk && x.rp.nick), "팔로잉 탭에 팔로우한 사람의 리포스트");
fd = await call("GET", `/v1/users/${uA}`, { ip: "80.0.0.7" });
check(fd.data.reposts.length === 3 && fd.data.reposts.some((x) => x.kind === "p" && x.post.id === talk), "프로필에 리포스트 목록");
fd = await call("GET", "/v1/notifications", { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.items.some((x) => x.type === "repost" && x.ref === String(talk)), "글쓴이에게 리포스트 알림");
r1 = await call("POST", "/v1/repost", { body: { kind: "r", ref: "xndu-2026-10" }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.reposted === false && r1.data.count === 0, "다시 누르면 리포스트 취소");
// 인용: 리포트·남의 글 일부를 붙여 새 글. 남의 글은 실제로 있는 문장만, 홍보 문구는 보류, 글쓴이에게 알림
r1 = await call("POST", "/v1/comments", { body: { slug: "b-xndu", body: "이 대목이 핵심 같아요", quote: { kind: "r", ref: "xndu-2026-10", text: "요크빌 매각 대금이 현금의 절반을 넘는다" }, t: 8000 }, ip: "80.0.0.21" });
check(r1.data.ok && r1.data.status === "ok", "리포트 일부 인용해 글쓰기(익명도 가능)");
const qid = r1.data.id;
fd = await call("GET", `/v1/post/${qid}`);
check(fd.data.post.quote && fd.data.post.quote.kind === "r" && fd.data.post.quote.text.includes("요크빌"), "글 상세에 인용 부분");
r1 = await call("POST", "/v1/comments", { body: { slug: "b-talk", body: "공감합니다", quote: { kind: "p", ref: talk, text: "라운지 첫 글" }, t: 8000 }, ip: "80.0.0.22" });
check(r1.data.ok, "남의 글 일부 인용");
fd = await call("GET", "/v1/notifications", { ip: "80.0.0.2", cookie: LB.cookie });
check(fd.data.items.some((x) => x.type === "quote"), "인용되면 글쓴이에게 알림");
r1 = await call("POST", "/v1/comments", { body: { slug: "b-talk", body: "지어낸 인용", quote: { kind: "p", ref: talk, text: "원글에 없는 문장입니다" }, t: 8000 }, ip: "80.0.0.23" });
check(r1.status === 400, "원글에 없는 문장은 인용 불가(조작 방지)");
r1 = await call("POST", "/v1/comments", { body: { slug: "b-talk", body: "좋은 정보", quote: { kind: "r", ref: "xndu-2026-10", text: "카톡 오픈채팅 문의 주세요" }, t: 8000 }, ip: "80.0.0.24" });
check(r1.data.status === "held", "인용 부분에 홍보 문구가 있으면 보류");
fd = await call("GET", "/v1/feed?tab=all", { ip: "80.0.0.7" });
check(fd.data.items.some((x) => x.id === qid && x.quote && x.quote.ref === "xndu-2026-10"), "피드 글에 인용 표시");
// 종목·테마 팔로우: 로그인 필요, 다시 누르면 취소, 팔로워 수, 팔로잉 피드에 그 종토방 글
r1 = await call("POST", "/v1/topics", { body: { kind: "t", key: "XNDU" }, ip: "80.0.0.7" });
check(r1.status === 401, "로그인 없이 종목 팔로우 불가");
r1 = await call("POST", "/v1/topics", { body: { kind: "t", key: "x'; drop" }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.status === 400, "이상한 종목 이름 거절");
r1 = await call("POST", "/v1/topics", { body: { kind: "th", key: "quantum" }, ip: "80.0.0.1", cookie: LA.cookie });
r1 = await call("POST", "/v1/topics", { body: { kind: "t", key: "ANON" }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.following === true && r1.data.followers === 1, "종목 팔로우");
fd = await call("GET", "/v1/topics", { ip: "80.0.0.1", cookie: LA.cookie });
check(fd.data.items.length === 2 && fd.data.items.some((x) => x.kind === "th" && x.key === "quantum"), "내가 팔로우한 종목·테마 목록");
fd = await call("GET", "/v1/topics/stats?keys=t:ANON,th:quantum,t:NONE", { ip: "80.0.0.1", cookie: LA.cookie });
check(fd.data.stats["t:ANON"].followers === 1 && fd.data.stats["t:ANON"].following && fd.data.stats["t:NONE"].followers === 0, "팔로워 수·내가 했는지");
fd = await call("GET", "/v1/feed?tab=following&boards=b-anon", { ip: "80.0.0.1", cookie: LA.cookie });
check(fd.data.items.some((x) => x.slug === "b-anon"), "팔로잉 탭에 팔로우한 종목 종토방 글");
fd = await call("GET", "/v1/feed?tab=following", { ip: "80.0.0.1", cookie: LA.cookie });
check(!fd.data.items.some((x) => x.slug === "b-anon"), "종목을 안 넘기면 그 종토방 글은 없음");
r1 = await call("POST", "/v1/topics", { body: { kind: "t", key: "ANON" }, ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.following === false && r1.data.followers === 0, "다시 누르면 종목 팔로우 취소");
fd = await call("GET", "/v1/users/suggest", { ip: "80.0.0.7" });
check(fd.data.items.length >= 1 && fd.data.items[0].id === uA && !("actor" in fd.data.items[0]), "팔로우 추천: 좋아요 많이 받은 사람부터(로그인 정보 없음)");
fd = await call("GET", "/v1/users/suggest", { ip: "80.0.0.2", cookie: LB.cookie });
check(!fd.data.items.some((x) => x.id === uA || x.id === uB), "이미 팔로우한 사람·나는 추천에서 뺌");
const dbRows = JSON.stringify((await DB.prepare("SELECT * FROM users").all()).results) + JSON.stringify((await DB.prepare("SELECT * FROM sessions").all()).results);
// 회원 번호 4242 는 무작위 해시(16진수) 안에 우연히 나올 수 있어(60번에 한 번꼴 실패) 앞뒤가 16진수가 아닌 것만 찾는다
check(!dbRows.includes("g-alice") && !/(?<![0-9a-f])4242(?![0-9a-f])/.test(dbRows) && !dbRows.includes(LA.cookie.slice(5)), "구글·카카오 회원 번호와 세션 원문은 저장 안 함");
await call("POST", `/v1/admin/users/${uB}`, { auth: "Bearer adm", body: { status: "banned" } });
r1 = await call("POST", "/v1/comments", { body: { slug: "b-pre", body: "정지 후 글", t: 8000 }, ip: "80.0.0.2", cookie: LB.cookie });
check(r1.status === 403, "정지 계정은 글 못 씀");
r1 = await call("POST", "/v1/auth/logout", { ip: "80.0.0.9", cookie: LA2.cookie });
check((r1.headers.get("Set-Cookie") || "").includes("Max-Age=0"), "로그아웃하면 쿠키 지움");
r1 = await call("GET", "/v1/me", { ip: "80.0.0.9", cookie: LA2.cookie });
check(r1.data.loggedIn === false, "로그아웃한 세션은 더 못 씀");
r1 = await call("POST", "/v1/me/delete", { body: { all: false }, ip: "80.0.0.1", cookie: LA.cookie });
list = await call("GET", "/v1/comments?slug=b-xndu");
check(r1.data.ok && list.data.comments.some((c) => c.nick === "탈퇴한 사용자" && !c.uid), "탈퇴: 계정 지우고 글은 '탈퇴한 사용자'로");
r1 = await call("GET", "/v1/me", { ip: "80.0.0.1", cookie: LA.cookie });
check(r1.data.loggedIn === false, "탈퇴하면 로그인도 끝남");

console.log("김박사 몰 추적");
{
  const MO = { origin: "https://mall.drkimworld.com" };
  let m = await call("POST", "/v1/mall", { body: { k: "land", src: "youtube", pg: "entry" }, ip: "93.0.0.1" });
  check(m.data.ok, "몰 입구 도착 받음");
  await call("POST", "/v1/mall", { body: { k: "view", src: "youtube", pg: "home" }, ip: "93.0.0.1", ...MO });
  await call("POST", "/v1/mall", { body: { k: "view", src: "youtube", pg: "home" }, ip: "93.0.0.1", ...MO });
  await call("POST", "/v1/mall", { body: { k: "click", src: "youtube", pg: "home", sl: "deals" }, ip: "93.0.0.1", ...MO });
  await call("POST", "/v1/mall", { body: { k: "click", src: "BAD<x>", pg: "c-food", sl: "cat<script>" }, ip: "93.0.0.2", ...MO });
  await call("POST", "/v1/mall", { body: { k: "hack", src: "youtube" }, ip: "93.0.0.3", ...MO });
  m = await call("POST", "/v1/mall", { body: { k: "view", src: "x", pg: "home" }, ip: "93.0.0.4", ua: "Googlebot/2.1", ...MO });
  check(!m.data.ok, "봇은 몰 기록 안 함");
  const ma = (await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" })).data.mall;
  const row = (k, src, pg, sl) => ma.find((x) => x.k === k && x.src === src && x.pg === pg && x.sl === sl);
  check(row("land", "youtube", "entry", "-").n === 1 && row("view", "youtube", "home", "-").n === 2 && row("view", "youtube", "home", "-").u === 1, "몰 화면 보기: 횟수 2, 사람 1");
  check(row("click", "youtube", "home", "deals").n === 1 && row("click", "direct", "c-food", "other"), "몰 클릭: 칸별, 이상한 값은 direct·other로");
  check(!ma.some((x) => x.k === "hack") && ma.every((x) => x.k !== "view" || x.src !== "x"), "모르는 종류·봇은 없음");
}

console.log("운영 통계");
r = await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", r: "youtube", m: 1, n: 1, s: 1, a: 120, sc: 80 }, ip: "91.0.0.1" });
check(r.data.ok, "방문 기록 받음");
await call("POST", "/v1/hit", { body: { p: "/", r: "youtube", m: 1, n: 0, s: 2, a: 30, sc: 40 }, ip: "91.0.0.1" });
await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/?utm=x<script>", r: "BAD HOST!", m: 0, n: 1, s: 1, a: 99999, sc: 500 }, ip: "91.0.0.2" });
await call("POST", "/v1/hit", { body: { p: "/admin/", s: 1 }, ip: "91.0.0.3" });
let an = await call("GET", "/v1/admin/analytics?days=7", { ip: "91.0.0.1" });
check(an.status === 403, "운영자가 아니면 통계 거절");
an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
const T = an.data.totals;
check(T.pv === 3 && T.uv === 2 && T.sess === 2 && T.multi === 1 && T.newv === 2, "페이지뷰·방문자·세션·2페이지 이상·처음 온 방문 집계(운영자 화면 방문은 안 셈)");
check(T.secs === 120 + 30 + 1800, "체류 시간은 한 페이지 30분까지만");
check(an.data.sources.find((x) => x.src === "youtube").sess === 1 && an.data.sources.some((x) => x.src === "direct"), "유입 경로(이상한 값은 직접 방문으로)");
check(an.data.pages.some((x) => x.path === "/(기타)") && an.data.pages.find((x) => x.path === "/r/rgti-2026-10/").scroll === 80, "모르는 주소는 기타로, 스크롤 100% 넘지 않음");
check(an.data.series.length === 7 && an.data.active.dau === 2 && an.data.community.users >= 1, "날짜 축 7일, 오늘 방문자, 가입자 수");
check(!JSON.stringify((await DB.prepare("SELECT * FROM an_seen").all()).results).includes("91.0.0"), "방문 기록에 IP 없음");
// 빨리 나감(15초 안·무반응): 페이지뷰에는 안 넣고 합계만
await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", q: 1, a: 3, r: "youtube", s: 1 }, ip: "91.0.0.4" });
await call("POST", "/v1/hit", { body: { p: "/", q: 1, a: 2, r: "direct", s: 2 }, ip: "91.0.0.5" });
an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
check(an.data.totals.pv === 3 && an.data.bots.quick === 2 && an.data.bots.quick_land === 1 && an.data.bots["ql:r:yt"] === 1 && !an.data.bots["ql:h:direct"], "빨리 나간 방문: 페이지뷰 제외, quick·첫 페이지 quick_land 합계, 랜딩 종류·유입별(ql:r:yt)");

console.log("건강몰 방문·클릭(본 사이트 통계·김박사 몰 mall_ev 와 분리)");
const pvBefore = (await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" })).data.totals.pv;
r = await call("POST", "/v1/mhit", { body: { site: "health", p: "/guide/omega3/", ch: "youtube", sd: "youtube", c: "omega3-long", pf: "blood", s: 1, a: 95, sc: 70, m: 1, en: 1, bs: ["쏜리서치", "나우푸드", "쏜리서치", "<b>x"], k: [{ k: "coupang", sub: "g-omega3", br: "쏜리서치" }, { k: "evil", sub: "x", br: "나우푸드" }, { k: "ui", sub: "pf-next" }], u: 1 }, ip: "93.0.0.1" });
check(r.data.ok, "건강몰 방문 받음");
await call("POST", "/v1/mhit", { body: { site: "health", p: "/", lp: "/guide/omega3/", ch: "youtube", sd: "youtube", c: "omega3-long", pf: "blood", s: 2, a: 20, sc: 30, k: [{ k: "coupang", sub: "best" }] }, ip: "93.0.0.1" });
await call("POST", "/v1/mhit", { body: { site: "health", p: "/guide/lutein/", ch: "search", sd: "naver", s: 1, a: 40, sc: 20, k: [] }, ip: "93.0.0.2" });
r = await call("POST", "/v1/mhit", { body: { site: "mall", p: "/", ch: "search", s: 1, a: 40 }, ip: "93.0.0.3" });
check(!r.data.ok, "김박사 몰은 /v1/mhit 로 받지 않음(/v1/mall 이 맡음)");
await call("POST", "/v1/mhit", { body: { site: "health", p: "/x?<script>", ch: "nope", sd: "BAD HOST!", c: "a b<c>", pf: "EVIL<x>", s: 1, a: 99999, sc: 999 }, ip: "93.0.0.4" });
await call("POST", "/v1/mhit", { body: { site: "health", p: "/", ch: "direct", s: 1, a: 1 }, ip: "93.0.0.5" });
an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
const M = an.data.hmall;
const ht = M.totals.find((x) => x.site === "health");
check(ht.sess === 3 && ht.deep === 1 && ht.clicks === 2 && ht.engaged === 1, "건강몰: 세션 3(무반응 1초 방문 뺌)·두 번째 페이지(deep)·쿠팡 클릭 2·참여 1");
check(ht.uclicks === 1 && M.daily.some((x) => x.uclicks === 1), "사람(세션) 단위 쿠팡 클릭: 같은 세션 두 번째 쿠팡 클릭은 안 셈(u 없는 클릭·쿠팡 아닌 u 무시)");
check(M.channels.some((x) => x.ch === "youtube" && x.clicks === 2) && M.channels.some((x) => x.ch === "direct" && x.sess === 1) && M.channels.some((x) => x.ch === "search"), "채널별 세션·클릭(모르는 채널은 direct)");
check(M.campaigns.some((x) => x.camp === "omega3-long") && M.landings.some((x) => x.lp === "/guide/omega3/" && x.sess === 1), "캠페인·랜딩별");
check(M.clicks.some((x) => x.sub === "g-omega3" && x.n === 1) && !M.clicks.some((x) => x.kind === "evil"), "자리(data-sub)별 쿠팡 클릭(모르는 종류 버림)");
const mp = M.pages.find((x) => x.path === "/(기타)");
check(mp && mp.secs === 1800 && mp.scroll === 100 && M.pages.find((x) => x.path === "/guide/omega3/").coupang === 1, "이상한 주소는 기타, 체류 30분·스크롤 100% 상한, 페이지별 쿠팡 클릭");
const pb = M.profiles.find((x) => x.prof === "blood"); if (!pb || pb.sess !== 1) console.log(JSON.stringify(M.profiles));
check(pb && pb.sess === 1 && pb.pv === 2 && pb.secs === 115 && pb.deep === 1 && pb.coupang === 2 && pb.ui === 1 && M.profiles.some((x) => x.prof === "-" && x.sess === 2),
  "시청자 프로필별 세션·쪽수·체류·깊이·쿠팡 클릭·화면 안 행동(모르는·이상한 프로필은 '-')");
check(M.profile_events.some((x) => x.prof === "blood" && x.kind === "ui" && x.sub === "pf-next") && M.profile_events.some((x) => x.prof === "blood" && x.kind === "coupang" && x.sub === "best")
  && !M.clicks.some((x) => x.kind === "ui"), "프로필별 행동(ui·쿠팡 자리), 화면 안 행동은 바깥 클릭 표에 안 섞임");
const bT = (n) => (M.brands || []).find((x) => x.brand === n) || {};
check(bT("쏜리서치").seen === 1 && bT("쏜리서치").clicks === 1 && bT("나우푸드").seen === 1 && !bT("나우푸드").clicks && bT("bx").seen === 1 && !(M.brands || []).some((x) => /</.test(x.brand)),
  "브랜드별 노출(페이지당 한 번)·쿠팡 클릭(쿠팡만), 이상한 글자는 지움");
check(an.data.totals.pv === pvBefore && an.data.bots["hmall:idle"] === 1, "본 사이트 페이지뷰에는 안 섞임, 무반응 방문은 봇 합계 hmall:idle");
await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", r: "youtube", s: 1, a: 40, av: { adfit: 2, coupang: 1, hack: 5, adsense: 999 } }, ip: "91.0.0.7" });
an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
const adv = {}; (an.data.eventsDaily || []).forEach((x) => { if (x.ev.startsWith("adv_")) adv[x.ev] = (adv[x.ev] || 0) + x.n; });
check(adv.adv_adfit === 2 && adv.adv_coupang === 1 && adv.adv_adsense === 20 && !adv.adv_hack, "화면에 보인 광고 수: 종류별 일별 합계(모르는 종류 버림, 한 페이지 20까지)");
// 확장 통계: 앱으로 연 방문·기기·행동 이벤트·유입 페이지·검색 실패
await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", r: "youtube", m: 1, n: 1, s: 1, a: 60, sc: 50, app: 1, os: "android", br: "chrome", ev: ["installed", "share", "share", "hack<script>"] }, ip: "91.0.0.6" });
await call("POST", "/v1/search", { body: { q: "팔란티어", miss: 1 }, ip: "91.0.0.6" });
await call("POST", "/v1/search", { body: { q: "팔란티어", miss: 1 }, ip: "91.0.0.6" });
an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
check(an.data.app.users30 === 1 && an.data.app.pv === 1 && an.data.events.installed === 1 && an.data.events.share === 1 && !("hack<script>" in an.data.events), "앱 사용자·설치·이벤트(한 페이지 같은 이벤트는 1번, 모르는 이름은 버림)");
check(an.data.tech.some((x) => x.os === "android" && x.br === "chrome") && an.data.entries.some((x) => x.path === "/r/rgti-2026-10/" && x.src === "youtube"), "운영체제·브라우저, 유튜브 → 리포트 첫 페이지");
check(an.data.misses.length === 1 && an.data.misses[0].n === 1, "결과 없는 검색어(하루 한 사람 한 번)");
check(an.data.cohorts.length >= 1 && an.data.reports.some((x) => x.slug === "rgti-2026-10" && "likes" in x), "코호트·리포트별 성과");
for (const ip of ["91.1.0.1", "91.1.0.2", "91.1.0.3"]) await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", s: 1, a: 200 }, ip });
an = await call("GET", "/v1/popular/read");
check(an.data.items[0] && an.data.items[0].slug === "rgti-2026-10" && an.data.items[0].avg > 0, "이번 주 가장 오래 읽힌 리포트(3회 이상 본 것 중)");
const own = await login("google", "alice", "91.0.0.5");
r1 = await call("POST", "/v1/me", { body: { nick: "운영통계" }, ip: "91.0.0.5", cookie: own.cookie });
an = await call("GET", "/v1/admin/whoami", { ip: "91.0.0.5", cookie: own.cookie });
check(an.data.loggedIn && an.data.owner === false, "로그인해도 지정 전에는 운영자 아님");
sqlite.exec(`INSERT INTO owners (uid) VALUES (${r1.data.user.id})`);
an = await call("GET", "/v1/admin/analytics?days=30", { ip: "91.0.0.5", cookie: own.cookie });
check(an.status === 200 && an.data.days === 30 && an.data.series.length === 30, "운영자 계정은 로그인만으로 통계를 봄");

console.log("유입 분석(세분화)");
await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", r: "naver", ch: "search", sd: "naver-search", rh: "m.search.naver.com", lp: "/r/rgti-2026-10/", m: 1, n: 1, s: 1, a: 50, sc: 80, ev: ["signup"] }, ip: "92.0.0.1" });
await call("POST", "/v1/hit", { body: { p: "/", r: "naver", ch: "search", sd: "naver-search", lp: "/r/rgti-2026-10/", m: 1, n: 1, s: 2, a: 10, sc: 30 }, ip: "92.0.0.1" });
await call("POST", "/v1/hit", { body: { p: "/r/ionq-2026-10/", r: "youtube", ch: "youtube", sd: "youtube", rh: "www.youtube.com", lp: "/r/ionq-2026-10/", m: 1, n: 0, s: 1, a: 200, sc: 90,
  u: { s: "YouTube", m: "video", c: "ionq-2026-10", t: "pinned<script>" } }, ip: "92.0.0.2" });
await call("POST", "/v1/hit", { body: { p: "/", r: "direct", ch: "hacker", sd: "BAD SRC!", lp: "/../etc", s: 1, a: 5 }, ip: "92.0.0.3" });
for (const [s, a, en] of [[1, 20, 0], [2, 40, 1], [3, 40, 0]]) await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", ch: "ai", sd: "chatgpt", lp: "/r/rgti-2026-10/", m: 1, n: 1, s, a, en, sc: 50, hu: 1 }, ip: "92.0.0.4" });
{ // 봇 걸러내기: 봇 이름표·데이터센터 망·반응 없는 방문은 통계·조회수에 넣지 않고 이유별 합계만
  const pv0 = (await env.DB.prepare("SELECT SUM(pv) AS n FROM an_page").first()).n;
  const v0 = (await call("POST", "/v1/view", { body: { slug: "bot-test-2026-10" }, ip: "93.0.0.9" })).data.views;
  await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", s: 1, a: 40, sc: 50 }, ip: "93.0.0.1", ua: "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)" });
  await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", s: 1, a: 40, sc: 50 }, ip: "93.0.0.2", ua: "" });
  await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", s: 1, a: 40, sc: 50 }, ip: "93.0.0.3", cf: { asn: 32934 } });
  await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", s: 1, a: 0, sc: 0 }, ip: "93.0.0.4" });
  const v1 = (await call("POST", "/v1/view", { body: { slug: "bot-test-2026-10" }, ip: "93.0.0.5", cf: { asn: 16509 } })).data.views;
  const v2 = (await call("POST", "/v1/view", { body: { slug: "bot-test-2026-10" }, ip: "93.0.0.6", ua: "Mozilla/5.0 HeadlessChrome/129.0" })).data.views;
  const pv1 = (await env.DB.prepare("SELECT SUM(pv) AS n FROM an_page").first()).n;
  const bt = Object.fromEntries(((await env.DB.prepare("SELECT why, SUM(n) AS n FROM an_bot GROUP BY why").all()).results || []).map((x) => [x.why, x.n]));
  check(pv1 === pv0 && bt.ua === 2 && bt.dc === 1 && bt.idle === 1, "봇 걸러내기: 이름표·빈 이름표·메타 망·반응 없음은 페이지뷰에 안 들어가고 이유별로만 센다");
  check(v1 === v0 && v2 === v0, "봇 걸러내기: 클라우드 망·헤드리스 브라우저는 리포트 조회수를 올리지 않는다");
  await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", s: 1, a: 0, sc: 0, hu: 1 }, ip: "93.0.0.7", ua: "Mozilla/5.0 (Linux; Android 14; CUBOT X30) Chrome/129.0 Mobile Safari/537.36" });
  check((await env.DB.prepare("SELECT SUM(pv) AS n FROM an_page").first()).n === pv0 + 1, "봇 걸러내기: 화면을 만진 사람(이름에 bot이 든 휴대폰 포함)은 센다");
}
await call("POST", "/v1/hit", { body: { p: "/", r: "app", ch: "app", sd: "push", lp: "/", m: 1, n: 0, s: 1, a: 40, sc: 50, app: 1 }, ip: "92.0.0.9" });
an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
const A = an.data.acq;
const appCh = A.channels.find((x) => x.ch === "app"), pushSrc = A.sources.find((x) => x.src === "push");
check(appCh && appCh.sess === 1 && pushSrc && pushSrc.ch === "app", "앱 채널: 홈 화면 앱·푸시 알림 유입을 따로 센다");
const ns = A.sources.find((x) => x.src === "naver-search");
check(ns && ns.ch === "search" && ns.sess === 1 && ns.multi === 1 && ns.pv === 2 && ns.secs === 60 && ns.ev.signup === 1, "세부 출처: 세션·2페이지·체류·가입");
const gpt = A.sources.find((x) => x.src === "chatgpt");
check(gpt && gpt.sess === 1 && gpt.engaged === 1 && ns.engaged === 1, "30초 이상 머문 세션(engaged)은 페이지 수와 관계없이 세션당 한 번(100% 넘지 않음)");
check(A.landings.some((x) => x.path === "/r/ionq-2026-10/" && x.src === "youtube" && x.sess === 1 && x.secs === 200), "랜딩 페이지 × 출처(유튜브 영상별)");
check(A.refs.some((x) => x.host === "m.search.naver.com"), "리퍼러 도메인");
check(A.campaigns.some((x) => x.src === "youtube" && x.camps >= 1 && x.cont === "pinnedscript" && x.camp === undefined), "UTM: 종목 구분 없이 위치별로 합친다(이상한 글자는 지움)");
check(A.channels.some((x) => x.ch === "direct") && !A.channels.some((x) => x.ch === "hacker") && A.landings.some((x) => x.path === "/(기타)"), "모르는 채널·경로는 기본값으로");

console.log("광고 성과");
r = await call("POST", "/v1/ad/events", { body: { seg: "m.r", e: [{ g: "quantuma1b2", s: "report_end", k: "i" }, { g: "quantuma1b2", s: "report_end", k: "i" }, { g: "quantuma1b2", s: "report_end", k: "c" }, { g: "spacec3d4", s: "rail", k: "i" }, { g: "BAD!", s: "report_end", k: "i" }, { g: "x1", s: "nowhere", k: "i" }] }, ip: "90.0.0.1" });
check(r.data.ok && r.data.n === 2, "올바른 묶음·자리만 받음");
await call("POST", "/v1/ad/events", { body: { seg: "d.h", e: [{ g: "quantuma1b2", s: "report_end", k: "i" }] }, ip: "90.0.0.2" });
let st2 = (await DB.prepare("SELECT seg, imps, clicks FROM ad_stats WHERE g = 'quantuma1b2' ORDER BY seg").all()).results;
check(st2.length === 2 && st2.find((x) => x.seg === "m.r").imps === 1 && st2.find((x) => x.seg === "m.r").clicks === 1, "한 페이지에서 같은 묶음은 노출 1·클릭 1까지만, 환경별로 따로");
r = await call("POST", "/v1/ad/events", { body: { seg: "phone", e: [{ g: "quantuma1b2", s: "report_end", k: "i" }] }, ip: "90.0.0.3" });
check(r.data.ok === false, "환경 값이 이상하면 거절");
check(!JSON.stringify((await DB.prepare("SELECT * FROM ad_stats").all()).results).includes("90.0.0"), "광고 성과에는 IP 없음");

console.log("검색어");
for (const ip of ["20.0.0.1", "20.0.0.2", "20.0.0.3"]) await call("POST", "/v1/search", { body: { q: "리게티" }, ip });
await call("POST", "/v1/search", { body: { q: "리게티" }, ip: "20.0.0.3" });
await call("POST", "/v1/search", { body: { q: "IONQ" }, ip: "20.0.0.1" });
await call("POST", "/v1/search", { body: { q: "카톡 리딩방" }, ip: "20.0.0.1" });
r = await call("GET", "/v1/trending?days=7");
check(r.data.items[0].q === "리게티" && r.data.items[0].n === 3, "하루 한 사람 한 번만 세서 순위");
check(r.data.items.some((x) => x.q === "ionq") && !r.data.items.some((x) => x.q.includes("카톡")), "소문자로 묶고, 홍보성 검색어는 안 셈");

console.log("SNS: 프로필 사진·차단·멘션·쪽지");
async function mkUser(code, nick, ip) {
  const L = await login("google", code, ip);
  const r = await call("POST", "/v1/me", { body: { nick }, ip, cookie: L.cookie });
  return { cookie: L.cookie, ip, id: r.data.user.id, nick };
}
const U1 = await mkUser("dm1", "쪽지하나", "70.0.0.1"), U2 = await mkUser("dm2", "쪽지둘", "70.0.0.2"), U3 = await mkUser("dm3", "쪽지셋", "70.0.0.3");
const as = (U, m, path, body) => call(m, path, { body, ip: U.ip, cookie: U.cookie });
// 프로필 사진
async function upload(U, bytes, type = "image/webp") {
  const res = await worker.fetch(new Request("https://api.drkimworld.com/v1/me/avatar", { method: "POST", headers: { "CF-Connecting-IP": U.ip, Origin: "https://drkimworld.com", Cookie: U.cookie, "Content-Type": type }, body: bytes }), env);
  return { status: res.status, data: await res.json() };
}
const webp = new Uint8Array(400); webp.set([0x52, 0x49, 0x46, 0x46, 0, 0, 0, 0, 0x57, 0x45, 0x42, 0x50]);
let up = await upload(U1, webp);
check(up.status === 200 && up.data.av > 0, "사진 올리기(webp)");
check((await upload(U1, new Uint8Array(400).fill(7))).status === 400, "사진이 아닌 파일은 거절");
check((await upload(U1, new Uint8Array(70000))).status >= 400, "64KB 넘으면 거절");
let img = await worker.fetch(new Request(`https://api.drkimworld.com/v1/avatar/${U1.id}?v=${up.data.av}`), env);
check(img.status === 200 && img.headers.get("Content-Type") === "image/webp" && /immutable/.test(img.headers.get("Cache-Control")) && (await img.arrayBuffer()).byteLength === 400, "사진 주소: 버전이 맞으면 1년 캐시");
let avs = await call("GET", `/v1/avatars?ids=${U1.id},${U2.id}`);
check(avs.data.av[U1.id] === up.data.av && !avs.data.av[U2.id], "여러 사람 사진 버전 한 번에");
for (const ip of ["71.0.0.1", "71.0.0.2", "71.0.0.3"]) await call("POST", `/v1/users/${U1.id}/report`, { body: { what: "avatar" }, ip });
avs = await call("GET", `/v1/avatars?ids=${U1.id}`);
check(!avs.data.av[U1.id], "사진 신고 3건이면 사진을 내림");
up = await upload(U1, webp);
// 멘션
sqlite.exec(`UPDATE users SET created = created - 2 * 86400000 WHERE id = ${U2.id}`);
r = await as(U2, "POST", "/v1/comments", { slug: "b-talk", body: "@쪽지하나 님 이 글 보셨어요? @vip_room77", t: 8000 });
check(r.data.status === "held", "없는 영문 @아이디는 여전히 보류(텔레그램 유도 막기)");
r = await as(U2, "POST", "/v1/comments", { slug: "b-talk", body: "@쪽지하나 님 의견 궁금해요", t: 8000 });
check(r.data.status === "ok", "있는 닉네임 멘션은 그대로 게시");
let nt = await as(U1, "GET", "/v1/notifications");
check(nt.data.items.some((x) => x.type === "mention" && x.from_nick === "쪽지둘"), "멘션 알림");
r = await call("GET", "/v1/users/by-nick?n=" + encodeURIComponent("쪽지하나"));
check(r.data.id === U1.id, "닉네임으로 프로필 찾기");
r = await call("GET", "/v1/users/search?q=" + encodeURIComponent("쪽지"));
check(r.data.items.length === 3 && r.data.items.every((x) => "av" in x), "사용자 찾기");
// 쪽지: 새 계정은 처음 보는 사람에게 못 보냄
r = await as(U3, "POST", "/v1/dm/send", { to: U1.id, body: "안녕하세요" });
check(r.status === 403 && /하루 뒤/.test(r.data.message), "가입 하루 안에는 처음 보는 사람에게 쪽지 불가");
sqlite.exec(`UPDATE users SET created = created - 2 * 86400000 WHERE id IN (${U1.id}, ${U3.id})`);
r = await as(U2, "POST", "/v1/dm/send", { to: U1.id, body: "오픈채팅으로 오세요 open.kakao.com/xyz" });
check(r.status === 400 && /사기 예방/.test(r.data.message), "쪽지에 링크·외부 채팅 안내 불가");
r = await as(U2, "POST", "/v1/dm/send", { to: U1.id, body: "IONQ 리포트 잘 봤어요 https://drkimworld.com/r/ionq-2026-10/" });
check(r.status === 200 && r.data.accepted === false, "처음 보는 사람에게는 요청으로(이 사이트 주소는 허용)");
const tid = r.data.tid;
r = await as(U2, "POST", "/v1/dm/send", { tid, body: "두 번째" });
check(r.status === 403 && /수락/.test(r.data.message), "수락 전에는 한 통만");
let li = await as(U1, "GET", "/v1/me");
check(li.data.dmRequests === 1 && li.data.dmUnread === 0, "받는 사람: 요청함 1(안 읽음 숫자와 따로)");
let th = await as(U1, "GET", `/v1/dm/${tid}`);
check(th.data.thread.request && th.data.items.length === 1 && !th.data.items[0].mine, "요청 내용 보기");
r = await as(U1, "POST", "/v1/dm/send", { tid, body: "네 반갑습니다" });
check(r.status === 200 && r.data.accepted, "답장하면 수락");
r = await as(U2, "POST", "/v1/dm/send", { tid, body: "감사합니다!" });
check(r.status === 200, "수락 뒤에는 자유롭게");
li = await as(U1, "GET", "/v1/me");
check(li.data.dmUnread === 1, "안 읽은 대화 1");
th = await as(U1, "GET", `/v1/dm/${tid}?after=0`);
li = await as(U1, "GET", "/v1/me");
check(th.data.items.length === 3 && li.data.dmUnread === 0, "열면 읽음");
check((await as(U3, "GET", `/v1/dm/${tid}`)).status === 404, "남의 대화는 못 봄");
// 받는 설정
await as(U3, "POST", "/v1/me", { dmPref: "none" });
r = await as(U1, "POST", "/v1/dm/send", { to: U3.id, body: "안녕" });
check(r.status === 403 && /받지 않습니다/.test(r.data.message), "쪽지 받지 않음 설정");
await as(U3, "POST", "/v1/follow", { uid: U1.id });
r = await as(U1, "POST", "/v1/dm/send", { to: U3.id, body: "안녕" });
check(r.status === 200 && r.data.accepted, "받지 않음이어도 내가 팔로우한 사람은 바로 대화");
// 신고·삭제
const mid = th.data.items.find((x) => !x.mine).id;
r = await as(U1, "POST", `/v1/dm/msg/${mid}/report`);
check(r.data.ok, "쪽지 신고");
let rep = await call("GET", "/v1/admin/reports", { auth: "Bearer adm" });
check(rep.data.dm.some((x) => x.id === mid && x.sender === U2.id), "운영자는 신고된 쪽지만 봄");
r = await as(U1, "POST", `/v1/dm/msg/${mid}/delete`);
check(r.status === 403, "남의 쪽지는 지울 수 없음");
// 차단
r = await as(U1, "POST", "/v1/block", { uid: U2.id });
check(r.data.blocked, "차단");
r = await as(U2, "POST", "/v1/dm/send", { tid, body: "왜요" });
check(r.status === 403, "차단하면 쪽지 불가");
r = await as(U2, "POST", "/v1/follow", { uid: U1.id });
check(r.status === 403, "차단하면 팔로우 불가");
li = await as(U1, "GET", "/v1/me");
check(li.data.blocked.includes(U2.id), "내 차단 목록");
r = await as(U1, "POST", "/v1/block", { uid: U2.id });
check(!r.data.blocked, "다시 누르면 차단 해제");
// 팔로워 목록
r = await call("GET", `/v1/users/${U1.id}/follows?type=followers`, { ip: U2.ip, cookie: U2.cookie });
check(r.data.items.length === 1 && r.data.items[0].id === U3.id, "팔로워 목록");
// 대화 삭제(둘 다 지우면 서버에서도). 신고 안 된 대화로 확인
const t13 = (await as(U1, "GET", `/v1/dm/with/${U3.id}`)).data.tid;
await as(U1, "POST", `/v1/dm/${t13}/delete`); await as(U3, "POST", `/v1/dm/${t13}/delete`);
check(!(await DB.prepare("SELECT 1 FROM dm_msgs WHERE tid = ?").bind(t13).first()), "둘 다 대화를 지우면 서버에서도 지움");
// 탈퇴하면 쪽지·사진도 지움
await as(U2, "POST", "/v1/me/delete", { all: true });
check(!(await DB.prepare("SELECT 1 FROM dm_msgs WHERE sender = ?").bind(U2.id).first()) && !(await DB.prepare("SELECT 1 FROM avatars WHERE uid = ?").bind(U2.id).first()), "탈퇴하면 쪽지 기록도 지움");

console.log("하나의 피드(섞기)");
{
  const V1 = await mkUser("mx1", "피드보는이", "75.0.0.1"), V2 = await mkUser("mx2", "팔로우대상", "75.0.0.2"), V3 = await mkUser("mx3", "모르는사람", "75.0.0.3"), V4 = await mkUser("mx4", "도배왕", "75.0.0.4");
  sqlite.exec(`UPDATE users SET created = created - 5 * 86400000 WHERE id IN (${V1.id}, ${V2.id}, ${V3.id}, ${V4.id})`);
  const post = async (U, body, slug = "b-talk") => (await as(U, "POST", "/v1/comments", { slug, body, t: 8000 })).data.id;
  const pFollow = await post(V2, "팔로우한 사람의 조금 지난 글");
  const pStranger = await post(V3, "모르는 사람의 새 글");
  const flood = []; for (let i = 0; i < 4; i++) { flood.push(await post(V4, "도배 " + i)); sqlite.exec(`UPDATE comments SET created = created - 60000 WHERE uid = ${V4.id}`); }
  sqlite.exec(`UPDATE comments SET created = created - 5 * 3600000 WHERE id = ${pFollow}`);
  await as(V1, "POST", "/v1/follow", { uid: V2.id });
  let f = await as(V1, "GET", "/v1/feed?tab=mix&limit=20");
  const ids = f.data.items.map((x) => x.id);
  check(ids.indexOf(pFollow) >= 0 && ids.indexOf(pFollow) < ids.indexOf(pStranger), "팔로우한 사람의 글이 모르는 사람의 더 새 글보다 위");
  const top6 = ids.slice(0, 6);
  check(top6.filter((x) => flood.includes(x)).length <= 2 && !top6.some((x, i) => i && flood.includes(x) && flood.includes(top6[i - 1])), "같은 사람 글이 위쪽에 몰리지 않게 펼침");
  await as(V1, "POST", "/v1/block", { uid: V3.id });
  f = await as(V1, "GET", "/v1/feed?tab=mix&limit=20");
  check(!f.data.items.some((x) => x.id === pStranger), "차단한 사람 글은 피드에서 빠짐");
  const g = await call("GET", "/v1/feed?tab=mix&limit=20", { ip: "75.0.0.9" });
  check(g.status === 200 && g.data.items.length > 0, "로그인 전에도 같은 피드(반응·신선도만)");
  await as(V1, "POST", "/v1/block", { uid: V3.id });
}

console.log("공유 미리보기");
{
  const pid = (await DB.prepare("SELECT id FROM comments WHERE slug = 'b-talk' AND status = 'ok' AND parent_id IS NULL ORDER BY id DESC").first()).id;
  let res = await worker.fetch(new Request("https://api.drkimworld.com/s/p/" + pid), env);
  let h = await res.text();
  check(res.status === 200 && /og:title" content="[^"]+님 · 커뮤니티"/.test(h) && h.includes("/og/b-talk.png") && h.includes("location.replace") && h.includes("utm_source=share"), "글 공유: 글 내용으로 미리보기, 사람은 글로 이동");
  check(!/<script>alert/.test(h), "미리보기 글자는 HTML로 해석하지 않음");
  res = await worker.fetch(new Request("https://api.drkimworld.com/s/p/999999"), env); h = await res.text();
  check(res.status === 200 && h.includes("og-default.png"), "없는 글은 기본 미리보기");
  res = await worker.fetch(new Request("https://api.drkimworld.com/s/u/" + U1.id), env); h = await res.text();
  check(h.includes("쪽지하나님의 프로필") && h.includes("/v1/avatar/" + U1.id), "프로필 공유: 사진이 있으면 사진");
}

{ // 0016 마이그레이션: 예전 리포트 댓글 → 그 종목 커뮤니티의 리포트 공유 글(답글·알림도 함께), 새 리포트 알림은 그대로
  const m = new DatabaseSync(":memory:");
  const files = readdirSync(new URL("../migrations/", import.meta.url)).filter((x) => x.endsWith(".sql")).sort();
  for (const f of files.filter((x) => x < "0016")) m.exec(readFileSync(new URL("../migrations/" + f, import.meta.url), "utf8"));
  m.exec(`INSERT INTO comments (id, slug, nick, body, ih, did, created, status) VALUES (1, 'ntla-2026-10', 'a', '좋은 리포트', 'h', 'd', 1, 'ok');
    INSERT INTO comments (id, slug, nick, body, ih, did, created, status, parent_id) VALUES (2, 'ntla-2026-10', 'b', '동의', 'h', 'e', 2, 'ok', 1);
    INSERT INTO comments (id, slug, nick, body, ih, did, created, status) VALUES (3, 'b-ntla', 'c', '원래 종토방 글', 'h', 'f', 3, 'ok');
    INSERT INTO comments (id, slug, nick, body, ih, did, created, status, pinned) VALUES (4, 'b-ntla', '김박사 월드', '인텔리아(NTLA) 종토방을 엽니다.

종토방 규칙', 'notice', 'notice', 0, 'ok', 1);
    INSERT INTO notifs (uid, type, ref, slug, from_nick, n, updated, seen) VALUES (9, 'reply', '1', 'ntla-2026-10', 'b', 1, 2, 0), (9, 'report', 'ntla-2026-10', '', 't', 1, 2, 0);`);
  for (const f of files.filter((x) => x >= "0016")) m.exec(readFileSync(new URL("../migrations/" + f, import.meta.url), "utf8"));
  const rows = m.prepare("SELECT id, slug, parent_id, q_kind, q_ref, q_text, body FROM comments ORDER BY id").all();
  check(rows[0].slug === "b-ntla" && rows[0].q_kind === "r" && rows[0].q_ref === "ntla-2026-10" && rows[0].q_text === "", "예전 리포트 댓글 → 종목 커뮤니티의 리포트 공유 글");
  check(rows[1].slug === "b-ntla" && rows[1].parent_id === 1 && rows[1].q_kind === null, "답글은 같은 글 아래 그대로");
  check(rows[2].q_kind === null && rows[3].body.includes("커뮤니티를 엽니다") && rows[3].body.includes("커뮤니티 규칙"), "원래 종토방 글은 그대로, 공지 이름만 바뀜");
  const ns = m.prepare("SELECT type, slug FROM notifs ORDER BY type").all();
  check(ns.find((x) => x.type === "reply").slug === "b-ntla" && ns.find((x) => x.type === "report").slug === "", "답글 알림은 새 자리로, 새 리포트 알림은 그대로");
}

console.log("푸시 알림");
{ // 기기(브라우저)를 흉내: 키를 만들고 구독 → 서버가 보낸 것을 직접 풀어 본다
  const { subtle } = globalThis.crypto;
  const B = (x) => Buffer.from(x).toString("base64url"), UB = (x) => new Uint8Array(Buffer.from(x, "base64url"));
  const kp = await subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const uaPub = new Uint8Array(await subtle.exportKey("raw", kp.publicKey)), authS = crypto.getRandomValues(new Uint8Array(16));
  const hk = async (salt, ikm, info, n) => new Uint8Array(await subtle.deriveBits({ name: "HKDF", hash: "SHA-256", salt, info }, await subtle.importKey("raw", ikm, "HKDF", false, ["deriveBits"]), n * 8));
  const te = new TextEncoder();
  async function decrypt(body) {
    const salt = body.slice(0, 16), idlen = body[20], asPub = body.slice(21, 21 + idlen), ct = body.slice(21 + idlen);
    const shared = new Uint8Array(await subtle.deriveBits({ name: "ECDH", public: await subtle.importKey("raw", asPub, { name: "ECDH", namedCurve: "P-256" }, false, []) }, kp.privateKey, 256));
    const ikm = await hk(authS, shared, new Uint8Array([...te.encode("WebPush: info\0"), ...uaPub, ...asPub]), 32);
    const cek = await hk(salt, ikm, te.encode("Content-Encoding: aes128gcm\0"), 16), nonce = await hk(salt, ikm, te.encode("Content-Encoding: nonce\0"), 12);
    const pt = new Uint8Array(await subtle.decrypt({ name: "AES-GCM", iv: nonce }, await subtle.importKey("raw", cek, "AES-GCM", false, ["decrypt"]), ct));
    return JSON.parse(new TextDecoder().decode(pt.slice(0, pt.lastIndexOf(2))));
  }
  // 1분 예약 작업: waitUntil 로 넘긴 일이 끝날 때까지 기다린다(느린 CI에서 고정 50ms 대기는 모자람)
  const cron = async () => { const w = []; await worker.scheduled({}, env, { waitUntil: (p) => w.push(p) }); await Promise.all(w); };
  const P1 = await mkUser("push1", "알림받기", "71.0.0.1"), P2 = await mkUser("push2", "알림주기", "71.0.0.2"), P3 = await mkUser("push3", "모르는이", "71.0.0.3");
  await env.DB.prepare("UPDATE users SET created = created - 3 * 86400000 WHERE id IN (?, ?, ?)").bind(P1.id, P2.id, P3.id).run(); // 새 계정 글쓰기 제한을 피한다
  const key = (await call("GET", "/v1/push/key")).data.key;
  check(/^[A-Za-z0-9_-]{87}$/.test(key) && UB(key)[0] === 4, "푸시: 서버 공개 키(처음 한 번 만들어 둔다)");
  check((await call("GET", "/v1/push/key")).data.key === key, "푸시: 키는 한 번 만들면 그대로");
  const sub = { endpoint: "https://fcm.googleapis.com/fcm/send/abc123", keys: { p256dh: B(uaPub), auth: B(authS) } };
  check((await call("POST", "/v1/push/subscribe", { body: { sub }, ip: "71.0.0.9" })).status === 401, "푸시: 로그인해야 켤 수 있다");
  check((await as(P1, "POST", "/v1/push/subscribe", { sub: { ...sub, endpoint: "https://evil.example.com/x" } })).status === 400, "푸시: 푸시 서비스가 아닌 주소는 거절");
  check((await as(P1, "POST", "/v1/push/subscribe", { sub, tz: -540 })).data.ok, "푸시: 이 기기 구독");
  let pr = (await call("GET", "/v1/push/prefs?ep=" + encodeURIComponent(sub.endpoint), { ip: P1.ip, cookie: P1.cookie })).data;
  check(pr.thisDevice && pr.devices === 1 && pr.prefs.report === "on" && pr.prefs.reply === "all", "푸시: 기본 설정(모두 켬)과 이 기기 구독 상태");
  // 시험 알림: 바로 보낸다. 서버 서명(VAPID)과 암호화를 실제로 풀어 확인
  PUSHED.length = 0;
  check((await as(P1, "POST", "/v1/push/test")).data.ok && PUSHED.length === 1, "푸시: 시험 알림 보내기");
  const h = PUSHED[0].headers, m = /^vapid t=([^.]+)\.([^.]+)\.([^,]+), k=(.+)$/.exec(h.Authorization);
  const vk = await subtle.importKey("raw", UB(m[4]), { name: "ECDSA", namedCurve: "P-256" }, false, ["verify"]);
  const claims = JSON.parse(Buffer.from(m[2], "base64url").toString());
  check(m[4] === key && claims.aud === "https://fcm.googleapis.com" && claims.exp > Date.now() / 1000 && await subtle.verify({ name: "ECDSA", hash: "SHA-256" }, vk, UB(m[3]), te.encode(m[1] + "." + m[2])), "푸시: VAPID 서명이 공개 키로 확인된다");
  check(h["Content-Encoding"] === "aes128gcm" && (await decrypt(PUSHED[0].body)).t.includes("알림이 켜졌어요"), "푸시: 암호문을 기기 키로 풀면 알림 문구");
  // 답글·좋아요·팔로우 → 대기열 → 1분 작업이 보낸다
  const post = (await as(P1, "POST", "/v1/comments", { slug: "b-talk", body: "푸시 시험 글입니다", t: 8000 })).data;
  await as(P2, "POST", "/v1/comments", { slug: "b-talk", body: "답글 남겨요", parent: post.id, t: 8000 });
  await as(P2, "POST", "/v1/follow", { uid: P1.id });
  const q = (await env.DB.prepare("SELECT type, n FROM push_pending WHERE uid = ? ORDER BY type").bind(P1.id).all()).results;
  check(q.some((x) => x.type === "reply") && q.some((x) => x.type === "follow"), "푸시: 알림이 생기면 대기열에(푸시 켠 사람만)");
  check(!(await env.DB.prepare("SELECT 1 AS y FROM push_pending WHERE uid = ?").bind(P2.id).first()), "푸시: 푸시 안 켠 사람은 대기열에 안 쌓인다");
  PUSHED.length = 0;
  await cron();
  const got = await Promise.all(PUSHED.map((x) => decrypt(x.body)));
  check(got.some((x) => x.t === "알림주기님이 답글을 달았습니다" && x.u === "/p/?id=" + post.id) && got.some((x) => x.t.includes("팔로우했습니다")), "푸시: 1분 작업이 답글·팔로우 알림을 보낸다");
  // 설정: 답글은 '내가 팔로우한 사람만', 팔로우 알림 끔 → 모르는 사람 답글은 안 옴, 팔로우한 사람 답글은 옴
  await as(P1, "POST", "/v1/push/prefs", { prefs: { reply: "following", follow: "off", bogus: 1 } });
  pr = (await call("GET", "/v1/push/prefs", { ip: P1.ip, cookie: P1.cookie })).data.prefs;
  check(pr.reply === "following" && pr.follow === "off" && pr.bogus === undefined, "푸시: 설정 저장(모르는 항목은 버린다)");
  const post2 = (await as(P1, "POST", "/v1/comments", { slug: "b-talk", body: "두 번째 시험 글", t: 8000 })).data;
  await as(P3, "POST", "/v1/comments", { slug: "b-talk", body: "모르는 사람 답글", parent: post2.id, t: 8000 });
  await as(P3, "POST", "/v1/follow", { uid: P1.id });
  PUSHED.length = 0; await cron();
  check(PUSHED.length === 0, "푸시: '팔로우한 사람만'·끔 설정이면 보내지 않는다");
  await as(P1, "POST", "/v1/follow", { uid: P3.id });
  await env.DB.prepare("DELETE FROM rate").run(); await env.DB.prepare("UPDATE comments SET created = created - 3600000 WHERE uid IN (?, ?)").bind(P1.id, P3.id).run(); // 글쓰기 간격 제한을 비운다(시험용)
  const post3 = (await as(P1, "POST", "/v1/comments", { slug: "b-talk", body: "세 번째 시험 글", t: 8000 })).data;
  await as(P3, "POST", "/v1/comments", { slug: "b-talk", body: "이제 팔로우한 사람 답글", parent: post3.id, t: 8000 });
  PUSHED.length = 0; await cron();
  const gotF = await Promise.all(PUSHED.map((x) => decrypt(x.body)));
  check(PUSHED.length === 1 && gotF[0].t.startsWith("모르는이님"), "푸시: 내가 팔로우한 사람의 답글은 보낸다");
  // 일시 중지·방해 금지 시간
  await as(P1, "POST", "/v1/push/prefs", { prefs: { pause: Date.now() + 3600e3 } });
  await env.DB.prepare("DELETE FROM rate").run(); await env.DB.prepare("UPDATE comments SET created = created - 3600000 WHERE uid IN (?, ?)").bind(P1.id, P3.id).run();
  const post4 = (await as(P1, "POST", "/v1/comments", { slug: "b-talk", body: "네 번째 시험 글", t: 8000 })).data;
  await as(P2, "POST", "/v1/comments/" + post4.id + "/like");
  await env.DB.prepare("INSERT INTO push_pending (uid, type, ref, slug, from_nick, n, updated) VALUES (?, 'report', 'rgti-2026-10', '', '리게티 주가 내러티브와 패턴 투자전략: 정부가 주주가 됐다', 1, ?)").bind(P1.id, Date.now()).run();
  PUSHED.length = 0; await cron();
  check(PUSHED.length === 0, "푸시: 일시 중지 중에는 보내지 않는다");
  await as(P1, "POST", "/v1/push/prefs", { prefs: { pause: 0, quiet: true, qFrom: 0, qTo: 1439, tz: 0 } });
  await env.DB.prepare("UPDATE push_pending SET updated = updated + 1 WHERE uid = ? AND type = 'report'").bind(P1.id).run();
  PUSHED.length = 0; await cron();
  check(PUSHED.length === 0, "푸시: 방해 금지 시간에는 보내지 않는다");
  await as(P1, "POST", "/v1/push/prefs", { prefs: { quiet: false } });
  await env.DB.prepare("UPDATE push_pending SET updated = updated + 2 WHERE uid = ? AND type = 'report'").bind(P1.id).run();
  PUSHED.length = 0; await cron();
  const rep = PUSHED.length === 1 ? await decrypt(PUSHED[0].body) : {};
  check(rep.t === "새 리포트 · RGTI" && rep.b === "정부가 주주가 됐다" && rep.u === "/r/rgti-2026-10/", "푸시: 팔로우한 종목 새 리포트 알림(제목은 짧게)");
  // 쪽지: 처음 보는 사람의 쪽지는 '쪽지 요청'으로, 요청 알림 끔이면 안 옴
  await as(P1, "POST", "/v1/push/prefs", { prefs: { dmreq: "off" } });
  await as(P2, "POST", "/v1/dm/send", { to: P1.id, body: "안녕하세요 처음 인사드려요" });
  const dq = await env.DB.prepare("SELECT slug FROM push_pending WHERE uid = ? AND type = 'dm'").bind(P1.id).first();
  PUSHED.length = 0; await cron();
  check(dq && dq.slug === "req" && PUSHED.length === 0, "푸시: 처음 보는 사람 쪽지는 '쪽지 요청', 끄면 안 옴");
  // 구독이 끝난 기기(410)는 지운다 · 로그아웃하면 이 기기 구독을 지운다
  const gone = { endpoint: "https://web.push.apple.com/gone/1", keys: sub.keys };
  await as(P1, "POST", "/v1/push/subscribe", { sub: gone });
  await as(P1, "POST", "/v1/push/test");
  check(!(await env.DB.prepare("SELECT 1 AS y FROM push_subs WHERE endpoint = ?").bind(gone.endpoint).first()), "푸시: 끝난 구독(410)은 지운다");
  await as(P1, "POST", "/v1/auth/logout", { endpoint: sub.endpoint });
  check(!(await env.DB.prepare("SELECT 1 AS y FROM push_subs WHERE endpoint = ?").bind(sub.endpoint).first()), "푸시: 로그아웃하면 이 기기로는 보내지 않는다");
}

console.log("투자 심리 투표");
{
  let r = await call("GET", "/v1/sentiment/rgti", { ip: "72.0.0.1" });
  check(r.data.voted === null && r.data.n30 === 0 && r.data.series === undefined, "심리: 투표 전에는 숫자(비율·추이)를 주지 않는다");
  r = await call("POST", "/v1/sentiment/RGTI", { body: { v: "bull" }, ip: "72.0.0.1" });
  check(r.data.voted === "bull" && r.data.today.bull === 1 && r.data.d30.bull === 1 && r.data.streak === 1 && r.data.series.length === 1, "심리: 투표하면 오늘·30일 누적·추이·연속 참여일");
  r = await call("POST", "/v1/sentiment/RGTI", { body: { v: "bear" }, ip: "72.0.0.1" });
  check(r.data.voted === "bear" && r.data.today.bull === 0 && r.data.today.bear === 1, "심리: 그날 안에는 바꿀 수 있고 한 표로만 센다");
  await call("POST", "/v1/sentiment/RGTI", { body: { v: "bull" }, ip: "72.0.0.2" });
  r = await call("GET", "/v1/sentiment/RGTI", { ip: "72.0.0.2" });
  check(r.data.today.bull === 1 && r.data.today.bear === 1 && r.data.d30.bull + r.data.d30.bear === 2, "심리: 여러 사람 합계");
  // 지난날 기록 → 30일 누적에 들어가고, 31일 전은 빠진다. 연속 참여일
  const d = (k) => new Date(Date.now() + 9 * 3600e3 - k * 864e5).toISOString().slice(0, 10);
  await env.DB.prepare("INSERT INTO sent_daily (ticker, day, bull, bear) VALUES ('RGTI', ?, 10, 0), ('RGTI', ?, 0, 7)").bind(d(5), d(40)).run();
  await env.DB.prepare("INSERT INTO sent_votes (day, ticker, actor, v, ih, created) VALUES (?, 'RGTI', ?, 1, 'x', 1)").bind(d(1), "dev-tester").run();
  r = await call("GET", "/v1/sentiment/RGTI", { ip: "72.0.0.2" });
  check(r.data.d30.bull === 11 && r.data.d30.bear === 1 && r.data.series.length === 3, "심리: 30일 누적은 30일 안만, 추이는 120일");
  for (let i = 0; i < 5; i++) await call("POST", "/v1/sentiment/IONQ", { body: { v: "bull" }, ip: "72.0.0.9", dev: "dev_same_ip_" + i + "_".repeat(20) });
  r = await call("POST", "/v1/sentiment/IONQ", { body: { v: "bull" }, ip: "72.0.0.9", dev: "dev_same_ip_9" + "_".repeat(20) });
  check(r.status === 429, "심리: 한 네트워크에서 한 종목 하루 5표까지");
  r = await call("POST", "/v1/sentiment/IONQ", { body: { v: "bull" }, ip: "72.0.0.10", ua: "facebookexternalhit/1.1" });
  check(r.status === 403, "심리: 봇은 투표하지 못한다");
  check((await call("POST", "/v1/sentiment/IONQ", { body: { v: "moon" }, ip: "72.0.0.11" })).status === 400, "심리: 잘못된 값은 거절");
  r = await call("GET", "/v1/sentiment?t=rgti,IONQ,bad!!", { ip: "72.0.0.2" });
  check(r.data.items.RGTI.voted === "bull" && r.data.items.RGTI.d30.bull === 11 && r.data.items.IONQ.voted === null && r.data.items.IONQ.d30 === undefined && r.data.items.IONQ.n30 === 5 && !r.data.items["BAD!!"],
    "심리: 피드용 묶음 조회(투표한 종목만 비율)");
  await env.DB.prepare("INSERT INTO sent_daily (ticker, day, bull, bear) VALUES ('QBTS', ?, 1, 4), ('SOUN', ?, 0, 1)").bind(d(2), d(2)).run();
  r = await call("GET", "/v1/sentiment/top", { ip: "72.0.0.30" });
  check(r.status === 200 && r.data.top[0].t === "RGTI" && r.data.top[0].n === 12 && !r.data.top.some((x) => x.t === "SOUN")
    && r.data.bull[0].t === "IONQ" && r.data.bull[0].bull === 100 && r.data.bull.some((x) => x.t === "RGTI" && x.bull === 92)
    && r.data.bear.length === 1 && r.data.bear[0].t === "QBTS" && r.data.bear[0].bull === 20 && !JSON.stringify(r.data).includes("actor"),
    "심리 순위: 참여 많은 순·불리시·베어리시, 표본 적은 종목 제외, 합계만");
  check(/public/.test(r.headers.get("Cache-Control") || ""), "심리 순위: 공개 캐시");
  // 투표 상자만 떼어 공유·리포스트·인용
  const PV1 = await mkUser("pollA", "투표공유", "76.0.0.1"), PV2 = await mkUser("pollB", "투표팔로워", "76.0.0.2");
  await as(PV2, "POST", "/v1/follow", { uid: PV1.id });
  r = await as(PV1, "POST", "/v1/repost", { kind: "v", ref: "rgti" });
  check(r.data.reposted === true && r.data.count === 1, "투표 리포스트");
  r = await as(PV1, "GET", "/v1/sentiment/RGTI");
  check(r.data.rp && r.data.rp.n === 1 && r.data.rp.on === true, "투표 상자: 리포스트 수·내가 했는지");
  r = await as(PV2, "GET", "/v1/feed?tab=mix&limit=20");
  check((r.data.reposts || []).some((x) => x.type === "poll" && x.ticker === "RGTI" && x.rp.uid === PV1.id), "팔로워 피드에 리포스트한 투표");
  r = await as(PV1, "GET", "/v1/users/" + PV1.id);
  check((r.data.reposts || []).some((x) => x.kind === "v" && x.ticker === "RGTI"), "프로필 리포스트 탭에 투표");
  r = await as(PV1, "POST", "/v1/comments", { slug: "b-rgti", body: "저는 오른다에 한 표", quote: { kind: "v", ref: "RGTI", text: "" }, t: 5000 });
  check(r.data.ok && r.data.status === "ok", "투표 인용 글 올리기");
  r = await as(PV1, "GET", "/v1/users/" + PV1.id);
  check(r.data.items.some((x) => x.quote && x.quote.kind === "v" && x.quote.ref === "RGTI"), "인용 글에 투표 상자(kind v)");
  const badq = await as(PV2, "POST", "/v1/comments", { slug: "b-rgti", body: "잘못된 종목", quote: { kind: "v", ref: "bad!!", text: "" }, t: 5000 });
  check(badq.status === 400, "투표 인용: 잘못된 종목 거절");
  r = await as(PV1, "POST", "/v1/repost", { kind: "v", ref: "RGTI" });
  check(r.data.reposted === false && r.data.count === 0, "투표 리포스트 취소");
  const sv2 = await worker.fetch(new Request("https://api.drkimworld.com/s/v/rgti"), env); const sh = await sv2.text();
  check(sv2.status === 200 && sh.includes("$RGTI 오를까, 내릴까?") && sh.includes("/t/rgti/") && sh.includes("#sent-h") && sh.includes("og/b-rgti.png"), "투표 공유 미리보기(/s/v/티커)");
  // 리포트 업데이트 요청
  r = await call("GET", "/v1/requests/rgti", { ip: "77.0.0.1" });
  check(r.status === 200 && r.data.n === 0 && r.data.mine === false, "업데이트 요청: 처음엔 0");
  r = await call("POST", "/v1/requests/rgti", { body: {}, ip: "77.0.0.1" });
  check(r.data.n === 1 && r.data.mine === true && r.data.changed === "on", "업데이트 요청: 누르면 요청");
  await call("POST", "/v1/requests/RGTI", { body: {}, ip: "77.0.0.2" });
  await call("POST", "/v1/requests/IONQ", { body: {}, ip: "77.0.0.2" });
  r = await call("GET", "/v1/requests/RGTI", { ip: "77.0.0.3" });
  check(r.data.n === 2 && r.data.mine === false, "업데이트 요청: 여러 사람 합계, 내 요청 여부");
  r = await call("POST", "/v1/requests/RGTI", { body: {}, ip: "77.0.0.1" });
  check(r.data.n === 1 && r.data.mine === false && r.data.changed === "off", "업데이트 요청: 다시 누르면 취소");
  await env.DB.prepare("INSERT INTO upd_req (ticker, actor, ih, created) VALUES ('QBTS', 'old', 'x', ?)").bind(Date.now() - 40 * 864e5).run();
  r = await call("GET", "/v1/requests/top", { ip: "77.0.0.4" });
  check(r.data.items.length === 2 && r.data.items.every((x) => x.n === 1) && !r.data.items.some((x) => x.t === "QBTS") && !JSON.stringify(r.data).includes("actor"), "업데이트 요청 순위: 최근 30일만, 합계만");
  check((await call("POST", "/v1/requests/RGTI", { body: {}, ip: "77.0.0.5", ua: "facebookexternalhit/1.1" })).status === 403, "업데이트 요청: 봇 거절");
  // 최신 리포트 공개 후 7일 동안은 닫힘, 열린 뒤 요청만 센다(2026-10-30)
  r = await call("GET", "/v1/requests/MSTR", { ip: "77.0.0.6" });
  check(r.data.open === false && r.data.opens > Date.now(), "업데이트 요청: 공개 예약 리포트 전엔 닫힘 표시");
  r = await call("POST", "/v1/requests/MSTR", { body: {}, ip: "77.0.0.6" });
  check(r.status === 409 && r.data.error === "closed", "업데이트 요청: 닫힌 동안 요청 거절");
  await env.DB.prepare("INSERT INTO upd_req (ticker, actor, ih, created) VALUES ('RGTI', 'before-open', 'y', ?)").bind(Date.now() - 5 * 864e5).run();
  r = await call("GET", "/v1/requests/RGTI", { ip: "77.0.0.3" });
  check(r.data.open === true && r.data.n === 1, "업데이트 요청: 열리기 전 요청은 숫자에서 뺌");
  r = await call("GET", "/v1/requests/top", { ip: "77.0.0.7" });
  check((r.data.items.find((x) => x.t === "RGTI") || {}).n === 1, "업데이트 요청 순위: 열린 뒤 요청만");
  const ua0 = (await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" })).data.updReq;
  check(Array.isArray(ua0) && ua0.some((x) => x.ticker === "IONQ" && x.n === 1), "운영 통계: 업데이트 요청 종목별");
  const sv = (await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" })).data.sentiment;
  check(sv && sv.votes >= 7 && sv.voters >= 7 && sv.repeat >= 0 && sv.daily.length === 7 && sv.top.some((x) => x.ticker === "IONQ" && x.bull === 5), "운영 통계: 투자 심리 투표 참여(표·참여자·일별·종목별)");
}

{ // 검색 색인: API 응답은 noindex, api 주소 robots.txt는 공유 미리보기·프로필 사진만 허용
  const r1 = await worker.fetch(new Request("https://api.drkimworld.com/v1/health"), env);
  const r2 = await worker.fetch(new Request("https://api.drkimworld.com/robots.txt"), env); const t2 = await r2.text();
  check(r1.headers.get("X-Robots-Tag") === "noindex" && /Disallow: \//.test(t2) && t2.includes("Allow: /s/"), "검색 색인: API는 noindex, robots.txt는 /s/만 허용");
}
check(needsHold("문의 01012345678") && !needsHold("정부가 지분 10%를 샀다"), "보류 판정 규칙");
console.log("리포트 구간 통계");
// 리포트 구간별 도달·체류(0022): 정해진 코드만, 구간 초 합은 페이지 체류를 넘지 않음, 리포트가 아니면 안 쌓음
await call("POST", "/v1/hit", { body: { p: "/r/rgti-2026-10/", r: "youtube", s: 1, a: 50, rs: ["top", "ans", "p1", "hack"], sx: { top: 10, ans: 30, p1: 40, hack: 99 } }, ip: "93.0.0.8" });
await call("POST", "/v1/hit", { body: { p: "/", r: "youtube", s: 2, a: 20, rs: ["top"], sx: { top: 20 } }, ip: "93.0.0.8" });
const secRows = (await DB.prepare("SELECT sec, reach, secs FROM an_sec").all()).results;
check(secRows.length === 3 && !secRows.some((x) => x.sec === "hack"), "구간 코드는 정해진 것만, 리포트만");
check(secRows.reduce((t, x) => t + x.secs, 0) === 50 && secRows.find((x) => x.sec === "p1").secs === 10, "구간 초 합은 페이지 체류까지");
const anS = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
check(anS.data.sections.all.find((x) => x.sec === "ans").reach === 1 && anS.data.sections.byPath.length === 3, "통계에 구간 도달·체류");
console.log("애드핏 데일리 리포트 받기");
{
  const { createHash } = await import("node:crypto");
  env.ADFIT_KEY_SHA = createHash("sha256").update("af_test_key").digest("hex");
  const txt = "[카카오애드핏 데일리 리포트]\n\n▶︎ 조회일:  2026년 10월 27일 (Tue)\n\n✓ 예상 적립금 : 5원  (-60%)\n+ 요청수 : 354 (-5.93%)\n+ 노출수 : 75 (+29.31%)\n+ 렌더드 노출수 : 308 (+7.32%)\n+ 클릭수 : 0 (%)\n+ CTR : 0% (%) \n+ eCPM : 67원 (-106.9%) \n\nㅡ\n▶︎ 적립금 현황\n\n✓ 전체 예상 적립금 : 1,408원\n✓ 확정 적립금 :  0원";
  const r0 = await call("POST", "/v1/ingest/adfit?k=wrong", { body: { text: txt }, ip: "94.0.0.1" });
  check(r0.status === 401, "애드핏: 열쇠가 틀리면 거절");
  const r1 = await call("POST", "/v1/ingest/adfit?k=af_test_key", { body: { text: txt }, ip: "94.0.0.1" });
  check(r1.status === 200 && r1.data.day === "2026-10-27" && r1.data.earn === 5, "애드핏: 알림 글을 읽어 저장");
  const r2 = await call("POST", "/v1/ingest/adfit?k=af_test_key", { body: { text: txt.replace("5원  (-60%)", "6원") }, ip: "94.0.0.1" });
  const row = await DB.prepare("SELECT * FROM adfit_daily WHERE day = '2026-10-27'").first();
  check(r2.status === 200 && row.earn === 6 && row.impressions === 75 && row.rendered === 308 && row.cum_earn === 1408 && row.ecpm === 67, "애드핏: 같은 날은 고침, 숫자 쉼표·렌더드/노출 구분");
  const media = "[매체별 보고서 조회]\n\n📅 조회일: 10월 26일 (Mon)\n🏆 예상 적립금이 높은 상위 3개의 매체를 순차적으로 조회합니다.\n\n-\n🥇매체명 : 김박사 월드\n\n✓ 예상 적립금 : 8원  (+700%)\n+ 요청수 : 375 (+190.7%)\n+ 노출수 : 58 (+163.64%)\n+ 렌더드 노출수 : 287 (+173.33%)\n+ 클릭수 : 0 (%)\n+ CTR : 0% (%)\n+ eCPM : 138원 (+203.45%)";
  const rM = await call("POST", "/v1/ingest/adfit?k=af_test_key", { body: media, ip: "94.0.0.1" });
  check(rM.status === 200 && /^\d{4}-10-26$/.test(rM.data.day) && rM.data.earn === 8, "애드핏: 매체별 보고서(연도 없는 날짜)도 읽음");
  const r3 = await call("POST", "/v1/ingest/adfit?k=af_test_key", { body: { text: "아무 글" }, ip: "94.0.0.1" });
  check(r3.status === 400 && r3.data.message.includes("아무 글"), "애드핏: 형식이 아니면 거절(앞부분을 보여 줌)");
  check((await DB.prepare("SELECT COUNT(*) AS n FROM adfit_fail WHERE text NOT LIKE '[읽음%'").first()).n === 1, "애드핏: 못 읽은 글은 비공개 진단용으로 남김");
  const cut = txt.replace(/\n\+ 노출수[\s\S]*$/, "").replace("27일", "28일");
  const rC = await call("POST", "/v1/ingest/adfit?k=af_test_key", { body: { text: cut }, ip: "94.0.0.1" });
  check(rC.status === 200 && rC.data.day === "2026-10-28" && rC.data.earn === 5, "애드핏: 미리보기가 잘려 뒤 숫자가 없어도 받음");
  const anA = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
  check((anA.data.adfit || []).some((x) => x.day === "2026-10-27"), "통계에 애드핏 기록");
  const kNo = await call("POST", "/v1/admin/adfit-key", { ip: "94.0.0.2" });
  check(kNo.status === 403, "애드핏 열쇠: 운영자가 아니면 못 만듦");
  delete env.ADFIT_KEY_SHA;
  await DB.prepare("INSERT INTO adfit_keys (sha, created) VALUES (?, ?)").bind(createHash("sha256").update("af_made").digest("hex"), Date.now()).run();
  const r4 = await call("POST", "/v1/ingest/adfit?k=af_made", { body: { text: txt }, ip: "94.0.0.3" });
  check(r4.status === 200, "애드핏: 화면에서 만든 열쇠로도 받음");
  const imp = await call("POST", "/v1/admin/revenue-import", { auth: "Bearer adm", body: { adfit: [{ day: "2026-10-20", earn: "15", requests: "327", impressions: "58", rendered: "276", clicks: "0", ecpm: "259", cum_earn: "350", confirmed: "0" }], coupang: [{ day: "2026-10-27", clicks: 5, clicks_other: 5, orders: 2, gmv: 128700, commission: 3861, commission_other: 3861, click_addtags: "400:2;460:3" }] }, ip: "94.0.0.4" });
  check(imp.status === 200 && imp.data.n === 2, "수익 기록 넣기(관리 토큰)");
  const impNo = await call("POST", "/v1/admin/revenue-import", { body: { adfit: [] }, ip: "94.0.0.4" });
  check(impNo.status === 401, "수익 기록 넣기: 토큰 없으면 거절");
  const rev = await call("GET", "/v1/admin/revenue", { auth: "Bearer adm" });
  check(rev.status === 200 && rev.data.coupang[0].commission === 3861 && rev.data.adfit.some((x) => x.day === "2026-10-20" && x.cum_earn === 350), "수익 기록 보기");
  const revNo = await call("GET", "/v1/admin/revenue", { ip: "94.0.0.5" });
  check(revNo.status === 403, "수익 기록: 운영자 아니면 못 봄");
}
console.log("리포트에 질문하기");
{
  const { costUsd, ASK } = await import("../src/ask.js");
  check(ASK.paused === true, "질문하기: 운영자 지시로 잠정 중단(11-28)");
  ASK.paused = false; // 아래는 재개했을 때의 동작 시험
  let a = await call("GET", "/v1/ask");
  check(a.data.on === false, "질문하기: 키가 없으면 꺼짐");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "현금은 얼마인가요?" }, ip: "95.0.0.1" });
  check(a.status === 503 && a.data.error === "unavailable" && ASKED.calls.length === 0, "질문하기: 키가 없으면 unavailable, 외부 호출 없음");
  env.ANTHROPIC_API_KEY = "sk-test";
  a = await call("GET", "/v1/ask");
  check(a.data.on === true, "질문하기: 키가 있으면 켜짐");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "현금은 얼마인가요?" }, ip: "95.0.0.1", ua: "python-requests/2.31" });
  check(a.status === 403, "질문하기: 봇은 거절");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "가".repeat(301) }, ip: "95.0.0.1" });
  check(a.status === 400 && a.data.error === "long", "질문하기: 300자 넘으면 거절");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "현금은 얼마인가요?" }, ip: "95.0.0.1" });
  check(a.status === 200 && a.data.answer.includes("1부") && a.data.cached === false && a.data.left === 4, "질문하기: 리포트 근거 답, 남은 횟수");
  const sent = ASKED.calls[0];
  check(sent.headers["x-api-key"] === "sk-test" && sent.body.model === ASK.model && sent.body.system[1].text.includes("12억") && sent.body.system[1].cache_control, "질문하기: 리포트 본문을 시스템에 넣고 캐시 표시");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "  현금은   얼마인가요 " }, ip: "95.0.0.2" });
  check(a.status === 200 && a.data.cached === true && ASKED.calls.length === 1, "질문하기: 같은 리포트 같은 질문은 저장한 답");
  a = await call("POST", "/v1/ask", { body: { slug: "none-2026-01", q: "현금은 얼마인가요?" }, ip: "95.0.0.1" });
  check(a.status === 404, "질문하기: 없는 리포트는 거절");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "인공지능이세요?" }, ip: "95.0.0.3" });
  check(a.status === 200 && !/AI/.test(a.data.answer) && (await DB.prepare("SELECT COUNT(*) AS n FROM ask_cache WHERE q LIKE '%인공지능%'").first()).n === 0, "질문하기: 규칙 어긴 답은 바꾸고 저장 안 함");
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "고장 시험" }, ip: "95.0.0.4" });
  check(a.status === 502 && (await DB.prepare("SELECT n FROM rate WHERE k LIKE 'ask|%' ORDER BY n LIMIT 1").first()).n === 0, "질문하기: 외부 오류면 횟수 돌려줌");
  const nCalls = ASKED.calls.length;
  a = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "크레딧 없음 시험" }, ip: "95.0.0.8" });
  check(a.status === 503 && a.data.error === "unavailable", "질문하기: 크레딧이 없으면 unavailable");
  a = await call("GET", "/v1/ask");
  const a2 = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "그 뒤 다른 질문" }, ip: "95.0.0.9" });
  check(a.data.on === false && a2.status === 503 && ASKED.calls.length === nCalls + 1, "질문하기: 그 뒤 10분은 꺼짐(버튼 숨김, 외부 호출 안 함)");
  check(!(await DB.prepare("SELECT 1 AS x FROM ask_usage WHERE usd IS NULL").first()), "질문하기: 크레딧 오류는 비용 0");
  await DB.prepare("DELETE FROM rate WHERE k = 'askoff'").run();
  let last;
  for (let i = 0; i < 6; i++) { last = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: `질문 ${i}번 현금` }, ip: "95.0.0.5", dev: "askdev_" + "x".repeat(20) }); if (i % 3 === 2) await DB.prepare("DELETE FROM rate WHERE k LIKE 'askmin|%'").run(); }
  check(last.status === 429 && last.data.error === "limit", "질문하기: 한 사람 하루 5회");
  last = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "다른 IP 같은 기기" }, ip: "95.0.0.6", dev: "askdev_" + "x".repeat(20) });
  check(last.status === 429 && last.data.error === "limit", "질문하기: 같은 기기는 IP가 바뀌어도 5회");
  const day = (await DB.prepare("SELECT * FROM ask_usage").first());
  check(day.n >= 7 && day.hits === 1 && day.cache_w > 0 && day.usd > 0, "질문하기: 사용량 장부(토큰·달러)");
  await DB.prepare("UPDATE ask_usage SET usd = ?").bind(ASK.monthUsd).run();
  last = await call("POST", "/v1/ask", { body: { slug: "askt-2026-11", q: "예산 시험 질문" }, ip: "95.0.0.7" });
  check(last.status === 429 && last.data.error === "cap" && /한도가 찼습니다/.test(last.data.message), "질문하기: 월 예산이면 '오늘 질문 한도가 찼습니다'");
  check(Math.abs(costUsd({ input_tokens: 50000, output_tokens: 1000 }) - (50000 * 0.10 + 1000 * 0.50) / 1e6) < 1e-12 && Math.abs(costUsd({ input_tokens: 50000, cache_read_input_tokens: 60000 }) - 5 * (50000 + 6000) * 0.10 / 1e6) < 1e-9, "질문하기: 비용 계산(10만 토큰 넘으면 비싼 요금표)");
  const logs = (await DB.prepare("SELECT * FROM ask_log").all()).results;
  check(logs.length > 0 && !JSON.stringify(logs).includes("95.0.0"), "질문하기: 기록에 IP 원문 없음");
  await DB.prepare("UPDATE ask_log SET created = ?").bind(Date.now() - 31 * 864e5).run();
  const keepRandom = Math.random; Math.random = () => 0; await call("GET", "/v1/health"); Math.random = keepRandom;
  check((await DB.prepare("SELECT COUNT(*) AS n FROM ask_log").first()).n === 0, "질문하기: 30일 지난 질문은 지움");
  const an = await call("GET", "/v1/admin/analytics?days=7", { auth: "Bearer adm" });
  check(Array.isArray(an.data.ask) && an.data.ask[0].usd > 0 && !JSON.stringify(an.data.ask).includes("현금"), "질문하기: 운영 통계에 사용량(질문 원문 없음)");
  delete env.ANTHROPIC_API_KEY;
}
// 가족 앱 녹음 저장소로 넘기기: /storytime 떼고 STORYTIME 서비스로, 다른 경로는 영향 없음
{
  let seen = null;
  env.STORYTIME = { fetch: async r => { seen = new URL(r.url).pathname + new URL(r.url).search; return new Response("st"); } };
  const r1 = await worker.fetch(new Request("https://api.drkimworld.com/storytime/a/0123456789abcdef0123.bin?k=x"), env);
  check(await r1.text() === "st" && seen === "/a/0123456789abcdef0123.bin?k=x", "storytime: /storytime/… 는 녹음 저장소로 그대로 넘김");
  seen = null;
  await call("GET", "/v1/health");
  check(seen === null, "storytime: 다른 경로는 넘기지 않음");
  delete env.STORYTIME;
}
// 12-01 건강몰: 익명 댓글(h-…), 로그인 뒤 건강몰로 돌아가기, 인기, 내 기록(로그인만)
{
  console.log("건강몰");
  let r = await call("POST", "/v1/comments", { body: { slug: "h-omega3", nick: "", body: "뒷면 EPA+DHA 칸 찾았어요", t: 8000 }, ip: "90.0.0.1", origin: "https://health.drkimworld.com" });
  check(r.data.ok && r.data.status === "ok" && /^익명#/.test(r.data.nick), "건강몰 페이지 익명 댓글");
  r = await call("GET", "/v1/comments?slug=h-omega3", { ip: "90.0.0.2", origin: "https://health.drkimworld.com" });
  check(r.data.comments.length === 1 && r.headers.get("Access-Control-Allow-Origin") === "https://health.drkimworld.com", "건강몰에서 댓글 읽기");
  r = await call("GET", "/v1/hm/trending", { ip: "90.0.0.3" });
  check(r.status === 200 && Array.isArray(r.data.list) && r.data.list.some((x) => x.slug === "omega3" && x.comments === 1), "건강몰 인기(댓글 수 포함)");
  r = await call("GET", "/v1/hm/me", { ip: "90.0.0.4" });
  check(r.status === 401, "내 기록은 로그인한 회원만");
  const st = await call("GET", "/v1/auth/google/start?return=" + encodeURIComponent("https://health.drkimworld.com/guide/omega3/"), { ip: "90.0.0.5", dev: null });
  check(st.status === 302, "건강몰에서 로그인 시작");
  const bad = await call("GET", "/v1/auth/google/start?return=" + encodeURIComponent("https://evil.example/x"), { ip: "90.0.0.6", dev: null });
  check(bad.status === 302, "다른 사이트 주소는 무시(홈으로)");
  const L = await login("google", "hm-user-1", "90.0.0.7", "https://health.drkimworld.com/guide/omega3/");
  check(L.location.startsWith("https://health.drkimworld.com/guide/omega3/?login=ok"), "로그인 뒤 건강몰 그 페이지로 돌아옴");
  const H = { cookie: L.cookie, ip: "90.0.0.7", origin: "https://health.drkimworld.com" };
  r = await call("POST", "/v1/me", { ...H, body: { nick: "영양검산" } });
  check(r.data.ok && r.data.user.nick === "영양검산", "필명 정하기");
  r = await call("POST", "/v1/hm/me", { ...H, body: { ops: [{ op: "save", item: { k: "p1", t: "오메가3 1000", u: "https://link.coupang.com/a/x1", p: 19900, g: "omega3" } },
    { op: "hist", item: { k: "p2", t: "루테인", u: "https://link.coupang.com/a/x2" } }, { op: "save", item: { k: "bad", t: "x", u: "https://evil.example/" } }] } });
  check(r.data.saves.length === 1 && r.data.saves[0].p === 19900 && r.data.hist.length === 1, "저장·최근 본 것(다른 주소는 버림)");
  r = await call("POST", "/v1/comments", { ...H, body: { slug: "h-home", nick: "아무개", body: "로그인하면 필명으로", t: 8000 } });
  check(r.data.nick === "영양검산", "로그인하면 필명으로 댓글");
  r = await call("GET", "/v1/hm/admin?days=7", H);
  check(r.status === 403, "건강몰 관리는 운영자만");
  const uid = (await DB.prepare("SELECT id FROM users WHERE nick = ?").bind("영양검산").first()).id;
  await DB.prepare("INSERT INTO owners (uid) VALUES (?)").bind(uid).run();
  r = await call("GET", "/v1/hm/admin?days=7", H);
  check(r.status === 200 && r.data.members.n >= 1 && Array.isArray(r.data.channels) && r.data.comments.some((x) => x.slug === "h-home"), "운영자: 건강몰 트래픽·회원·댓글 요약");
  r = await call("GET", "/v1/me", H);
  check(r.data.user.owner === true, "내 정보에 운영자 표시");
}
// 12-02 Threads 정시 게시: KST 짝수 시 49분(하루 12칸) — KST 20:49 = UTC 11:49, KST 00:49 = UTC 15:49 참 / 홀수 시(댓글 확인 시간)·다른 분 거짓
{
  const at = (h, m) => Date.UTC(2026, 11, 1, h, m, 20);
  // 12-06: 매시 49분(하루 24칸) — 홀수 시(KST 07:49 = UTC 22:49)도 참
  if (!threadsSlot(at(11, 49)) || threadsSlot(at(11, 48)) || !threadsSlot(at(15, 49)) || !threadsSlot(at(22, 49)) || threadsSlot(at(11, 41))) { console.error("threadsSlot 틀림"); process.exit(1); }
  console.log("threadsSlot ok");
  // 12-01 블로그·인스타 카드·덕담 정시: KST 06:47 = UTC 21:47 블로그, 07:07 = UTC 22:07 덕담, 07:29 = UTC 22:29 카드
  const j = (h, m) => slotJobs(at(h, m)).map((x) => x.wf + ":" + JSON.stringify(x.inputs)).join(",");
  if (j(21, 47) !== 'blogger-health.yml:{"mode":"post"}' || j(22, 7) !== 'threads-health-kicks.yml:{"kick":"greet"}' ||
      j(22, 29) !== 'ig-reels.yml:{"tag":"hw-2026-11-20","mode":"post"}' || j(22, 30) !== "" || j(3, 5) !== "threads-health-inbox.yml:{}" || j(3, 15) !== 'health-comments.yml:{"mode":"run"}' || j(20, 31) !== "coupang-health-trends.yml:{}" || j(3, 41) !== 'post-picks-fill.yml:{"searches":"1"}' || j(3, 3) !== 'shop-images.yml:{"searches":"2"}' || j(12, 27) !== 'threads-health-kicks.yml:{"kick":"repost"}') { console.error("slotJobs 틀림", j(21, 47)); process.exit(1); }
  console.log("slotJobs ok");
}
console.log(fails ? `\n실패 ${fails}개` : "\n모두 통과");
process.exit(fails ? 1 : 0);

