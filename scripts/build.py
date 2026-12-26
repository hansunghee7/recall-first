"""data/의 자료로 정적 사이트를 만든다. python scripts/build.py [--out DIR] [--genrank FILE]"""
import argparse, html, json, os, pathlib, re, shutil, sys, unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from topics import RANKS, TOPICS

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = os.environ.get("SITE_URL", "http://localhost:8080").rstrip("/")
GR = "https://www.genrank.com/ko-kr"
GOV = "https://www.safetykorea.kr/recall/ajax/recallBoard?recallUid="
e = html.escape


def classify(product):
    for i, (_, _, pat, _) in enumerate(TOPICS):
        if re.search(pat, product, re.I):
            return i
    return -1


def brand_hits(brand, rows):
    """AI가 부른 브랜드 이름이 같은 품목 리콜의 사업자명·제품명에 낱말 그대로 있을 때만 잇는다."""
    parts = re.findall(r"[A-Z]+|[0-9]+|[가-힣]+", unicodedata.normalize("NFKC", brand).upper())
    if len("".join(parts)) < 2:
        return []
    name = r"(?<![0-9A-Z가-힣])" + r"[\W_]*".join(parts)
    whole = re.compile(name + r"(코리아)?(?![0-9A-Z가-힣])")
    head = re.compile(name + r"(?![0-9A-Z])")  # 제품명은 '브롬톤자전거'처럼 붙여 쓴다
    corp = lambda s: re.sub(r"주식회사|유한회사|\(주\)|㈜|주\)", " ", s.upper())
    return [r for r in rows if whole.search(corp(r["company"])) or (len("".join(parts)) > 2 and head.search(unicodedata.normalize("NFKC", r["product"]).upper()))]


def summarize(topic, rows):
    """품목 하나의 AI 답변과 리콜 기록을 맞춘 숫자."""
    ans = [(q, a) for q in topic["questions"] for a in q["answers"]]
    brands = {}
    for q, a in ans:
        for b in {b["slug"]: b for b in a["brands"]}.values():
            brands.setdefault(b["slug"], dict(b, n=0))["n"] += 1
    ranked = sorted(brands.values(), key=lambda b: (-b["n"], b["name"]))
    for b in ranked:
        b["hits"] = brand_hits(b["name"], rows)
    return dict(total=len(ans), said=[(q, a) for q, a in ans if a["recall"]], brands=ranked,
                matched=[b for b in ranked if b["hits"]])


def rank_hit(name, rows):
    """순위의 이름을 리콜과 맞춘다. '하페 (Hape)'처럼 괄호로 병기한 이름은 따로 맞춘다."""
    names = [re.sub(r"\s*\(.*?\)", "", name)] + re.findall(r"\(([^)]+)\)", name)
    hits = sorted({r["uid"]: r for n in names for r in brand_hits(n, rows)}.values(), key=lambda r: r["date"], reverse=True)
    return dict(n=len(hits), model=(hits[0]["model"] or hits[0]["product"])[:24], date=hits[0]["date"], uid=hits[0]["uid"]) if hits else None


def quote(text):
    """답변 조각에서 마지막 리콜 낱말까지의 짧은 구절만 남긴다."""
    end = max(text.rfind(w) + len(w) for w in ("리콜", "자발적 회수", "결함 보상") if w in text)
    cut = text[max(0, end - 24):end]
    return cut.split(" ", 1)[1] if end > 24 and " " in cut else cut


def questions(gen):
    """한 질문이 두 품목에 걸치면 한 번만 센다."""
    return list({q["slug"]: q for g in gen.get("topics", {}).values() for q in g["questions"]}.values())


def overall(gen):
    """모든 품목을 합친 답변 수. 두 품목에 걸친 질문은 한 번만 센다."""
    ans = [a for q in questions(gen) for a in q["answers"]]
    return dict(total=len(ans), said=sum(1 for a in ans if a["recall"]), models=len({a["model"] for a in ans}))


def rank_data(gen, by):
    """GenRank 주간 순위와, 같은 품목의 국내 리콜 기록."""
    idx = {k: i for i, (k, *_) in enumerate(TOPICS)}
    out = []
    for k, name, _, keys in RANKS:
        if r := gen.get("ranks", {}).get(k):
            rows = [x for t in keys for x in by[idx[t]]]
            out.append(dict(name=name, cat=r["name"], keys=keys, week=r["week"], recalls=len(rows), rec_name=", ".join(TOPICS[idx[t]][1] for t in keys),
                            rows=[dict(x, hit=rank_hit(x["name"], rows)) for x in r["rows"]]))
    return out


