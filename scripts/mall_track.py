"""김박사 건강몰 방문·클릭 추적 스크립트(김박사 몰은 scripts/mall_build.py TRACK → /v1/mall 이 맡는다, 2026-11-20 운영자 "몰 페이지 트래픽좀 다각화해서 체계적으로 잘 추적해서 저장해놓고 인사이트로 활용해").

내부 방문 제외(2026-11-29): 한 번 ?notrack=1 로 열면 그 브라우저는 집계 안 함(?notrack=0 으로 해제).
페이지를 떠날 때(숨겨질 때) 워커 /v1/mhit 로 한 번 보낸다(sendBeacon, text/plain → CORS 사전 요청 없음). 쿠키·개인 식별값 없음, sessionStorage 만.
- 유입 채널(세션 첫 페이지에서 정하고 세션 동안 유지): utm_source 우선, 없으면 리퍼러 호스트로
  search(구글·네이버·다음·빙…) · ai(챗GPT·퍼플렉시티·제미나이…) · youtube · social(Threads·인스타·페북·X) · messenger(카톡·텔레그램)
  · community(블로그·카페·커뮤니티) · email · internal(drkimworld.com·다른 몰) · referral · direct
- 세부 출처(sd): utm_source 또는 리퍼러 호스트, 캠페인(c): utm_campaign[.utm_medium]
- 사람 단위 쿠팡 클릭(u, 12-08 운영자 "사이트 클릭수와 실제 쿠파스 집계 클릭수가 왜 이렇게 달라" → "둘다해"): 한 세션(탭)에서 처음 누른 쿠팡 클릭만 1 — 쿠팡 집계와 같은 기준으로 비교(hm_acq.uclicks)
- 클릭(k): 바깥으로 나가는 링크만 — coupang(쿠팡) · guide(건강몰 가이드) · youtube · site(본 사이트) · mall(다른 몰) · other.
  sub = 링크가 들어 있는 가장 가까운 [data-sub] 의 값(진열 '자리': deals·rank·c-food·g-omega3 …). 없으면 '-'
- 참여(en): 세션 누적 15초 이상 또는 스크롤 50% 이상이 처음 된 페이지에서 한 번
- 시청자 프로필(pf, 2026-11-24): 세션 첫 페이지의 aud= 값(health.yaml profiles 코드), 없으면 utm_campaign 의 영상 slug(-long/-short 뗌)를
  profile_map 으로 바꾼 값, 모르면 '-'. 세션 동안 유지. <html data-pf> 로 화면(프로필 상자)에 알려 준다.
  쿠팡 링크를 누르는 순간 하위 ID 뒤에 p<코드>를 붙인다(hmomega → hmomegapblood): 쿠팡 실적에서 프로필별 주문을 본다.
- 브랜드(12-03 운영자 "제품 브랜드 별로도 전환 트랙킹해"): 쿠팡 클릭에 제품 카드의 data-br, 페이지뷰마다 한 번 bs = 그 페이지에 보인 브랜드 목록 → 워커 hm_brand(노출·클릭)
- 쿠팡이 실제로 열렸는지(12-23): ui 의 cp-go-* (누른 뒤 화면을 떠남) · cp-stay-* (4초 뒤에도 그대로)
  · 앱 밖으로 못 넘기면(cp-fb-*) 안내창: cp-copy 링크 복사 · cp-re 다시 넘기기 · cp-in 여기서 열기(12-25) · cp-no 닫기 · cp-late 단추를 안 누르고 20초 안에 화면을 떠남(2027-01-02)
- 화면 안 행동(k=ui): window.hmEv('<이름>') — 프로필 상자·자가 점검·정렬 버튼(sub = 이름)
채널에서 몰로 보내는 링크는 utm 규칙을 따른다: ?utm_source=<채널>&utm_medium=<자리>&utm_campaign=<주제>
  네이버 블로그(12-23 운영자): utm_source=naver-blog&utm_medium=blog&utm_campaign=<글 slug>. medium 을 blog 로 두어 Threads 글 성적(.reply·.post)과 안 섞이게
  (예: youtube·pinned·omega3-long / threads·post·omega3 / telegram·report·nvda / site·footer·mall)
"""
from __future__ import annotations

API = "https://api.drkimworld.com/v1/mhit"

