-- 건강몰 로그인 회원의 저장한 제품·최근 본 기록(운영자 2026-12-01 "구글 로그인 넣어주고. 제품이나 컬럼 클릭 기록 및 저장 기능").
-- 회원 본인만 읽고 쓴다(uid 기준). 비로그인은 브라우저(localStorage)에만 둔다. saves·hist 는 JSON 배열(각 최대 100·50개).
CREATE TABLE IF NOT EXISTS hm_user (uid INTEGER PRIMARY KEY, saves TEXT NOT NULL DEFAULT '[]', hist TEXT NOT NULL DEFAULT '[]', updated INTEGER NOT NULL DEFAULT 0);