# ── 화면 글과 조각 ──
APP = "리콜있나"
# 물음표가 든 꼬리표. 아이콘(site/assets/icon.svg)과 같은 모양이다.
LOGO = '<svg viewBox="3 14 94 72" aria-hidden="true"><g transform="rotate(-8 50 50)"><path fill="#0f6e56" d="M13 21H64Q67 21 69 23.2L93 47.5Q95.3 50 93 52.5L69 76.8Q67 79 64 79H13Q6 79 6 72V28Q6 21 13 21Z"/><circle fill="#fbfbf9" cx="77" cy="50" r="5"/><g transform="translate(36 50) scale(0.88) translate(-38.5 -49.7)"><path fill="none" stroke="#fbfbf9" stroke-width="8.6" stroke-linecap="round" stroke-linejoin="round" d="M27 40a10.5 10 0 1 1 15.5 8.6q-5.5 3.2 -5.5 8.4"/><circle fill="#fbfbf9" cx="37" cy="68.5" r="5.2"/></g></g></svg>'
KIND = {"명령에따른리콜": "정부가 명령한 리콜", "권고에따른리콜": "정부가 권고한 리콜", "자발적리콜": "업체가 스스로 한 리콜"}
day = lambda d: d.replace("-", ".")
FLAT = "index.html" if os.environ.get("FLAT") else ""  # 폴더 주소를 못 여는 곳에 올릴 때만 파일 이름까지 적는다
SHOW = '<meta name="claude:search" content="리콜있나 앱 화면 시안. AI가 추천한 브랜드와 국내 리콜 기록을 같이 보는 첫 화면, 모델명 리콜 찾기, 품목별 순위, 자료 설명">' if FLAT else ""
FIRST = ["stroller", "toy", "lamp", "electric-blanket"]  # 품목 단추에서 앞에 둘 것
ORDER = sorted(range(len(TOPICS)), key=lambda i: (FIRST + [TOPICS[i][0]]).index(TOPICS[i][0]))
ICON = {"home": '<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M8 12h8"/>', "result": '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 9h8M8 14h5"/>', "topics": '<path d="M4 6h12M4 12h16M4 18h9"/>'}


def link(url, text, cls=""):
    return f'<a{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} href="{e(url)}" target="_blank" rel="noopener">{text} <span aria-hidden="true">↗</span><span class="sr">(새 창)</span></a>'


def said_line(total, said):
    if not said:
        return f"추천 답변 {total:,}개 중 리콜을 말한 답변은 없었어요"
    return f"추천 답변 {total:,}개 중 {said:,}개만 리콜을 말했어요" if said * 2 < total else f"추천 답변 {total:,}개 중 {said:,}개가 리콜을 말했어요"


def page(path, title, desc, body, week="", tab=""):
    root = "../" * path.count("/") or "./"
    url = f"{SITE}/{path}"
    tabs = "".join(f'<a href="{root}{to}" data-tab="{k}"{" aria-current=" + chr(34) + "page" + chr(34) if k == tab else ""}><svg viewBox="0 0 24 24" aria-hidden="true">{ICON[k]}</svg>{t}</a>'
                   for k, to, t in (("home", FLAT, "홈"), ("result", FLAT + "#last", "찾은 결과"), ("topics", "p/" + FLAT, "품목·순위")))
    src = f"{day(week)} 측정" if week else "자료 설명"
    return f"""<!doctype html>
<html lang="ko" data-root="{root}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
{SHOW}<link rel="canonical" href="{url}"><meta name="theme-color" content="#fbfbf9">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}assets/icon.svg"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;800&amp;display=swap"><link rel="stylesheet" href="{root}assets/style.css"></head>
<body><header class="w"><a class="logo" href="{root}{FLAT}">{LOGO}{APP}</a><span class="by">자료: GenRank.com</span><a class="pill" href="{root}about/{FLAT}" aria-label="{src}, 자료 설명 보기">{src} <span aria-hidden="true">›</span></a></header>
<nav class="tabs" aria-label="메뉴"><div>{tabs}</div></nav>
<main id="page" class="w">{body}</main>
<main id="result" class="w" tabindex="-1" hidden></main>
<footer class="w"><p>AI 답변과 순위 출처: {link(GR, "GenRank.com")}<br>리콜 기록 출처: {link("https://www.safetykorea.kr/recall/recallBoard", "국가기술표준원 제품안전정보센터")}</p>
<p>AI가 많이 추천했다고 더 좋은 물건이라는 뜻은 아니에요. 리콜 기록은 그 모델에 관한 것이고, 브랜드 전체를 평가한 것이 아니에요.</p></footer>
<script type="module" src="{root}assets/app.js"></script></body>
</html>"""


