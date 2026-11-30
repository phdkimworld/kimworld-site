# 김박사 건강몰 — 외부 AI 세션(제미나이 등) 작업 지침

2026-11-30 운영자 "건강몰에 제미나이 세션이 접근해야 되는데 지침 작성". 이 문서만 읽고 건강몰을 안전하게 고칠 수 있게 쓴다.
다른 세션(Claude 운영·제작 세션)도 같은 저장소에서 일한다. **겹치지 않게 작은 단위로, 브랜치 → PR**로 낸다.

## 0. 한눈에
- 사이트: https://health.drkimworld.com (영양제 성분 가이드 + 쿠팡 파트너스 진열 + 논문 정리)
- 저장소: `phdkimworld/kimworld-site`(공개). 건강몰은 이 저장소의 일부다. 본 사이트(drkimworld.com, 주식 리포트)는 건드리지 않는다.
- 배포: `main`에 아래 파일이 바뀌어 들어가면 `.github/workflows/health.yml`이 빌드·검사 후 Cloudflare(워커 정적 자산 kimworld-health)에 올린다. 2시간마다 쿠팡 진열도 갱신한다.
  `health/health.yaml` · `health/research.json` · `scripts/health_build.py` · `scripts/mall_track.py` · `social/naver_health/**` · `.github/workflows/health.yml`
- 비밀값(쿠팡·Cloudflare·SNS 키)은 GitHub Secrets에만 있다. **세션은 키가 없고 받으려 하지 않는다.** 키가 필요한 일은 운영자에게 한 줄로 요청.

## 1. 파일 지도
| 파일 | 무엇 |
|---|---|
| `health/health.yaml` | 몰 설정과 **내용의 원본**: 성분 가이드 `guides[]`(slug·name·keywords·exclude·prefer·intro·functions·cautions·choose·sources·verified), 금지어 `banned`, 진열 제외어 `drop_words`, 퍼널 상자 `funnels`, 자가 점검 `profiles` |
| `scripts/health_build.py` | 정적 사이트 생성기(HTML·CSS·JS 한 파일 안). 홈·가이드·논문 정리(/research/)·베스트·네이버 보내기(/n/)·sitemap·robots |
| `health/catalog.json` | 쿠팡 검색 결과 저장(워크플로가 갱신 — 손으로 고치지 않음) |
| `health/research.json` | 논문 정리 스냅샷(`scripts/health_research_sync.py`가 비공개 연구 저장소에서 복사) |
| `scripts/mall_track.py` | 방문·클릭 추적 스크립트(쿠키 없음, 워커 `/v1/mhit`로 전송) |
| `tests/test_health.py` | 건강몰 검사 — **바꾸면 반드시 통과** |
| `social/naver_health/drafts/*.md` | 네이버 블로그 초안(운영자가 /n/에서 휴대폰으로 발행) |
| `AGENTS.md` '김박사 건강몰' 두 줄 | 설계 결정 기록(왜 이렇게 됐는지) |

## 2. 작업 순서
1. `git pull` → 브랜치 `gemini/<짧은-주제>` 만들기.
2. 고치기(한 PR = 한 가지 목적).
3. 검사: `python3 tests/test_health.py` (전체 사이트 검사 `python3 tests/test_build.py`, `python3 build.py --strict`도 저장소 규칙 — 건강몰 파일만 바꿨으면 test_health 통과가 최소선).
4. 로컬 미리보기(선택): `python3 scripts/health_build.py --build /tmp/hm` 후 `/tmp/hm/index.html` 열기(쿠팡 키 없으면 저장된 catalog.json으로 그린다).
5. PR 설명에: 무엇을·왜·확인한 화면/검사 결과. 운영자나 운영 세션이 합친다. 운영자가 "main에 바로"라고 한 경우만 main에 push.

