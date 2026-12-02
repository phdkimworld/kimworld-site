// 김박사 건강몰 회원 기능(2026-12-01 운영자 "구글 로그인 넣어주고. 제품이나 컬럼 클릭 기록 및 저장 기능 앱 알림 기능등 넣어줘.
// 댓글도 달수 있게 해주고 여기저기. 관심 영양제 및 영양소 등 트렌딩 피쳐도 넣고" + "댓글은 익명도 되고 로그인 시 필명도 가능하게").
// 서버는 api.drkimworld.com(본 사이트와 같은 계정·쿠키). 비로그인은 이 브라우저(localStorage)에만, 로그인하면 계정에 저장(/v1/hm/me).
(function () {
  var API = 'https://api.drkimworld.com', E = window.hmEv || function () {};
  var ls = function (k, v) { try { if (v === undefined) return JSON.parse(localStorage.getItem(k) || 'null'); localStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } };
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var DEV = ls('hm_d');
  if (!DEV) { DEV = ''; var cs = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'; for (var i = 0; i < 32; i++) DEV += cs[Math.floor(Math.random() * cs.length)]; ls('hm_d', DEV); }
  var api = function (m, p, b) {
    p += (p.indexOf('?') < 0 ? '?' : '&') + 'd=' + DEV; // 익명 댓글·좋아요의 주인(이 기기)
    return fetch(API + p, { method: m, credentials: 'include', headers: b ? { 'Content-Type': 'application/json' } : {}, body: b ? JSON.stringify(b) : undefined })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) { d._s = r.status; return d; }); });
  };
  var ME = { loggedIn: false, user: null }, saves = ls('hm_saves') || [], hist = ls('hm_hist') || [];
  // 12-01 "네이버 카카오 로그인도 넣어": 로그인 버튼은 /me/ 로 모아 구글·카카오·네이버(서버가 켠 것만) 중 고르게, 끝나면 보던 페이지로
  var here = function () { var u = new URL(location.href); u.searchParams.delete('login'); u.searchParams.delete('back'); return u.href; };
  var loginUrl = function () { return '/me/?back=' + encodeURIComponent(here()); };
  var provUrl = function (pv) {
    var b = new URLSearchParams(location.search).get('back') || '';
    var ret = /^https:\/\/health\.drkimworld\.com\//.test(b) ? b : location.origin + '/me/';
    return API + '/v1/auth/' + pv + '/start?return=' + encodeURIComponent(ret);
  };
  var PV = { google: ['구글', '#fff', '#1f1f1f'], kakao: ['카카오', '#FEE500', '#191600'], naver: ['네이버', '#03C75A', '#fff'] };
  var pending = [];
  function sync(op, item) {
    if (op === 'save') saves = [item].concat(saves.filter(function (x) { return x.k !== item.k; })).slice(0, 100);
    if (op === 'unsave') saves = saves.filter(function (x) { return x.k !== item.k; });
    if (op === 'hist') hist = [item].concat(hist.filter(function (x) { return x.k !== item.k; })).slice(0, 50);
    ls('hm_saves', saves); ls('hm_hist', hist);
    if (ME.user) { pending.push({ op: op, item: item }); flush(); }
  }
  var ft = null;
  function flush() { clearTimeout(ft); ft = setTimeout(function () { var ops = pending.splice(0, 60); if (ops.length) api('POST', '/v1/hm/me', { ops: ops }).catch(function () {}); }, 400); }
  function cardItem(a) {
    var n = a.querySelector('.n'), pr = a.querySelector('.pr'), im = a.querySelector('img'), row = a.closest('[data-g]'), gd = a.closest('.grid');
    var g = (row && row.dataset.g) || ((gd && gd.dataset.sub) || '').replace(/^[a-z]-/, '');
    return { k: a.href, t: n ? n.textContent.trim().slice(0, 120) : '', u: a.href, i: im ? im.src : '', p: pr ? parseInt(pr.textContent.replace(/[^0-9]/g, ''), 10) || 0 : 0, g: /^[a-z0-9-]{0,30}$/.test(g) ? g : '' };
  }
  function isSaved(k) { return saves.some(function (x) { return x.k === k; }); }
  // ---------- 상품 카드: 저장(♡)·클릭 기록 ----------
  function decorate() {
    document.querySelectorAll('a.card').forEach(function (a) {
      if (a.dataset.hmd) return; a.dataset.hmd = 1;
      var b = document.createElement('button'); b.type = 'button'; b.className = 'sv'; b.setAttribute('aria-label', '저장');
      var paint = function () { var on = isSaved(a.href); b.textContent = on ? '♥' : '♡'; b.classList.toggle('on', on); };
      paint();
      b.addEventListener('click', function (e) {
        e.preventDefault(); e.stopPropagation();
        var it = cardItem(a), on = isSaved(it.k); sync(on ? 'unsave' : 'save', it); paint(); E(on ? 'unsave' : 'save', it.g);
        toast(on ? '저장을 뺐습니다' : '저장했습니다 · 내 목록에서 볼 수 있어요');
      });
      (a.querySelector('.im') || a).appendChild(b);
      a.addEventListener('click', function () { sync('hist', cardItem(a)); });
    });
  }
  // 성분 가이드를 본 것도 최근 기록에(컬럼)
  var gm = /^\/guide\/([a-z0-9-]+)\/$/.exec(location.pathname);
  if (gm) { var h1 = document.querySelector('h1'); sync('hist', { k: location.origin + location.pathname, t: (h1 ? h1.firstChild.textContent.trim() : gm[1]) + ' 가이드', u: location.origin + location.pathname, i: '', p: 0, g: gm[1] }); }
  // 12-02 운영자 "쓰레드 스토리 랜딩 페이지 자체 저거를 저장하고 공유하는 기능": 글 맞춤 페이지(/p/) 자체를 내 목록에 저장(제품 ♡와 같은 장부)
  var pbs = document.querySelectorAll('.shr .s5');
  if (pbs.length) {
    var pit = { k: location.origin + location.pathname, t: ('글: ' + ((document.querySelector('.sq') || document.querySelector('.pt') || {}).textContent || document.title)).replace(/광고\s*$/, '').trim().slice(0, 110), u: location.origin + location.pathname, i: '', p: 0, g: '' };
    var ppaint = function () { var on = isSaved(pit.k); pbs.forEach(function (b) { b.textContent = on ? '★ 저장됨' : '☆ 이 글 저장'; b.classList.toggle('ok', on); }); };
    ppaint(); window.hmPagePaint = ppaint;
    pbs.forEach(function (b) { b.onclick = function () { var on = isSaved(pit.k); sync(on ? 'unsave' : 'save', pit); ppaint(); E(on ? 'unsave-page' : 'save-page', location.pathname.split('/')[2] || ''); toast(on ? '저장을 뺐습니다' : '저장했습니다 · 내 목록에서 다시 볼 수 있어요'); }; });
  }
  var tw = null;
  function toast(m) {
    if (!tw) { tw = document.createElement('div'); tw.className = 'hmt'; document.body.appendChild(tw); }
    tw.textContent = m; tw.classList.add('on'); clearTimeout(tw._t); tw._t = setTimeout(function () { tw.classList.remove('on'); }, 2200);
  }
  // ---------- 성분별 주안점 정렬(홈 설문 3번·가이드 정렬 줄 같이 씀) ----------
  // mode: 'per' 1알당 값, 'rk' 로켓배송, 그 밖은 상품명 정규식 → 맞는 제품 위로(그 안에서 1알당 값 순). 맞은 개수를 돌려준다
  window.hmFocusSort = function (G, mode) {
    var cs = [].slice.call(G.children), re = null, n = 0;
    if (mode !== 'per' && mode !== 'rk') { try { re = new RegExp(mode, 'i'); } catch (e) { re = null; } }
    var per = function (c) { return +c.dataset.per || 1e9; }, nm = function (c) { var x = c.querySelector('.n'); return x ? x.textContent : ''; };
    var hit = function (c) { return re && re.test(nm(c)) ? 1 : 0; };
    cs.forEach(function (c) { c.classList.remove('hide'); if (hit(c)) n++; c.classList.toggle('fhit', !!hit(c)); });
    cs.sort(function (a, b) { if (mode === 'rk') return (+b.dataset.rk) - (+a.dataset.rk) || per(a) - per(b); if (re) return hit(b) - hit(a) || per(a) - per(b); return per(a) - per(b); })
      .forEach(function (c) { G.appendChild(c); });
    return n;
  };
  (function () {
    var m = /^\/guide\/([a-z0-9-]+)\/$/.exec(location.pathname), bar = document.querySelector('.sortbar'), L = m && (window.HMF || {})[m[1]];
    if (!bar || !L) return;
    var G = document.querySelector('.grid[data-sub^="g-"]'), note = document.createElement('p'); note.className = 'fnote';
    L.slice().reverse().forEach(function (x) {
      var b = document.createElement('button'); b.type = 'button'; b.textContent = x.l; b.title = x.d;
      b.addEventListener('click', function () {
        bar.querySelectorAll('button').forEach(function (y) { y.classList.toggle('on', y === b); });
        var n = window.hmFocusSort(G, x.re); E('focus', m[1] + ':' + x.l);
        note.textContent = x.d + ' · ' + (n ? '이름에 표기된 제품 ' + n + '개를 위로(그 안에서 1알당 값 순)' : '이름에 표기된 제품이 아직 없어 1알당 값 순') + '. 정확한 함량은 상품 페이지 표시사항에서 확인하세요.';
      });
      bar.insertBefore(b, bar.firstChild.nextSibling);
    });
    bar.parentNode.insertBefore(note, bar.nextSibling);
  })();
  // ---------- 계정(머리글) ----------
  function head() {
    // 12-01 "레이아웃이 왜 이래": 메뉴 줄 끝에 붙여 두 줄로 밀리던 것 → 로고 줄 오른쪽 작은 칸으로
    var nav = document.querySelector('header .top') || document.querySelector('header nav');
    if (!nav || document.getElementById('hm-acct')) return;
    var a = document.createElement('a'); a.id = 'hm-acct'; a.href = '/me/';
    a.textContent = ME.user ? ME.user.nick : '내 목록'; a.title = '내 목록';
    nav.appendChild(a);
    if (ME.user && ME.user.owner) { var ad = document.createElement('a'); ad.id = 'hm-admin'; ad.href = '/admin/'; ad.textContent = '관리'; nav.appendChild(ad); }
    if (!ME.loggedIn) {
      var l = document.createElement('a'); l.id = 'hm-login'; l.href = loginUrl(); l.textContent = '로그인';
      l.addEventListener('click', function () { E('login-start'); });
      nav.appendChild(l);
    }
  }
  // ---------- 인기 성분 ----------
  function trending() {
    var box = document.getElementById('hm-trend'); if (!box) return;
    fetch(API + '/v1/hm/trending').then(function (r) { return r.json(); }).then(function (d) {
      var L = (d.list || []).filter(function (x) { return (window.HMG || {})[x.slug]; }).slice(0, 6);
      if (!L.length) return;
      var nm = function (s) { return (window.HMG || {})[s] || s; };
      box.innerHTML = '<h2 class="sec">지금 많이 보는 성분<small>최근 7일 조회·클릭·댓글</small></h2><ol class="trd">' + L.map(function (x, i) {
        return '<li><a href="/guide/' + esc(x.slug) + '/" data-t="' + esc(x.slug) + '"><b>' + (i + 1) + '</b>' + esc(nm(x.slug)) + '<small>' + (x.comments ? '댓글 ' + x.comments + ' · ' : '') + '조회 ' + x.views + '</small></a></li>';
      }).join('') + '</ol>';
      box.hidden = false;
      box.querySelectorAll('a').forEach(function (a) { a.addEventListener('click', function () { E('trend-click', a.dataset.t); }); });
    }).catch(function () {});
  }
  // ---------- 댓글(익명 가능, 로그인하면 필명) ----------
  function ago(t) { var s = (Date.now() - t) / 1000; return s < 60 ? '방금' : s < 3600 ? Math.floor(s / 60) + '분 전' : s < 86400 ? Math.floor(s / 3600) + '시간 전' : Math.floor(s / 86400) + '일 전'; }
  function comments(box) {
    var slug = box.dataset.slug, t0 = 0, liked = {};
    box.innerHTML = '<h2 id="cm">댓글<small>익명으로도 쓸 수 있어요 · 로그인하면 필명으로</small></h2><form class="cmf"><input name="website" tabindex="-1" autocomplete="off" class="hp">'
      + '<div class="cmn"></div><textarea name="body" rows="3" maxlength="500" placeholder="궁금한 점, 드셔 본 제품 뒷면 숫자 등을 남겨 주세요. 연락처·홍보 링크는 게시되지 않아요."></textarea>'
      + '<button type="submit">올리기</button><p class="cmm"></p></form><ul class="cml"></ul>';
    var f = box.querySelector('form'), ul = box.querySelector('.cml'), msg = box.querySelector('.cmm'), nn = box.querySelector('.cmn');
    var who = function () {
      nn.innerHTML = ME.user ? '<span>필명 <b>' + esc(ME.user.nick) + '</b>(으)로 씁니다</span>'
        : '<input name="nick" maxlength="12" placeholder="이름(비우면 익명)"> <a href="' + loginUrl() + '">로그인하고 필명으로 쓰기</a>';
    };
    who(); box._who = who;
    f.body.addEventListener('focus', function () { if (!t0) t0 = Date.now(); });
    var load = function () {
      api('GET', '/v1/comments?slug=' + encodeURIComponent(slug)).then(function (d) {
        (d.liked || []).forEach(function (id) { liked[id] = 1; });
        var cs = (d.comments || []).filter(function (c) { return !c.parent; });
        ul.innerHTML = cs.length ? cs.map(function (c) {
          return '<li id="c' + c.id + '"><p class="cmh"><b>' + esc(c.nick) + '</b> <small>' + ago(c.created) + '</small></p><p class="cmb">' + esc(c.body) + '</p>'
            + '<button type="button" class="lk' + (liked[c.id] ? ' on' : '') + '" data-id="' + c.id + '">♥ ' + (c.likes || 0) + '</button></li>';
        }).join('') : '<li class="empty">첫 댓글을 남겨 주세요.</li>';
        ul.querySelectorAll('.lk').forEach(function (b) {
          b.addEventListener('click', function () {
            api('POST', '/v1/comments/' + b.dataset.id + '/like', {}).then(function (r) {
              if (r.error) { toast(r.message || '좋아요를 누를 수 없어요'); return; }
              b.classList.toggle('on', !!r.liked); b.textContent = '♥ ' + (r.likes != null ? r.likes : '');
            });
          });
        });
        if (location.hash && /^#c\d+$/.test(location.hash)) { var el = document.querySelector(location.hash); if (el) el.scrollIntoView(); }
      }).catch(function () {});
    };
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var body = f.body.value.trim(); if (body.length < 2) { msg.textContent = '두 글자 이상 써 주세요.'; return; }
      var b = { slug: slug, body: body, t: t0 ? Date.now() - t0 : 0, website: f.website.value };
      if (f.nick) b.nick = f.nick.value.trim();
      f.querySelector('button').disabled = true;
      api('POST', '/v1/comments', b).then(function (r) {
        f.querySelector('button').disabled = false;
        if (r.error) { msg.textContent = r.message || '올리지 못했어요. 잠시 뒤 다시 해 주세요.'; return; }
        msg.textContent = r.message || ''; f.body.value = ''; t0 = 0; E('comment', slug); load();
      }).catch(function () { f.querySelector('button').disabled = false; msg.textContent = '연결이 불안정해요.'; });
    });
    load();
  }
  // ---------- 내 목록(/me/) ----------
  function list(items, empty) {
    if (!items.length) return '<p class="empty">' + empty + '</p>';
    return '<ul class="mel">' + items.map(function (x) {
      return '<li><a href="' + esc(x.u) + '"' + (/coupang/.test(x.u) ? ' rel="sponsored nofollow noopener" target="_blank"' : '') + '>'
        + (x.i ? '<img src="' + esc(x.i) + '" alt="" loading="lazy" referrerpolicy="no-referrer">' : '<span class="ph"></span>')
        + '<span><b>' + esc(x.t) + '</b>' + (x.p ? '<small>' + x.p.toLocaleString() + '원(저장할 때)</small>' : '') + '</span></a>'
        + (x.k && (/coupang/.test(x.u) || /health\.drkimworld\.com\/p\//.test(x.u)) ? '<button type="button" class="rm" data-k="' + esc(x.k) + '">빼기</button>' : '') + '</li>';
    }).join('') + '</ul>';
  }
  function mepage() {
    var box = document.getElementById('hm-mepage'); if (!box) return;
    var pvs = (ME.providers && ME.providers.length ? ME.providers : ['google']);
    var acct = !ME.loggedIn ? '<p>로그인하면 저장한 제품과 최근 본 것이 다른 기기에서도 이어지고, 내 댓글에 답글이 달리면 알림을 받을 수 있어요.</p><div class="lgb">'
        + pvs.map(function (pv) { var x = PV[pv] || [pv, '#fff', '#111']; return '<a class="lg lg-' + pv + '" data-pv="' + pv + '" style="background:' + x[1] + ';color:' + x[2] + '" href="' + provUrl(pv) + '">' + x[0] + '로 로그인</a>'; }).join('') + '</div>'
      : !ME.user ? '<p>필명을 정하면 댓글에 그 이름으로 표시됩니다(14일에 한 번 바꿀 수 있어요).</p><form class="nk"><input name="nick" maxlength="12" placeholder="필명 2~12자"><button>정하기</button><button type="button" class="au">자동으로 정하기</button><p class="cmm"></p></form>'
      : '<p>필명 <b>' + esc(ME.user.nick) + '</b> · <a href="https://drkimworld.com/settings/">필명 바꾸기</a> · <a href="#" class="lo">로그아웃</a></p>'
        + '<p><button type="button" class="btn pu">답글 알림 켜기</button> <small class="pum"></small></p>';
    box.innerHTML = '<h1 class="t">내 목록</h1><section class="me-a">' + acct + '</section>'
      + '<h2>저장한 제품·글 <small>' + saves.length + '개</small></h2>' + list(saves, '제품 카드의 ♡나 글 페이지의 ☆ 이 글 저장을 누르면 여기에 모입니다.')
      + '<h2>최근 본 것 <small>' + hist.length + '개</small> <button type="button" class="clr">지우기</button></h2>' + list(hist, '본 제품과 성분 가이드가 여기에 남습니다.')
      + '<div id="hm-trend" data-all="1" hidden></div>';
    box.querySelectorAll('.lg').forEach(function (a) { a.addEventListener('click', function () { E('login-start', a.dataset.pv); }); });
    box.querySelectorAll('.rm').forEach(function (b) { b.onclick = function () { var it = saves.filter(function (x) { return x.k === b.dataset.k; })[0]; if (it) sync('unsave', it); mepage(); }; });
    var clr = box.querySelector('.clr'); if (clr) clr.onclick = function () { hist = []; ls('hm_hist', hist); if (ME.user) api('POST', '/v1/hm/me', { clearHist: true }); mepage(); };
    var nk = box.querySelector('form.nk');
    if (nk) {
      var setNick = function (b) { api('POST', '/v1/me', b).then(function (r) { if (r.error) { nk.querySelector('.cmm').textContent = r.message || '정하지 못했어요.'; return; } E('signup'); var bk = new URLSearchParams(location.search).get('back') || ''; if (/^https:\/\/health\.drkimworld\.com\//.test(bk)) { location.href = bk; return; } boot(); }); };
      nk.addEventListener('submit', function (e) { e.preventDefault(); setNick({ nick: nk.nick.value.trim() }); });
      nk.querySelector('.au').onclick = function () { setNick({ auto: true }); };
    }
    var lo = box.querySelector('.lo'); if (lo) lo.onclick = function (e) { e.preventDefault(); api('POST', '/v1/auth/logout', {}).then(function () { location.reload(); }); };
    var pu = box.querySelector('.pu'); if (pu) pu.onclick = function () { pushOn(box.querySelector('.pum')); };
    trending();
  }
  // ---------- 앱 알림(웹 푸시) ----------
  function b64(s) { var p = '='.repeat((4 - s.length % 4) % 4), r = atob((s + p).replace(/-/g, '+').replace(/_/g, '/')), o = new Uint8Array(r.length); for (var i = 0; i < r.length; i++) o[i] = r.charCodeAt(i); return o; }
  function pushOn(m) {
    if (!('serviceWorker' in navigator) || !('PushManager' in window)) { m.textContent = /iPhone|iPad/.test(navigator.userAgent) ? '아이폰은 홈 화면에 추가한 앱에서 알림을 켤 수 있어요.' : '이 브라우저는 알림을 지원하지 않아요.'; return; }
    Notification.requestPermission().then(function (pm) {
      if (pm !== 'granted') { m.textContent = '알림 권한이 꺼져 있어요. 브라우저 설정에서 허용해 주세요.'; return; }
      return Promise.all([navigator.serviceWorker.ready, api('GET', '/v1/push/key')]).then(function (x) {
        return x[0].pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(x[1].key) });
      }).then(function (s) { return api('POST', '/v1/push/subscribe', { sub: s.toJSON(), tz: -new Date().getTimezoneOffset() }); })
        .then(function (r) { m.textContent = r.error ? (r.message || '켜지 못했어요.') : '켜졌어요. 내 댓글에 답글·좋아요가 오면 알려 드려요.'; if (!r.error) { E('push_on'); api('POST', '/v1/push/test', {}); } });
    }).catch(function () { m.textContent = '켜지 못했어요. 잠시 뒤 다시 해 주세요.'; });
  }
  // ---------- 시작 ----------
  function boot() {
    // 12-01 운영자 "네이버 안나와. 해결해": 서버는 NAVER_LIVE 가 아니면 네이버를 숨김 → 건강몰은 nt=1 로 네이버 버튼도 받는다(네이버 앱 검수 전이면 등록된 계정만 로그인됨)
    api('GET', '/v1/me?nt=1').then(function (d) {
      ME = { loggedIn: !!d.loggedIn, user: d.user || null, providers: d.providers || [] };
      var a = document.getElementById('hm-acct'); if (a) a.remove(); var l = document.getElementById('hm-login'); if (l) l.remove();
      head();
      document.querySelectorAll('section.cm').forEach(function (b) { if (b._who) b._who(); });
      if (/[?&]login=ok/.test(location.search)) { E('login-ok'); if (ME.loggedIn && !ME.user && location.pathname !== '/me/') { location.href = '/me/?setup=1&back=' + encodeURIComponent(here()); return; } }
      if (ME.user) {
        // 이 기기에만 있던 저장·기록을 계정으로 합친 뒤 계정 것을 쓴다
        var ops = saves.map(function (x) { return { op: 'save', item: x }; }).concat(hist.slice(0, 20).reverse().map(function (x) { return { op: 'hist', item: x }; }));
        api('POST', '/v1/hm/me', { ops: ops.slice(0, 60) }).then(function (r) {
          if (r.saves) { saves = r.saves; hist = r.hist; ls('hm_saves', saves); ls('hm_hist', hist); document.querySelectorAll('a.card').forEach(function (a) { var b = a.querySelector('.sv'); if (b) { var on = isSaved(a.href); b.textContent = on ? '♥' : '♡'; b.classList.toggle('on', on); } }); if (window.hmPagePaint) window.hmPagePaint(); }
          mepage();
        });
      } else mepage();
    }).catch(function () { head(); mepage(); });
  }
  decorate(); head(); trending();
  document.querySelectorAll('section.cm[data-slug]').forEach(comments);
  boot();
})();
