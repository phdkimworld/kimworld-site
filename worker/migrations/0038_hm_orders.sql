-- 12-03 운영자 "클릭도 중요하지만 그래서 실제 들어간 후 뭘 샀는지도 중요해. 쿠팡api로 카테고리별 구매 횟수및 액수를 트랙해서 관리탭에 넣어":
-- 쿠팡 파트너스 주문 실적(reports/orders)을 날짜·하위 ID·쿠팡 카테고리별 합계로(주문 번호·상품 하나하나는 두지 않음). 운영자 관리 화면(/v1/hm/admin)만 읽는다.
CREATE TABLE IF NOT EXISTS hm_orders (day TEXT NOT NULL, sub TEXT NOT NULL, cat TEXT NOT NULL, orders INTEGER NOT NULL DEFAULT 0, qty INTEGER NOT NULL DEFAULT 0,
  gmv INTEGER NOT NULL DEFAULT 0, commission INTEGER NOT NULL DEFAULT 0, cancels INTEGER NOT NULL DEFAULT 0, cancel_gmv INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (day, sub, cat));
