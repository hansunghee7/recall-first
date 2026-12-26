"""품목 정의: 리콜 목록의 제품명을 묶는 말(recall)과 GenRank 질문을 찾는 말(ask)."""
TOPICS = [
    ("electric-blanket", "전기요·찜질기", r"전기요|전기매트|전기장판|전기방석|전기담요|온수매트|전기찜질기", ["전기매트", "전기장판", "전기요", "온수매트"]),
    ("power-bank", "보조배터리", r"보조\s*배터리|파워뱅크|휴대용\s*충전", ["보조배터리"]),
    ("charger", "충전기·어댑터", r"충전기(?!.*카시트)|전원\s*어댑터|아답터|직류전원장치|교류플러그", ["충전기", "어댑터"]),
    ("power-strip", "멀티탭·콘센트", r"멀티탭|콘센트|연장코드|이동형\s*콘센트", ["멀티탭"]),
    ("massager", "마사지기·안마기", r"마사지|안마", ["마사지건", "안마기", "안마의자", "마사지기"]),
    ("stroller", "유모차", r"유모차", ["유모차"]),
    ("car-seat", "카시트", r"카시트|자동차용\s*어린이\s*보호장치", ["카시트"]),
    ("baby-carrier", "아기띠·유아캐리어", r"아기띠|유아용\s*캐리어|힙시트", ["아기띠", "힙시트"]),
    ("kids-furniture", "아기침대·어린이 의자", r"유아용\s*침대|아기\s*침대|유아용\s*의자|어린이용\s*(가구|의자)|보행기|어린이용\s*높은\s*의자", ["아기침대", "유아의자", "하이체어"]),
    ("dresser", "서랍장", r"서랍장|파일링\s*캐비닛", ["서랍장"]),
    ("toy", "장난감", r"완구|장난감|블록|인형|슬라임", ["장난감", "완구", "블록"]),
    ("kick-scooter", "킥보드·전동킥보드", r"킥보드|스케이트보드|전동보드", ["킥보드", "전동킥보드"]),
    ("helmet", "헬멧·보호대", r"헬멧|안전모|보호장구|보호대", ["헬멧"]),
    ("bicycle", "자전거", r"자전거", ["자전거"]),
    ("heater", "난로·히터", r"난로|히터|온풍기|전기스토브", ["난로", "히터", "온풍기"]),
    ("kitchen", "전기주전자·주방가전", r"주전자|포트|오븐|프라이어|믹서|블렌더|전기밥솥|토스터|전기그릴|커피", ["전기포트", "에어프라이어", "믹서기", "블렌더", "토스터", "밥솥"]),
    ("lamp", "조명·스탠드", r"등기구|조명|스탠드|램프|LED", ["스탠드", "조명"]),
]

# GenRank 순위 분류가 품목과 맞는 것만 (자료 키, 순위 이름, GenRank 분류 키, 함께 보는 리콜 품목). 예: 난로는 캠핑 전체 순위라 넣지 않는다
RANKS = [
    ("stroller", "유모차·카시트", "products-baby-strollers", ("stroller", "car-seat")),
    ("power-bank", "충전기·보조배터리", "products-electronics-power", ("power-bank", "charger")),
    ("toy", "장난감", "products-baby-toys", ("toy",)),
    ("kick-scooter", "킥보드·전기자전거", "products-vehicles-micromobility", ("kick-scooter", "bicycle")),
    ("massager", "마사지기·안마기", "products-health-massage", ("massager",)),
    ("baby-carrier", "아기띠·힙시트", "products-baby-carriers", ("baby-carrier",)),
    ("lamp", "조명", "products-home-lighting", ("lamp",)),
    ("kids-furniture", "아기침대·유아 가구", "products-baby-nursery", ("kids-furniture",)),
]