# 처음 온 사람이 눌러 볼 모델. 시험이 실제 리콜 기록에 있는지 확인한다
TRY = [("ZP4620", "마사지건"), ("GS-ML-1", "유모차"), ("PBP-100", "보조배터리")]


def form(h):
    tries = "".join(f'<button type="button" data-q="{q}"><b>{q}</b>{n}</button>' for q, n in TRY)
    return f"""<form class="card dots" id="plate" role="search"><{h}><label for="model">내 물건 모델명으로 리콜 찾기</label></{h}>
<p class="dim" id="where">제품 뒷면이나 바닥 스티커에 적힌 모델명을 넣어 주세요.</p>
<input id="model" name="q" placeholder="예: ZP4620" aria-describedby="where err" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="search">
<p class="err" id="err" role="alert"></p><button class="btn">리콜 기록 찾아보기</button><button type="button" class="text" id="ask">모델명을 몰라요</button>
<div id="tries"><p class="dim">기록이 있는 모델로 먼저 해 보세요</p><div class="tries">{tries}</div><p class="dim">자동차, 식품, 의약품, 화장품 리콜은 들어 있지 않아요.</p></div></form>"""


def tag(hit):
    """이름이 이어진 리콜 기록. 누르면 정부 원문이 열린다."""
    return link(GOV + hit["uid"], f'모델 리콜 {hit["n"]}건', "tag") if hit else ""


def as_hit(rows):
    r = max(rows, key=lambda r: r["date"]) if rows else None
    return dict(n=len(rows), model=(r["model"] or r["product"])[:24], date=r["date"], uid=r["uid"]) if r else None


def bars(s, k, keep=0):
    """AI 답변에 많이 나온 이름 k개를 막대로 견준다. keep이 있으면 리콜 기록이 이어진 이름을 그만큼 꼭 넣는다."""
    must = s["matched"][:keep]
    top = sorted(must + [b for b in s["brands"] if b not in must][:k - len(must)], key=lambda b: (-b["n"], b["name"]))
    return '<ul class="bars">' + "".join(
        f'<li><p class="nm">{e(b["name"])}</p>{tag(as_hit(b["hits"]))}<i><u style="width:{b["n"] / top[0]["n"] * 100:.0f}%"></u></i><span>답변 {b["n"]}개가 추천</span></li>' for b in top) + "</ul>"


def mention(s):
    return f'AI 답변 {s["total"]}개 중 리콜 언급 {len(s["said"])}개'


def rank_card(r):
    out = ""
    for x in r["rows"]:
        on, n = sum(x["ai"]), len(x["ai"])
        move = "이번 주 새로 올라옴" if x["prev"] is None else f'지난주 {x["prev"]}위'
        ai = f", AI {on}곳이 추천" if n else ""
        out += (f'<li><b class="no">{x["rank"]}</b><div><p class="nm">{e(x["name"])}</p><p class="dim">{move}{ai}</p></div>'
                f'<div class="side">{tag(x["hit"])}<span class="ai" aria-hidden="true">{"".join(f"<i{chr(32)}class=on></i>" if v else "<i></i>" for v in x["ai"])}</span></div></li>')
    return (f'<section class="card"><div class="head"><h2>이번 주 AI 추천 순위</h2><span class="dim">{day(r["week"])} 주</span></div><ol class="ranks">{out}</ol>'
            f'<p class="dim">GenRank.com {e(r["cat"])} 순위에서 위 다섯 개예요. 점 하나가 AI 한 곳이에요.</p></section>')


def linked_card(hits):
    if not hits:
        return ""
    li = "".join(f'<li><p class="nm">{e(name)}</p><p class="dim">{e(h["model"])}, {day(h["date"])} 발표</p>{link(GOV + h["uid"], "대상 제조 시기와 조치 보기", "text")}</li>' for name, h in hits)
    return (f'<section class="card bad"><h2>리콜 기록이 이어진 이름</h2><ul class="list">{li}</ul><p class="dim">특정 모델의 기록이고, 브랜드 전체를 평가한 것이 아니에요.</p></section>')


