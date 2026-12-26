"""GenRank API v2에서 품목별 질문과 AI 답변을 읽어 대조에 필요한 것만 남긴다.

키는 환경 변수 GENRANK_API_KEY로만 받는다. 답변 전문은 저장소에 남기지 않는다.
같은 측정 주에 이미 읽은 품목은 건너뛰므로 하루 한도가 끊겨도 다음 실행이 이어 간다.
"""
import json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from topics import RANKS, TOPICS

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "genrank.json"
BASE = "https://www.genrank.com/api/v2"
PER_TOPIC = 10
RECALL = re.compile(r"리콜|자발적\s*회수|결함\s*보상")


class QuotaDone(Exception):
    pass


def call(path, **q):
    q["language"] = "ko"
    req = urllib.request.Request(f"{BASE}{path}?{urllib.parse.urlencode(q)}",
                                 headers={"Authorization": f"Bearer {os.environ['GENRANK_API_KEY']}", "User-Agent": "recall-first/1.0"})
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                body = json.loads(r.read())
            time.sleep(float(os.environ.get("GENRANK_PACE", "6.5")))  # 기본 한도 분당 10회
            return body
        except urllib.error.HTTPError as e:
            code = json.loads(e.read() or b"{}").get("code")
            if code == "QUOTA_EXCEEDED":
                raise QuotaDone
            if e.code not in (429, 503):
                raise SystemExit(f"GenRank 응답 {e.code} {code} ({path})")
            time.sleep(int(e.headers.get("Retry-After") or 60))
    raise SystemExit(f"GenRank가 계속 응답하지 않는다 ({path})")


def digest(result):
    """질문 하나의 응답에서 화면에 쓰는 것만 남긴다."""
    names = {m["model_id"]: m["name"] for m in result["models"]}
    answers = []
    for r in result["responses"]:
        if r["status"] != "ok":
            continue
        text = re.sub(r"[\s*#]+", " ", r.get("response_text") or "")
        hit = RECALL.search(text)
        answers.append(dict(model=names.get(r["model_id"], r["model_id"]),
                            brands=[dict(name=e["name"], slug=e["slug"]) for e in r["entities"]],
                            recall=text[max(0, hit.start() - 60):hit.end() + 60] if hit else None))
    return dict(slug=result["question"]["slug"], text=result["question"]["text"], week=result["week_start"], answers=answers)


def pick_questions(terms):
    seen = {}
    for t in terms:
        for c in call("/categories", q=t, limit=3)["categories"][:1]:
            for q in call(f"/categories/{c['key']}/questions", limit=200)["questions"]:
                if q["status"] == "active" and any(x in q["text"].replace(" ", "") for x in terms):
                    seen[q["slug"]] = q
        if len(seen) >= PER_TOPIC:
            break
    order = sorted(seen.values(), key=lambda q: -((q.get("rank") or {}).get("score") or 0))
    return [q["slug"] for q in order[:PER_TOPIC]]


def digest_rank(rank, matrix):
    """순위 상위 5개만, 지난주 순위와 추천한 AI 수를 붙여 남긴다. 순위 전체는 저장하지 않는다."""
    cells = {r["slug"]: r["cells"] for r in matrix["rows"]}
    return dict(week=rank["week_start"], name=rank["category"]["name_ko"], key=rank["category"]["key"],
                rows=[dict(rank=r["rank"], prev=r["previous_rank"], name=r["name"], slug=r["slug"],
                           ai=[1 if c["mentions"] else 0 for c in cells.get(r["slug"], [])]) for r in rank["rankings"][:5]])


def main():
    done = [r for r in call("/runs")["runs"] if r["status"] == "completed" and r["scope"] == "national"]
    week = max(r["week_start"] for r in done)
    old = json.loads(OUT.read_text("utf-8")) if OUT.exists() else dict(topics={})
    topics, ranks = old["topics"], old.get("ranks", {})
    try:
        for key, _, _, ask in TOPICS:
            if topics.get(key, {}).get("week") == week:
                continue
            slugs = topics.get(key, {}).get("slugs") or pick_questions(ask)
            res = call("/questions/results", slugs=",".join(slugs))["results"] if slugs else []
            topics[key] = dict(week=week, slugs=slugs, questions=[digest(r) for r in res])
            print(key, len(res), flush=True)
        for key, _, cat, _ in RANKS:
            if ranks.get(key, {}).get("week") != week:
                ranks[key] = digest_rank(call(f"/categories/{cat}/rankings", limit=5), call(f"/categories/{cat}/matrix", limit=10))
                print("순위", key, flush=True)
    except QuotaDone:
        print("오늘 한도를 다 썼다. 다음 실행이 이어서 읽는다")
    OUT.write_text(json.dumps(dict(source="GenRank.com", week=week, topics=topics, ranks=ranks), ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
