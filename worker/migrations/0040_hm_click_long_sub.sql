-- 12-11 운영자 "트랙 안 되는 거 뭐야 이거": 쿠팡 클릭 자리(sub)가 30자를 넘는 글 페이지(p-<긴 slug>)에서 '-'로 저장됐다.
-- 워커는 60자까지 받도록 고쳤고, 이미 쌓인 '-' 칸은 페이지 주소(/p/<slug>/)로 자리를 되살린다(같은 칸이 없을 때만).
UPDATE hm_click SET sub = 'p-' || substr(path, 4, length(path) - 4)
 WHERE site = 'health' AND kind = 'coupang' AND sub = '-' AND path LIKE '/p/%/'
   AND NOT EXISTS (SELECT 1 FROM hm_click c WHERE c.day = hm_click.day AND c.site = hm_click.site AND c.path = hm_click.path
                   AND c.kind = hm_click.kind AND c.ch = hm_click.ch AND c.sub = 'p-' || substr(hm_click.path, 4, length(hm_click.path) - 4));
