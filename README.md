# 리콜있나

중고 물건을 사기 직전, 제품 뒷면 스티커의 모델명을 넣으면 국내 리콜 기록을 찾아 주고 판매자에게 보낼 말을 만들어 주는 웹사이트입니다. 품목 화면에서는 그 물건을 추천한 AI 답변 중 몇 개가 리콜을 말했는지, 추천받은 브랜드에 리콜 기록이 있는지, GenRank 순위에서 몇 번째인지를 함께 봅니다.

## 실행

파이썬 3.12와 Node 20 이상만 있으면 됩니다. 설치할 패키지는 없습니다.

```
python scripts/fetch_recalls.py --full   # 처음 한 번, 약 20분
python scripts/fetch_genrank.py          # 환경 변수 GENRANK_API_KEY 필요
python scripts/build.py                  # dist/ 생성
python -m http.server 8080 -d dist
```

시험: `python -m unittest discover tests`, `node --test tests/*.test.mjs`

## 쓴 자료

- 국가기술표준원 제품안전정보센터 국내 리콜 목록 (safetykorea.kr). [공공데이터포털](https://www.data.go.kr/data/15116894/openapi.do)에 이용허락범위 제한 없음으로 개방된 자료입니다
- 출처: GenRank.com, API v2
  - `/runs`: 완료된 최신 측정 주
  - `/categories`, `/categories/{key}/questions`: 품목에 맞는 질문
  - `/questions/results`: AI별 답변, 추천 브랜드
  - `/categories/{key}/rankings`: 품목별 순위, 지난주 순위
  - `/categories/{key}/matrix`: 순위에 오른 이름을 추천한 AI

GenRank 키는 저장소 비밀값에만 두고, 수집할 때 서버에서만 씁니다. 화면은 저장된 결과를 읽습니다. 답변 전문은 저장하지 않고 추천 브랜드와 리콜 언급 앞뒤 60자만 남깁니다. 매주 화, 수, 목요일에 새 측정 주가 있는지 확인해 갱신합니다.

## 한계

- 리콜 언급은 "리콜", "자발적 회수", "결함 보상"이라는 말이 답변에 있는지로 셉니다.
- 브랜드와 리콜은 이름이 그대로 맞을 때만 잇습니다. 수입사 상호가 다르면 놓칩니다.
- AI 추천 횟수는 품질이나 판매 순위가 아닙니다.
- 기록이 없다는 결과가 안전하다는 뜻은 아닙니다.

## 만든 방법

기획, 코드, 시험을 Claude Code로 만들었습니다. 글꼴은 Noto Sans KR(OFL)입니다.
