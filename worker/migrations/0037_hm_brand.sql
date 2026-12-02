-- 12-03 운영자 "제품 브랜드 별로도 전환 트랙킹해": 건강몰 브랜드별 노출(그 브랜드 제품이 보인 페이지뷰)·쿠팡 클릭. 합계만.
CREATE TABLE IF NOT EXISTS hm_brand (day TEXT NOT NULL, site TEXT NOT NULL, brand TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0, clicks INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, site, brand));