def rec_item(r):
    return (f'<li><p class="nm">{e(r["model"] or "모델명이 적혀 있지 않아요")}</p><p>{e(r["product"])}, {e(r["company"])}</p>'
            f'<p class="dim">{day(r["date"])} 발표, {e(KIND.get(r["kind"], r["kind"]))}</p>{link(GOV + r["uid"], "대상 제조 시기와 조치 보기", "text")}</li>')


def topic_page(i, by, sums, gen, ranks, week):
    key, name = TOPICS[i][:2]
    rows, s = by[i], sums.get(i)
    rank = next((r for r in ranks if key in r["keys"]), None)
    chips = "".join(f'<a href="../{TOPICS[j][0]}/{FLAT}"{" aria-current=" + chr(34) + "page" + chr(34) if j == i else ""}>{e(TOPICS[j][1])} {len(by[j]):,}</a>' for j in ORDER)
    head = f'<h1>중고 {e(name)}, <br>리콜 기록도 같이 봐요</h1><nav class="chips" aria-label="다른 품목 보기">{chips}</nav>'
    wide = f', {e(", ".join(t[1] for t in TOPICS if t[0] in rank["keys"] and t[0] != key))}까지 합치면 {rank["recalls"]:,}건' if rank and len(rank["keys"]) > 1 else ""
    recent = (f'<section class="card"><h2>최근에 리콜된 {e(name)}</h2><p class="dim">같은 모델이라도 만든 시기에 따라 대상이 아닐 수 있어요.</p><ul class="list">{"".join(map(rec_item, rows[:3]))}</ul>'
              + (f'<details><summary>리콜 기록 {len(rows[3:20])}건 더 보기</summary><ul class="list">{"".join(map(rec_item, rows[3:20]))}</ul></details>' if len(rows) > 3 else "") + "</section>")
    find = lambda cls: f'<a class="btn {cls}" href="../../{FLAT}#find">살 물건 모델명으로 찾기</a>'
    if not s:
        body = (f'{head}<div class="cols"><div><section class="card green dots"><p>국내 {e(name)} 리콜 기록</p><p class="big">{len(rows):,}건</p><hr><p>AI에게 {e(name)} 추천을 물은 답변은 아직 GenRank.com에 없어요.</p></section>{find("")}</div><div>{recent}</div></div>')
        return page(f"p/{key}/", f"중고 {name} 리콜 확인 | {APP}", f"{name} 국내 리콜 기록 {len(rows):,}건. 중고로 사기 전에 모델명으로 확인하세요.", body, week, "topics")
    g = gen["topics"][key]
    said = len(s["said"])
    quotes = "".join(f'<blockquote><p>"{e(quote(x["recall"]))}…"</p><footer>{e(x["model"])}의 답변</footer></blockquote>' for q, x in s["said"][:3])
    qs = "".join(f'<li>{link(f"{GR}/q/" + q["slug"], e(q["text"]), "text")}<p class="dim">AI 답변 {len(q["answers"])}개, 리콜 언급 {sum(1 for x in q["answers"] if x["recall"])}개</p></li>' for q in g["questions"])
    green = (f'<section class="card green dots"><p>AI에게 {e(name)} 추천을 물었어요</p><p class="big">AI 답변 {s["total"]}개 중 리콜 언급 <b>{said}개</b></p>{quotes}<hr><p>국내 리콜 기록은 {e(name)} {len(rows):,}건{wide}이에요.</p></section>')
    if rank:
        main_card, hits = rank_card(rank), [(x["name"], x["hit"]) for x in rank["rows"] if x["hit"]]
    elif s["brands"]:
        main_card = f'<section class="card"><h2>AI 답변에 많이 나온 이름</h2>{bars(s, 5)}<p class="dim">GenRank.com의 답변을 {APP}가 세었어요. GenRank.com이 발표한 순위가 아니에요.</p></section>'
        hits = [(b["name"], as_hit(b["hits"])) for b in s["brands"][:5] if b["hits"]]
    else:
        main_card, hits = "", []
    src = (f'<details class="card"><summary>AI에게 물은 질문 {len(g["questions"])}개 보기</summary><p class="dim">질문을 누르면 GenRank.com에서 AI별 답변을 볼 수 있어요. {day(g["week"])} 주 측정이에요.</p><ul class="list">{qs}</ul></details>')
    body = f'{head}<div class="cols"><div>{green}{main_card}{src}</div><div>{linked_card(hits)}{find("")}{recent}</div></div>'
    return page(f"p/{key}/", f"중고 {name} 리콜 확인 | {APP}", f"{name} {said_line(s['total'], said)}. 국내 리콜 기록은 {len(rows):,}건이에요. {day(g['week'])} 주 측정.", body, week, "topics")


