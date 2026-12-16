"""Keep existing save indices without inventing assets for unavailable jobs."""
PATHS = [
 (1,'파이터 크루세이더 히어로'), (1,'페이지 나이트 팔라딘'), (1,'스피어맨 용기사 다크나이트'),
 (2,'위자드(불독) 메이지(불독) 아크메이지(불독)'), (2,'위자드(썬콜) 메이지(썬콜) 아크메이지(썬콜)'), (2,'클레릭 프리스트 비숍'),
 (3,'헌터 레인저 보우마스터'), (3,'사수 저격수 신궁'),
 (4,'어쌔신 허밋 나이트로드'), (4,'시프 시프마스터 섀도어'),
 (5,'인파이터 버커니어 바이퍼'), (5,'건슬링거 발키리 캡틴')
]

def extend(items,skills):
    for row in skills:
        row.extend([1,0,'','base',0,0,0,310+row[0]])
    # Rows 24..134 retain only progression metadata. Never cast or drop them.
    for i in range(24,135):
        path=(i-27)//9+1
        tier=(i-27)%9//3+2 if path else 1
        job,titles=PATHS[path-1] if path else (5,'해적')
        title=titles.split()[tier-2]
        book=len(items)+1
        items.append([book,'구버전 교환권',items[7][2],'Legacy',job,0])
        skills.append([i,'',job,(10,30,70,120)[tier-1],0,'',tier,path,title,'reserved',0,0,0,book])
    for power,icon,name in [(18,249,'선원의 장갑'),(45,249,'조수의 장갑'),(78,248,'폭풍의 장갑'),(112,249,'제독의 장갑')]:
        items.append([len(items)+1,name,items[icon-1][2],'Weapon',5,power])
