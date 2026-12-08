-- 12-08 운영자 "사이트 클릭수와 실제 쿠파스 집계 클릭수가 왜 이렇게 달라" → "둘다해": 건강몰 쿠팡 클릭을 사람(세션) 단위로도 센다.
-- clicks = 누를 때마다(같은 사람이 여러 번·여러 제품 누르면 여러 번), uclicks = 한 세션의 첫 쿠팡 클릭만 1. 쿠팡 파트너스 집계 클릭과 비교할 때는 uclicks.
ALTER TABLE hm_acq ADD COLUMN uclicks INTEGER NOT NULL DEFAULT 0;