_JS = r"""<script>(function(){try{try{if(/[?&]notrack=1/.test(location.search))localStorage.setItem('hm_nt','1');if(/[?&]notrack=0/.test(location.search))localStorage.removeItem('hm_nt');if(localStorage.getItem('hm_nt'))return}catch(e){}var SITE='__SITE__',API='__API__',ss=window.sessionStorage,t0=Date.now(),vis=0,last=document.hidden?0:t0,sc=0,ks=[],sent=0,BS=0,U=0;
var PATH=location.pathname.replace(/index\.html$/,'');var n=+(ss.getItem('mk_n')||0)+1;ss.setItem('mk_n',n);
function cls(h){h=(h||'').toLowerCase();if(!h)return 'direct';if(/(^|\.)(blog|cafe)\.naver\./.test(h))return 'community';
if(/(^|\.)(google|naver|daum|bing|yahoo|yandex|duckduckgo|zum|ecosia|nate)\./.test(h)&&!/mail\./.test(h))return 'search';
if(/(chatgpt|openai|perplexity|gemini|copilot|claude|wrtn|you\.com)/.test(h))return 'ai';
if(/(youtube|youtu\.be)/.test(h))return 'youtube';
if(/(threads|instagram|facebook|fb\.|t\.co|twitter|x\.com|tiktok|linkedin)/.test(h))return 'social';
if(/(kakao|telegram|t\.me|line\.me|band\.us)/.test(h))return 'messenger';
if(/(blogger|blogspot|blog\.naver|tistory|cafe\.|dcinside|clien|fmkorea|ppomppu|reddit|theqoo|instiz)/.test(h))return 'community';
if(/mail/.test(h))return 'email';if(/drkimworld\.com$/.test(h))return 'internal';return 'referral';}
var S=null;try{S=JSON.parse(ss.getItem('mk_src')||'null')}catch(e){}
if(!S){var u=new URLSearchParams(location.search),us=(u.get('utm_source')||'').toLowerCase(),um=(u.get('utm_medium')||'').toLowerCase(),uc=(u.get('utm_campaign')||'').toLowerCase(),rh='';
// Threads 링크 답글의 짧은 주소 /p/<글>/?t = utm_source=threads&utm_medium=reply&utm_campaign=<글>(12-24, 긴 주소가 접히는 것 줄이기)
if(!us&&(u.has('t')||/(^|\.)threads\.(com|net)$/.test((function(){try{return new URL(document.referrer).hostname}catch(e){return ''}})()))){var tp=/^\/p\/([a-z0-9-]+)\/?$/.exec(location.pathname);if(tp){us='threads';um='reply';uc=tp[1]}}
try{rh=document.referrer?new URL(document.referrer).hostname.replace(/^(www|m)\./,''):''}catch(e){}
// 블로거 글을 네이버로 그대로 옮긴 글(12-23 운영자): 링크에 blogger 표시가 남아도 네이버 블로그·네이버 앱에서 눌렀으면 naver-blog
if(us==='blogger'&&(rh==='blog.naver.com'||/NAVER\(inapp/i.test(navigator.userAgent)))us='naver-blog';
if(us?/^(m\.)?blog\.naver(\.com)?$|^naver[-_.]?blog$/.test(us):rh==='blog.naver.com')us=us?'naver-blog':'',rh='naver-blog';
var ch;if(us==='naver-blog'||(!us&&rh==='naver-blog'))ch='community';else if(us){ch=/^(yt|youtube)$/.test(us)?'youtube':/^(threads|ig|instagram|fb|facebook|x|twitter|tiktok)$/.test(us)?'social':/^(telegram|tg|kakao|kakaotalk|band)$/.test(us)?'messenger':/^(blogger|blog|tistory|cafe|community)$/.test(us)?'community':/^(site|drkimworld|mall|health)$/.test(us)?'internal':/^(email|newsletter|mail)$/.test(us)?'email':/^(google|naver|daum|bing)$/.test(us)?'search':/^(chatgpt|perplexity|gemini|ai)$/.test(us)?'ai':cls(us+'.');if(ch==='direct')ch='referral';}
else ch=cls(rh);
var au=(u.get('aud')||'').toLowerCase(),PF=__PF__,PM=__PM__,pf=PF.indexOf(au)>=0?au:(PM[uc.replace(/-(long|short)$/,'')]||'-');
S={ch:ch,sd:(us||rh||ch).replace(/[^a-z0-9.-]/g,'').slice(0,40)||ch,c:(uc?uc+(um?'.'+um:''):'').slice(0,60),lp:PATH,pf:pf};ss.setItem('mk_src',JSON.stringify(S));}
// 2027-01-02 영상·블로그에서 온 분에게 'Threads 글에서'라고 나오던 것
if(S.sd!=='threads'){var pk=function(){var e=document.querySelector('.pk0');if(e&&/^Threads 글/.test(e.textContent))e.textContent='글과 영상에서 말씀드린 기준'};if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',pk);else pk()}
var PFX=S.pf||'-';document.documentElement.setAttribute('data-pf',PFX);
window.hmEv=function(x){x=String(x||'').toLowerCase().replace(/[^a-z0-9_-]/g,'').slice(0,30);if(x&&ks.length<10)ks.push({k:'ui',sub:x})};
// 12-23 운영자 "웹페이지 클릭이 쿠팡 클릭으로 연결되는 비율이 너무 낮아": 앱 안 브라우저(Threads 등)에서는 새 창 대신 같은 창으로 열고,
// 누른 뒤 4초 안에 화면을 떠났으면 cp-go, 그대로면 cp-stay 를 남긴다(뒤 글자: a·i·o = 안드로이드·아이폰·그 밖, i 가 더 붙으면 앱 안 브라우저). 자동으로 쿠팡을 여는 일은 하지 않는다
var UA=navigator.userAgent||'',IA=/KAKAOTALK|Instagram|FBAN|FBAV|Barcelona|Threads|NAVER|Line\/|DaumApps|everytimeApp|; wv\)/.test(UA),OSN=(/Android/.test(UA)?'a':/iPhone|iPad|iPod/.test(UA)||/Macintosh/.test(UA)&&navigator.maxTouchPoints>1?'i':'o')+(IA?'i':''),CT=0,CX=0,FX=0,LT=0;
var CM='',APP=/Barcelona|Threads/.test(UA)?'t':/Instagram/.test(UA)?'g':/FBAN|FBAV|FB_IAB|IABMV/.test(UA)?'f':'';
// 안내창이 뜬 뒤 단추를 안 눌렀는데 화면을 떠나면 cp-late(2027-01-02): 크롬이 늦게 열린 것과 앱을 그냥 닫은 것이 섞여 있어 cp-go 와 따로 센다
function gone(){clearTimeout(FX);if(LT&&!CT){if(Date.now()-LT<20000)hmEv('cp-late-'+OSN);LT=0}if(CT){CT=0;clearTimeout(CX);hmEv('cp-go-'+OSN+CM)}}
// 안내창: 다시 넘기기(cp-re) · 링크 복사(cp-copy) · 여기서 열기(cp-in). 쿠팡은 손님이 누를 때만 열린다
function leave(ev,m){LT=0;CM=m||'';hmEv(ev+'-'+OSN);CT=Date.now();clearTimeout(CX);CX=setTimeout(function(){if(CT&&!document.hidden)hmEv('cp-stay-'+OSN);CT=0},4000)}
function safari(u){return u.replace(/^https?:/,'x-safari-https:')}
function cpSheet(hu){CT=0;LT=Date.now();clearTimeout(CX);var o=document.getElementById('cpsh');if(o)o.remove();o=document.createElement('div');o.id='cpsh';o.setAttribute('role','dialog');o.setAttribute('aria-modal','true');o.setAttribute('aria-label','쿠팡 여는 방법');
o.style.cssText='position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,.55);display:flex;align-items:flex-end';
var bt='display:block;width:100%;box-sizing:border-box;min-height:52px;margin:0 0 10px;padding:14px;border:2px solid #111;font-family:inherit;font-weight:700;font-size:18px;line-height:1.35;text-align:center;text-decoration:none;cursor:pointer;border-radius:0;';
o.innerHTML='<div style="background:#fff;color:#111;width:100%;max-width:560px;margin:0 auto;box-sizing:border-box;padding:22px 18px calc(18px + env(safe-area-inset-bottom));border-top:3px solid #111"><p style="margin:0 0 8px;font-size:20px;font-weight:800;line-height:1.4">이 앱 안에서는 쿠팡이 막힐 수 있습니다</p><p data-x="msg" aria-live="polite" style="margin:0 0 16px;font-size:16px;line-height:1.6">'+(OSN==='ii'?'사파리로':'다른 브라우저로')+' 여시면 이 제품이 바로 나옵니다.</p><a data-x="re" style="'+bt+'background:#111;color:#fff">'+(OSN==='ii'?'사파리로':'다른 브라우저로')+' 열기</a><button type="button" data-x="copy" style="'+bt+'background:#fff;color:#111">제품 링크 복사</button><a data-x="in" style="'+bt+'background:#fff;color:#111">여기서 그냥 열기</a><button type="button" data-x="no" style="display:block;width:100%;min-height:44px;border:0;background:none;color:#444;font:inherit;font-size:16px;cursor:pointer">닫기</button></div>';
var g=function(x){return o.querySelector('[data-x='+x+']')},cb=g('copy');g('in').href=hu;g('re').href=OSN==='ii'?(APP==='f'?safari(hu):(APP==='t'?'barcelona':'instagram')+'://extbrowser/?url='+encodeURIComponent(hu)):'intent://'+hu.replace(/^https?:\/\//,'').replace(/#.*$/,'')+'#Intent;scheme=https;action=android.intent.action.VIEW;category=android.intent.category.BROWSABLE;end';
function ok(){cb.textContent='복사했습니다. '+(OSN==='ii'?'사파리에':'크롬에')+' 붙여 넣으세요'}
function old(){var i=document.createElement('textarea');i.value=hu;i.readOnly=true;i.style.cssText='position:fixed;top:0;left:0;opacity:0;font-size:16px';o.appendChild(i);i.select();i.setSelectionRange(0,hu.length);var y=false;try{y=document.execCommand('copy')}catch(x){}i.remove();if(y)ok();else cb.textContent='복사가 안 됩니다. 아래 버튼을 눌러 주세요'}
cb.onclick=function(){LT=0;hmEv('cp-copy-'+OSN);if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(hu).then(ok,old);else old()};
g('re').onclick=function(e){if(OSN==='ii'&&APP==='f'){e.preventDefault();window.open(safari(hu),'_blank')}leave('cp-re','-'+(APP||'x')+'x');setTimeout(function(){if(!document.hidden)g('msg').textContent='열리지 않으면 링크를 복사해 '+(OSN==='ii'?'사파리':'인터넷 앱')+' 주소창에 붙여 넣어 주세요. 화면의 ⋯ 버튼에서 외부 브라우저로 열기를 고르셔도 됩니다.'},1500)};g('in').onclick=function(){leave('cp-in')};g('no').onclick=function(){LT=0;hmEv('cp-no-'+OSN);o.remove()};o.onclick=function(e){if(e.target===o)o.remove()};document.body.appendChild(o);g('re').focus()}
function secs(){return Math.round((vis+(last?Date.now()-last:0))/1000)}
addEventListener('scroll',function(){var d=document.documentElement,h=d.scrollHeight-innerHeight;if(h>0)sc=Math.max(sc,Math.min(100,Math.round(scrollY/h*100)))},{passive:true});
document.addEventListener('click',function(e){var a=e.target&&e.target.closest?e.target.closest('a[href]'):null;if(!a||a.closest('#cpsh'))return;var h;try{h=new URL(a.href,location.href)}catch(x){return}
if(h.host===location.host)return;var k=/coupang\.com$/.test(h.hostname)||/coupa\.ng$/.test(h.hostname)?'coupang':/^health\.drkimworld\.com$/.test(h.hostname)&&/^\/guide\//.test(h.pathname)?'guide':/(youtube\.com|youtu\.be)$/.test(h.hostname)?'youtube':/^(www\.)?drkimworld\.com$/.test(h.hostname)?'site':/^(mall|health)\.drkimworld\.com$/.test(h.hostname)?'mall':'other';
if(k==='coupang'&&PFX!=='-'){var si=h.searchParams.get('subid')||'';if(/^hm[a-z0-9]{1,20}$/.test(si)&&si.slice(-PFX.length-1)!=='p'+PFX){h.searchParams.set('subid',si+'p'+PFX);a.href=h.toString()}}
// 12-24 운영자 실기기: Threads 앱 안에서는 쿠팡이 '사용권한이 없습니다'로 거절하는데 크롬에서는 열림 → 안드로이드 앱 안에서 누르면 그 링크를 크롬으로 넘긴다.
// 그래도 화면이 그대로면(cp-fb) 막힌 화면으로 보내지 않고 안내창을 띄운다(12-25 운영자 '왜 갑자기 쿠팡 전환이 안돼': 아이폰 3번 모두 사파리로 못 넘어감)
if(k==='coupang'&&(OSN==='ai'||OSN==='ii'&&/Barcelona|Threads|Instagram|FBAN|FBAV/.test(UA))&&!e.defaultPrevented&&!(e.target.closest&&e.target.closest('button'))){e.preventDefault();var hu=a.href;clearTimeout(FX);
FX=setTimeout(function(){if(!document.hidden){hmEv('cp-fb-'+OSN);cpSheet(hu)}},OSN==='ii'?1000:1500);
// 아이패드는 자기를 맥(Macintosh)이라고 알릴 때가 많아 터치 점 수로 함께 가린다(OSN)
// 아이폰(12-26 운영자 '사파리 어떻게 해봐'): Threads·페이스북은 x-safari-https 를 location 으로 부르면 버리고 window.open 으로 부를 때만 넘긴다. 인스타는 자기 주소 instagram://extbrowser 만
// (shalanah/inapp-debugger 실기기 표 2026-03, 공식 문서 없음). 안 되면 1초 뒤 안내창 → 두 번째 길(barcelona://extbrowser). 어느 길이 통했는지는 cp-go-ii-tw(새 창)·-tx(안내창)·-gx(인스타)·-fw
CM=OSN==='ii'?'-'+APP+(APP==='g'?'x':'w'):'';
if(OSN==='ii'){if(APP==='g')location.href='instagram://extbrowser/?url='+encodeURIComponent(hu);else window.open(safari(hu),'_blank')}
else location.href='intent://'+hu.replace(/^https?:\/\//,'').replace(/#.*$/,'')+'#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url='+encodeURIComponent(hu)+';end'}
if(k==='coupang'){if(IA)a.target='_self';CT=Date.now();clearTimeout(CX);CX=setTimeout(function(){if(CT&&!document.hidden)hmEv('cp-stay-'+OSN);CT=0},4000)}
if(k==='coupang'&&!ss.getItem('mk_cu')){ss.setItem('mk_cu','1');U=1}
var b=a.closest('[data-sub]'),bre=k==='coupang'?a.closest('[data-br]'):null;if(ks.length<10)ks.push({k:k,sub:b?b.getAttribute('data-sub'):'-',br:bre?bre.getAttribute('data-br'):''});if(k!=='coupang')send();},true);
function send(){if(sent)return;sent=1;var a=secs(),cum=+(ss.getItem('mk_t')||0)+a;ss.setItem('mk_t',cum);var en=0;
if(!ss.getItem('mk_e')&&(cum>=15||sc>=50)){en=1;ss.setItem('mk_e','1')}
var OP=0;try{if(/^\/admin/.test(PATH))localStorage.setItem('hm_op','1');OP=localStorage.getItem('hm_op')?1:0}catch(x){}
var b={op:OP,site:SITE,p:PATH,lp:S.lp,ch:S.ch,sd:S.sd,c:S.c,pf:PFX,s:n,a:a,sc:sc,m:/Mobi|Android/i.test(navigator.userAgent)?1:0,en:en,k:ks,u:U};U=0;if(!BS){BS=1;var bq={};document.querySelectorAll('[data-br]').forEach(function(e){bq[e.getAttribute('data-br')]=1});b.bs=Object.keys(bq).slice(0,40)}
try{navigator.sendBeacon(API,new Blob([JSON.stringify(b)],{type:'text/plain'}))}catch(x){}}
document.addEventListener('visibilitychange',function(){if(document.hidden){gone();if(last){vis+=Date.now()-last;last=0}send()}else{last=Date.now();sent=0;ks=[];vis=0;n=+(ss.getItem('mk_n')||0)+1;ss.setItem('mk_n',n)}});
addEventListener('pagehide',function(){gone();if(last){vis+=Date.now()-last;last=0}send()});}catch(e){}})();</script>"""


def snippet(site: str, profiles: list[str] | None = None, pmap: dict | None = None) -> str:
    """site = 'health'(건강몰). 워커는 health 만 받는다. profiles = 프로필 코드, pmap = 영상 slug → 코드(health.yaml)."""
    if site != "health":
        raise ValueError(site)
    import json
    codes = [c for c in (profiles or []) if c.isalpha() and c.islower() and 2 <= len(c) <= 8]
    pm = {k: v for k, v in (pmap or {}).items() if v in codes}
    return (_JS.replace("__SITE__", site).replace("__API__", API)
            .replace("__PF__", json.dumps(codes)).replace("__PM__", json.dumps(pm, separators=(",", ":"))))