## 3. 반드시 지킬 법·정책 선 (건강기능식품·쿠팡 파트너스)
- 기능성은 **식약처 인정 문구 그대로만**. 질병 예방·치료·완화, 의약품 오인, 다른 제품 비방, 체험담 금지. 빌드가 `banned` 낱말을 잡으면 실패한다 — 낱말을 돌려 쓰지 말고 문장을 바꾼다.
- 상품 카드 옆에 효능 문구를 붙이지 않는다. 질병·의약품 낱말이 든 상품명은 진열에서 뺀다(`drop_words`).
- **질병 관련 연구 결과는 논문 정리 페이지(/research/)에만**, 그 페이지에는 상품·쿠팡 링크를 두지 않는다. 가이드에서는 중립 상자로 링크만.
- 모든 쿠팡 링크는 `rel="sponsored"`, 페이지 위·아래 대가성 문구("쿠팡 파트너스 활동의 일환으로 … 수수료를 제공받습니다") 유지.
- 새 성분·수치·문구는 **확인한 공식 출처(식약처 등)와 `verified` 날짜**가 있어야 넣는다. 기억으로 쓰지 않는다.
- "김박사는 의사·약사가 아닙니다" 안내를 지우지 않는다.

## 4. 진열(쿠팡) 규칙 — 2026-11-29 외부 점검 반영
- 1알당 값: 상품명 개수에서 계산, 400 넘는 수(함량 1000 등)는 개수로 안 봄, `30캡슐 2박스`처럼 묶음 수가 하나로 분명하면 곱함, 애매하면 비움(틀린 값보다 빈칸).
- 끼워팔기(물티슈·증정·쇼핑백·사은품)와 `bundle_max`(기본 80,000원) 넘는 묶음은 뺌, 이름 앞 두 낱말(브랜드+제품)이 같으면 더 싼 하나만.
- 해외 일반식품(건강기능식품 표시 없음)은 성분별 `exclude`에 낱말을 더해 뺀다.
- 쿠팡 API는 시간당 10회 한도를 본 사이트와 나눠 쓴다. 검색 횟수(`searches_per_run`)를 늘리지 않는다.

## 5. 숫자(트래픽) 보는 법
- 집계 원본은 비공개(D1·운영 저장소)라 외부 세션은 직접 못 본다. 필요하면 운영자에게 "건강몰 유입·클릭 7일" 요약을 요청한다.
- 채널에서 몰로 보내는 링크에는 `?utm_source=<채널>&utm_medium=<자리>&utm_campaign=<주제>`를 붙인다(예: youtube/desc, instagram/bio, blogger/post, naver/blog, threads/bio).
- 몰을 확인하러 여는 브라우저는 먼저 `https://health.drkimworld.com/?notrack=1`을 한 번 열어 집계에서 빼 둔다.

## 6. 하지 않는 것
- 키·토큰·쿠팡 하위 ID 규칙 바꾸기, 워크플로의 비밀값 줄 고치기, DNS·Cloudflare·광고 설정.
- `health/catalog.json`·`health/research.json` 손으로 고치기(각자 생성 스크립트가 있다).
- 본 사이트(`content/`, `build.py`, `worker/`, 주식 관련) 파일 바꾸기 — 필요하면 운영자에게 먼저.
- 큰 리디자인을 한 PR에 몰기, 검사 끄기, `banned` 목록 줄이기.
- 개인정보·수익 숫자를 공개 저장소(이 저장소)에 쓰기.

## 7. 지금 열려 있는 개선 과제(2026-11-30, 골라서 PR)
1. 비타민B군 가이드 추가(식약처 인정 문구·1일 섭취량 출처 확인 후, `verified` 날짜).
2. 성분 가이드 허브 맨 위에 목적별 조합 카드(눈: 루테인+오메가3, 혈행: 오메가3+코엔자임Q10) — 기능성 문구 범위 안에서.
3. 논문 정리 각 질문 아래 '같은 성분 가이드에서 기준표·1알당 값 보기 →' 버튼(질병 문장과 상품을 같은 화면에 두지 않는 선 지키기).
4. 고를 때 확인할 것에 순도(EPA+DHA ÷ 캡슐 중량)·포장(PTP) 같은 실전 기준 — 출처 있는 것만.