def topics_page(by, sums, week):
    li = "".join(f'<li><a href="{TOPICS[i][0]}/{FLAT}"><b>{e(TOPICS[i][1])}</b><span>리콜 {len(by[i]):,}건</span><small>{mention(sums[i]) if i in sums else "AI 추천 답변은 아직 없어요"}</small></a></li>' for i in ORDER)
    return page("p/", f"품목별 AI 추천과 리콜 기록 | {APP}", f"유모차, 보조배터리, 전기요 등 {len(TOPICS)}개 품목의 국내 리콜 기록과 AI 추천을 함께 볼 수 있어요.",
                f'<h1>어떤 물건을 사려고 하세요?</h1><p class="sub">품목을 고르면 AI가 추천한 이름과 최근 리콜된 모델을 같이 볼 수 있어요.</p><ul class="topics">{li}</ul>', week, "topics")


def about_page(total, fetched, week):
    qa = [("AI 답변은 어디서 왔나요?", f'{link(GR, "GenRank.com")}이 매주 여러 AI에게 같은 질문을 하고 모은 답변이에요. 지금 화면은 {day(week)} 주에 모은 답변이에요.' if week else "이번 주 AI 답변은 아직 읽어 오지 못했어요."),
          ("추천 순위는 누가 매겼나요?", f"GenRank.com이 매긴 주간 순위에서 품목마다 위 다섯 개만 보여 드려요. GenRank.com 순위에 없는 품목은 {APP}가 추천 횟수를 세었고, 그 화면에 따로 적어 두었어요."),
          ("리콜을 말한 답변은 어떻게 세었나요?", f'답변에 "리콜", "자발적 회수", "결함 보상" 중 하나라도 있으면 리콜을 말한 답변으로 세었어요. {APP}가 센 숫자이고 GenRank.com의 발표가 아니에요.'),
          ("리콜 기록은 어디서 왔나요?", f'국가기술표준원 제품안전정보센터의 국내 리콜 기록 {total:,}건이에요. {day(fetched)}에 읽어 왔어요. 자동차, 식품, 의약품, 화장품은 들어 있지 않아요. {link("https://www.data.go.kr/data/15116894/openapi.do", "공공데이터포털에서 이용 조건 보기")}'),
          ("추천받은 이름과 리콜 기록은 어떻게 이었나요?", "같은 품목의 리콜 기록에 그 이름이 그대로 적혀 있을 때만 이었어요. 수입사 이름으로 적힌 기록은 놓칠 수 있어요."),
          ("이 화면으로 알 수 없는 것도 있나요?", "그 물건이 이미 수리나 교환을 받았는지는 알 수 없어요. 그래서 판매자에게 물어볼 말을 함께 만들어 드려요."),
          ("내가 넣은 모델명은 저장되나요?", "서버로 보내지 않고, 지금 쓰는 기기 안에서만 찾아요. 마지막에 찾은 모델명은 이 창을 닫으면 지워져요.")]
    return page("about/", f"자료 설명 | {APP}", f"{APP}의 AI 답변, 추천 순위, 리콜 기록이 어디서 왔고 어떻게 세었는지 알려 드려요.",
                '<h1>숫자가 어디서 왔는지 알려 드려요</h1><p class="sub">AI 답변과 리콜 기록의 출처, 세는 방법, 알 수 없는 것을 적었어요.</p><div class="qa">'
                + "".join(f'<section class="card"><h2>{q}</h2><p>{a}</p></section>' for q, a in qa) + "</div>", week)


def front_page(gen, by, sums, n_rec, week):
    d = overall(gen)
    total, said = d["total"], d["said"]
    if not total:
        return page("", f"{APP}: 중고로 사기 전 리콜 확인", f"중고로 살 물건의 모델명을 넣으면 국내 리콜 기록 {n_rec:,}건에서 찾아 드려요.", f'<div class="one">{form("h1")}<a class="btn line" href="p/{FLAT}">품목별 리콜 기록 보기</a></div>', week, "home")
    pct = said / total * 100
    few = f'{"단 " if pct < 5 and said else ""}{said:,}개 ({pct:.1f}%)'
    hero = f"""<section class="card green dots hero"><p>GenRank.com은 AI {d["models"]}곳이 무엇을 추천하는지 매주 재는 곳이에요</p><h1>AI가 추천한 브랜드, <br>리콜 기록도 같이 봐요</h1>
<div class="score"><p><span>AI 추천 답변</span><b>{total:,}</b>개</p><p class="r"><span>리콜을 말한 답변</span><b>{said:,}</b>개</p><div role="img" aria-label="{said_line(total, said)}"><em>{few}</em><i><u style="width:{pct:.2f}%"></u></i></div></div></section>"""
    show = [i for i in ORDER if i in sums and sums[i]["brands"]]
    chips = "".join(f'<button type="button" aria-pressed="{"false" if n else "true"}" data-i="{n}">{e(TOPICS[i][1])} {len(by[i]):,}</button>' for n, i in enumerate(show))
    panels = "".join(f'<div class="card panel"{" hidden" if n else ""}><div class="head"><h3>{e(TOPICS[i][1])} 추천 답변</h3><span class="red">{mention(sums[i])}</span></div>{bars(sums[i], 3, 2)}<p class="dim">질문 {len(gen["topics"][TOPICS[i][0]]["questions"])}개(답변 {sums[i]["total"]}개)에서 자주 나온 이름과 특정 모델의 리콜 기록을 함께 모았어요. 브랜드 전체 평가는 아니에요.</p><a class="text" href="p/{TOPICS[i][0]}/{FLAT}">{e(TOPICS[i][1])} 추천과 리콜 더 보기</a></div>' for n, i in enumerate(show))
    body = f"""<div class="cols"><div>{hero}{form("h2")}</div>
<section id="by"><div class="head"><h2>품목별 AI 추천과 리콜 기록</h2><span class="dim">숫자는 리콜 건수</span></div><div class="chips" id="chips" role="group" aria-label="품목 고르기">{chips}</div>{panels}
<p class="dim">GenRank.com이 AI {d["models"]}곳에 물어 모은 답변 {total:,}개와 국내 리콜 기록 {n_rec:,}건을 맞춰 봤어요.</p></section></div>"""
    return page("", f"{APP}: 중고로 사기 전 리콜 확인", f"AI {said_line(total, said)}. 중고로 살 물건의 모델명을 넣으면 국내 리콜 기록 {n_rec:,}건에서 찾아 드려요.", body, week, "home")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--recalls", default=str(ROOT / "data" / "recalls.json"))
    ap.add_argument("--genrank", default=str(ROOT / "data" / "genrank.json"))
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    rec = json.loads(pathlib.Path(a.recalls).read_text("utf-8"))
    gp = pathlib.Path(a.genrank)
    gen = json.loads(gp.read_text("utf-8")) if gp.exists() else {}
    shutil.copytree(ROOT / "site", out, dirs_exist_ok=True)

    def write(p, text):
        f = out / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, "utf-8")

    by = {i: [] for i in range(-1, len(TOPICS))}
    rows = []
    for r in rec["items"]:
        t = classify(r["product"])
        by[t].append(r)
        rows.append([r["uid"], r["product"], r["model"], r["company"], r["kind"], r["barcode"], r["date"], t])
    gt = gen.get("topics", {})
    count = lambda k: [a for q in gt.get(k, {}).get("questions", []) for a in q["answers"]]
    topics = [[k, n, len(count(k)), sum(1 for x in count(k) if x["recall"])] for k, n, *_ in TOPICS]
    write("assets/recalls.json", json.dumps(dict(fetched=rec["fetched"], topics=topics, rows=rows), ensure_ascii=False, separators=(",", ":")))

    ranks = rank_data(gen, by)
    paths = ["", "p/", "about/"]
    week = gen.get("week") or max((g["week"] for g in gt.values()), default="")
    sums = {i: summarize(gt[k], by[i]) for i, (k, *_) in enumerate(TOPICS) if gt.get(k, {}).get("questions")}
    for i, (key, *_) in enumerate(TOPICS):
        write(f"p/{key}/index.html", topic_page(i, by, sums, gen, ranks, week))
        paths.append(f"p/{key}/")
    total = overall(gen)["total"]
    write("index.html", front_page(gen, by, sums, len(rows), week))
    write("p/index.html", topics_page(by, sums, week))
    write("about/index.html", about_page(len(rows), rec["fetched"], week))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{SITE}/{p}</loc><lastmod>{rec['fetched']}</lastmod></url>" for p in paths) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"화면 {len(paths)}개, 리콜 {len(rows)}건, 품목에 묶인 {len(rows)-len(by[-1])}건, AI 답변 {total}개")
    for i, (k, n, _, _) in enumerate(TOPICS):
        print(f"  {n} {len(by[i])}")


if __name__ == "__main__":
    main()
