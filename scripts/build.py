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


def front_data(gen):
    """첫 화면에서 뒤집는 답변: [질문 번호, AI 번호, 추천 이름 셋, 리콜을 말한 구절 또는 0]"""
    qs = questions(gen)
    models = list(dict.fromkeys(a["model"] for q in qs for a in q["answers"]))
    return dict(models=models, questions=[q["text"] for q in qs],
                answers=[[i, models.index(a["model"]), [b["name"] for b in a["brands"][:3]], quote(a["recall"]) if a["recall"] else 0] for i, q in enumerate(qs) for a in q["answers"]])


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
KIND = {"명령에따른리콜": "정부가 명령한 리콜", "권고에따른리콜": "정부가 권고한 리콜", "자발적리콜": "업체가 스스로 한 리콜"}
day = lambda d: d.replace("-", ".")
FLAT = "index.html" if os.environ.get("FLAT") else ""  # 폴더 주소를 못 여는 곳에 올릴 때만 파일 이름까지 적는다


SHOW = '<meta name="claude:search" content="명판 먼저 앱 화면 시안. 한눈에 보는 첫 화면과 답변을 뒤집는 첫 화면, 순위, 모델명 리콜 확인, 품목별 화면, 자료 설명">' if FLAT else ""


def pick(path, root):
    """시안 비교용 띠. 진짜 앱에는 나오지 않는다."""
    if not FLAT:
        return ""
    on = lambda p: ' aria-current="page"' if p == path else ""
    return f'<div class="pick2"><a href="{root}easy/index.html"{on("easy/")}>한눈에 보는 첫 화면</a><a href="{root}index.html"{on("")}>뒤집는 첫 화면</a></div>'


def link(url, text, cls=""):
    return f'<a{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} href="{e(url)}" target="_blank" rel="noopener">{text} <span aria-hidden="true">↗</span><span class="sr">(새 창)</span></a>'


def said_line(total, said):
    if not said:
        return f"추천 답변 {total:,}개 중 리콜을 말한 답변은 없었어요"
    return f"추천 답변 {total:,}개 중 {said:,}개만 리콜을 말했어요" if said * 2 < total else f"추천 답변 {total:,}개 중 {said:,}개가 리콜을 말했어요"


def page(path, title, desc, body, tail=""):
    root = "../" * path.count("/") or "./"
    url = f"{SITE}/{path}"
    here = lambda p: ' aria-current="page"' if p == path else ""
    return f"""<!doctype html>
<html lang="ko" data-root="{root}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
{SHOW}<link rel="canonical" href="{url}"><meta name="theme-color" content="#fbfbf9">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}assets/icon.svg"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Do+Hyeon&amp;family=IBM+Plex+Sans+KR:wght@400;600;700&amp;display=swap"><link rel="stylesheet" href="{root}assets/style.css"></head>
<body>{pick(path, root)}<header><div class="w"><a class="logo" href="{root}{FLAT}">명판 먼저</a><nav aria-label="메뉴"><a href="{root}p/{FLAT}"{here("p/")}>품목별 보기</a><a href="{root}about/{FLAT}"{here("about/")}>자료 설명</a></nav></div></header>
<main id="page">{body}</main>
<main id="result" class="w result" tabindex="-1" hidden></main>
<footer><div class="w"><p>AI 답변과 순위 출처: {link(GR, "GenRank.com")}<br>리콜 기록 출처: {link("https://www.safetykorea.kr/recall/recallBoard", "국가기술표준원 제품안전정보센터")}</p>
<p class="dim">AI가 많이 추천했다고 더 좋은 물건이라는 뜻은 아니에요. 리콜 기록은 그 모델에 관한 것이고, 브랜드 전체를 평가한 것이 아니에요.</p></div></footer>
<script type="module" src="{root}assets/app.js"></script>{tail}</body>
</html>"""


FORM = """<form class="box" id="plate" role="search"><label for="model">제품 모델명</label>
<input id="model" name="q" placeholder="예: ZP4620" aria-describedby="where err" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="search">
<p class="err" id="err" role="alert"></p><p class="dim" id="where">제품 뒷면이나 바닥에 붙은 표(명판)에 적혀 있어요.</p>
<button class="btn">리콜 기록 찾기</button><button type="button" class="text" id="ask">모델명을 몰라요</button></form>"""


def rank_rows(rows):
    out = ""
    for r in rows:
        on, n, hit = sum(r["ai"]), len(r["ai"]), r["hit"]
        move = "이번 주 새로 올라왔어요" if r["prev"] is None else "지난주와 같아요" if r["prev"] == r["rank"] else f'지난주 {r["prev"]}위'
        ai = f"AI {n}곳이 모두 추천" if on == n and n else f"AI {n}곳 중 {on}곳이 추천" if n else ""
        rec = (f'<p class="hit"><b>리콜 기록 {hit["n"]}건</b> {link(GOV + hit["uid"], f"""{e(hit["model"])}, {day(hit["date"])}""")}</p>') if hit else ""
        out += (f'<li><span class="n">{r["rank"]}</span><div><p class="nm">{e(r["name"])}</p><p class="dim">'
                f'<span class="dots" aria-hidden="true">{"".join(f"<i{chr(32)}class=on></i>" if x else "<i></i>" for x in r["ai"])}</span>{ai}, {move}</p>{rec}</div></li>')
    return f'<ol class="ranks">{out}</ol>'


def rank_panel(r):
    n = sum(1 for x in r["rows"] if x["hit"])
    find = f"아래 다섯 중 {n}곳은 리콜 기록이 있어요." if n else "아래 다섯의 이름과 맞는 리콜 기록은 찾지 못했어요."
    return (f'<p class="lead">{find}</p>{rank_rows(r["rows"])}'
            f'<p class="dim">같은 품목({e(r["rec_name"])})의 국내 리콜 기록은 모두 {r["recalls"]:,}건이에요. 이름이 다르게 적힌 기록은 놓칠 수 있으니 살 물건은 모델명으로 확인하세요.</p>'
            f'<p class="dim">GenRank.com {e(r["cat"])} 순위, {day(r["week"])} 주 기준</p>')


def rec_item(r):
    return (f'<li><p class="nm">{e(r["model"] or "모델명이 적혀 있지 않아요")}</p><p>{e(r["product"])}, {e(r["company"])}</p>'
            f'<p class="dim">{day(r["date"])} 발표, {e(KIND.get(r["kind"], r["kind"]))}</p>{link(GOV + r["uid"], "대상 제조 시기와 환불 방법 보기", "text")}</li>')


def topic_page(key, name, rows, g, ranks=()):
    ai, desc = "", f"{name} 국내 리콜 기록 {len(rows):,}건. 중고로 사기 전에 모델명으로 확인하세요."
    rank = next((r for r in ranks if key in r["keys"]), None)
    if g and g["questions"]:
        s, week = summarize(g, rows), day(g["week"])
        said = len(s["said"])
        tags = "".join(f"<i{chr(32)}class=on></i>" if x["recall"] else "<i></i>" for q in g["questions"] for x in q["answers"])
        qs = "".join(f'<li>{link(f"{GR}/q/" + q["slug"], e(q["text"]))}<p class="dim">AI 답변 {len(q["answers"])}개, 리콜을 말한 답변 {sum(1 for x in q["answers"] if x["recall"])}개</p></li>' for q in g["questions"])
        quotes = "".join(f'<blockquote><p>"{e(quote(x["recall"]))}…"</p><footer>{e(x["model"])}의 답변</footer></blockquote>' for q, x in s["said"][:3])
        ai = (f'<section class="band"><div class="w cols"><div><h2>{said_line(s["total"], said)}</h2><p>AI에게 {e(name)} 추천을 부탁하고 받은 답변이에요. 리콜을 따로 묻지 않으면 듣기 어려우니, 사기 전에 직접 확인하세요.</p></div>'
              f'<div><div class="tags" role="img" aria-label="{said_line(s["total"], said)}">{tags}</div><p class="key dim"><i class="on"></i>리콜을 말한 답변 {said}개 <i></i>말하지 않은 답변 {s["total"] - said}개</p>{quotes}'
              f'<details><summary>AI에게 물은 질문 {len(g["questions"])}개 보기</summary><ul class="list">{qs}</ul></details><p class="dim">GenRank.com {week} 주 측정</p></div></div></section>')
        desc = f"{name} {said_line(s['total'], said)}. 국내 리콜 기록은 {len(rows):,}건이에요. {week} 주 측정."
        if not rank and s["brands"]:
            top = "".join(f'<li><span class="n">{i}</span><div><p class="nm">{e(b["name"])}</p><p class="dim">답변 {s["total"]}개 중 {b["n"]}개가 추천</p>'
                          + (f'<p class="hit"><b>리콜 기록 {len(b["hits"])}건</b> {link(GOV + b["hits"][0]["uid"], e((b["hits"][0]["model"] or b["hits"][0]["product"])[:24]) + ", " + day(b["hits"][0]["date"]))}</p>' if b["hits"] else "") + '</div></li>' for i, b in enumerate(s["brands"][:5], 1))
            ai += f'<section class="sec"><div class="w cols"><div><h2>AI가 많이 추천한 이름이에요</h2><p>추천받은 이름에 리콜 기록이 있으면 함께 보여 드려요.</p></div><div><ol class="ranks">{top}</ol><p class="dim">GenRank.com의 답변을 명판 먼저가 세었어요. GenRank.com이 발표한 순위가 아니에요.</p></div></div></section>'
    if rank:
        ai += f'<section class="sec"><div class="w cols"><div><h2>이번 주 AI가 많이 추천한 {e(rank["name"])}예요</h2><p>추천받은 이름에 리콜 기록이 있으면 함께 보여 드려요.</p></div><div>{rank_panel(rank)}</div></div></section>'
    more = f'<details><summary>리콜 기록 {len(rows[5:20])}건 더 보기</summary><ul class="list">{"".join(map(rec_item, rows[5:20]))}</ul></details>' if len(rows) > 5 else ""
    body = (f'<section class="w cols top"><div><h1>중고 {e(name)}, 사기 전에 모델명으로 확인하세요</h1><p class="sub">국내 {e(name)} 리콜 기록 {len(rows):,}건에서 찾아 드려요.</p></div>{FORM}</section>{ai}'
            f'<section class="{"band" if ai else "sec"}"><div class="w cols"><div><h2>최근에 리콜된 {e(name)}예요</h2><p>같은 모델이라도 만든 시기에 따라 대상이 아닐 수 있어요.</p></div><div><ul class="list">{"".join(map(rec_item, rows[:5]))}</ul>{more}</div></div></section>')
    return page(f"p/{key}/", f"중고 {name} 리콜 확인 | 명판 먼저", desc, body), desc


def topics_page(by, gen):
    li = ""
    for i, (k, n, *_) in enumerate(TOPICS):
        g = gen.get("topics", {}).get(k)
        xs = [a for q in g["questions"] for a in q["answers"]] if g else []
        ai = f'AI 추천 답변 {len(xs)}개 중 리콜 언급 {sum(1 for a in xs if a["recall"])}개' if xs else "AI 추천 답변은 아직 없어요"
        li += f'<li><a href="{k}/{FLAT}"><b>{e(n)}</b><span>리콜 기록 {len(by[i]):,}건</span><small>{ai}</small></a></li>'
    return page("p/", "품목별 리콜 기록 | 명판 먼저", "유모차, 보조배터리, 전기요 등 17개 품목의 국내 리콜 기록과 AI 추천을 함께 볼 수 있어요.",
                f'<section class="w top"><h1>어떤 물건을 사려고 하세요?</h1><p class="sub">품목을 고르면 최근 리콜된 모델과 AI가 추천한 이름을 함께 볼 수 있어요.</p><ul class="topics">{li}</ul></section>')


def about_page(total, fetched, week):
    qa = [("AI 답변은 어디서 왔나요?", f'{link(GR, "GenRank.com")}이 매주 여러 AI에게 같은 질문을 하고 모은 답변이에요. 지금 화면은 {day(week)} 주에 모은 답변이에요.' if week else "이번 주 AI 답변은 아직 읽어 오지 못했어요."),
          ("추천 순위는 누가 매겼나요?", "GenRank.com이 매긴 주간 순위에서 품목마다 위 다섯 개만 보여 드려요. GenRank.com 순위에 없는 품목은 명판 먼저가 추천 횟수를 세었고, 그 화면에 따로 적어 두었어요."),
          ("리콜을 말한 답변은 어떻게 세었나요?", '답변에 "리콜", "자발적 회수", "결함 보상" 중 하나라도 있으면 리콜을 말한 답변으로 세었어요. 명판 먼저가 센 숫자이고 GenRank.com의 발표가 아니에요.'),
          ("리콜 기록은 어디서 왔나요?", f'국가기술표준원 제품안전정보센터의 국내 리콜 기록 {total:,}건이에요. {day(fetched)}에 읽어 왔어요. 자동차, 식품, 의약품, 화장품은 들어 있지 않아요. {link("https://www.data.go.kr/data/15116894/openapi.do", "공공데이터포털에서 이용 조건 보기")}'),
          ("추천받은 이름과 리콜 기록은 어떻게 이었나요?", "같은 품목의 리콜 기록에 그 이름이 그대로 적혀 있을 때만 이었어요. 수입사 이름으로 적힌 기록은 놓칠 수 있어요."),
          ("이 화면으로 알 수 없는 것도 있나요?", "그 물건이 이미 수리나 교환을 받았는지는 알 수 없어요. 그래서 판매자에게 물어볼 말을 함께 만들어 드려요."),
          ("내가 넣은 모델명은 저장되나요?", "아니요. 모델명은 서버로 보내지 않고, 지금 쓰는 기기 안에서만 찾아요.")]
    return page("about/", "자료 설명 | 명판 먼저", "명판 먼저의 AI 답변, 추천 순위, 리콜 기록이 어디서 왔고 어떻게 세었는지 알려 드려요.",
                '<section class="w cols top"><div><h1>숫자가 어디서 왔는지 알려 드려요</h1><p class="sub">AI 답변과 리콜 기록의 출처, 세는 방법, 알 수 없는 것을 적었어요.</p></div><div class="qa">'
                + "".join(f"<section><h2>{q}</h2><p>{a}</p></section>" for q, a in qa) + "</div></section>")


def easy_page(gen, ranks, n_rec):
    """오이 안: 누르지 않아도 숫자와 추천 순위, 리콜 기록이 바로 보이는 첫 화면"""
    d = front_data(gen)
    total, said = len(d["answers"]), sum(1 for a in d["answers"] if a[3])
    chips = "".join(f'<button type="button" aria-pressed="{"false" if i else "true"}" data-i="{i}">{e(r["name"])}</button>' for i, r in enumerate(ranks))
    panels = "".join(f'<div class="panel"{" hidden" if i else ""}>{rank_panel(r)}</div>' for i, r in enumerate(ranks))
    body = f"""<section class="w cols top easy"><div><h1>AI가 추천한 브랜드, 리콜 기록도 같이 보세요</h1>
<div class="board" role="img" aria-label="{said_line(total, said)}"><p><span>AI 추천 답변</span><b>{total:,}개</b></p><p class="r"><span>리콜을 말한 답변</span><b>{said:,}개</b></p><i><u style="width:{max(1.5, said / total * 100):.1f}%"></u></i></div>
<p class="sub">GenRank.com이 AI {len(d["models"])}곳에 추천을 부탁하고 모은 답변이에요. AI가 말하지 않은 리콜 기록을 추천 순위 옆에 붙였어요.</p></div>
<div id="rank"><h2>무엇을 사려고 하세요?</h2><div class="chips" id="chips" role="group" aria-label="품목 고르기">{chips}</div><div class="box" id="panels">{panels}</div></div></section>
<section class="band" id="check"><div class="w cols"><div><h2>살 물건의 모델명으로 리콜 기록을 찾아보세요</h2><p>국내 리콜 기록 {n_rec:,}건에서 찾고, 판매자에게 물어볼 말까지 만들어 드려요.</p></div><div>{FORM}<a class="text" href="../p/{FLAT}">품목별로 최근 리콜 보기</a></div></div></section>"""
    return page("easy/", "명판 먼저: 중고로 사기 전 리콜 확인", said_line(total, said), body)


def front_page(gen, ranks, n_rec):
    d = front_data(gen)
    total, said = len(d["answers"]), sum(1 for a in d["answers"] if a[3])
    week = day(gen.get("week") or "")
    check = f'<section class="{"sec" if ranks else "top"}" id="check"><div class="w cols"><div>{"<h2>" if total else "<h1>"}살 물건의 모델명으로 리콜 기록을 찾아보세요{"</h2>" if total else "</h1>"}<p>국내 리콜 기록 {n_rec:,}건에서 찾고, 판매자에게 물어볼 말까지 만들어 드려요.</p></div><div>{FORM}<a class="text" href="p/{FLAT}">품목별로 최근 리콜 보기</a></div></div></section>'
    hero, tail, rank = "", "", ""
    if total:
        first = ranks[0] if ranks else None
        top = "".join(f'<li><b>{r["rank"]}</b>{e(r["name"])}<span>AI {sum(r["ai"])}곳이 추천</span></li>' for r in first["rows"][:3]) if first else ""
        top3 = f'<div class="top3" id="top3"><div class="t"><h2>AI가 이번 주 많이 추천한 {e(first["name"])}</h2><a class="text" href="#rank">순위 더 보기</a></div><ol>{top}</ol></div>' if first else ""
        won = said_line(total, said)
        hero = f"""<section class="w hero" id="hero" data-won="{won}">
<div><h1 id="h">중고로 사기 전, AI가 리콜도 알려 줄까요?</h1><p id="sub">GenRank.com이 모은 AI 추천 답변 {total:,}개예요. 눌러서 리콜을 말한 답변을 찾아보세요.</p></div>
<div class="stage"><div class="wall" id="wall" role="img" aria-label="AI {len(d["models"])}곳의 추천 답변 {total:,}개. 아래 버튼으로도 볼 수 있어요."></div>{top3}</div>
<div class="hang"><div class="tag" id="tag"><p class="who"></p><p class="q"></p><p class="pick"></p><div class="foot"><span aria-live="polite"></span><button type="button" class="next" id="next">다른 답변 보기</button></div></div></div>
<button type="button" class="btn" id="all">답변 {total:,}개 모두 뒤집기</button><canvas id="fx" aria-hidden="true"></canvas></section>"""
        tail = f'<script type="application/json" id="d">{json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", chr(92).join(["<", "/"]))}</script><script type="module" src="./assets/front.js"></script>'
    if ranks:
        chips = "".join(f'<button type="button" aria-pressed="{"false" if i else "true"}" data-i="{i}">{e(r["name"])}</button>' for i, r in enumerate(ranks))
        panels = "".join(f'<div class="panel"{" hidden" if i else ""}>{rank_panel(r)}</div>' for i, r in enumerate(ranks))
        rank = f'<section class="band" id="rank"><div class="w cols"><div><h2>추천받은 물건에 리콜 기록이 있는지 보세요</h2><p>GenRank.com이 AI {len(d["models"])}곳에 매주 물어 매긴 추천 순위예요. 같은 이름의 국내 리콜 기록을 옆에 붙였어요.</p><div class="chips" id="chips" role="group" aria-label="품목 고르기">{chips}</div></div><div id="panels">{panels}<a class="btn line" href="#check">살 물건을 모델명으로 확인하기</a></div></div></section>'
    desc = f"AI {said_line(total, said)}. 중고로 살 물건의 모델명을 넣으면 국내 리콜 기록 {n_rec:,}건에서 찾아 드려요." if total else f"중고로 살 물건의 모델명을 넣으면 국내 리콜 기록 {n_rec:,}건에서 찾아 드려요."
    return page("", "명판 먼저: 중고로 사기 전 리콜 확인", desc, hero + rank + check, tail)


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
    for i, (key, name, _, _) in enumerate(TOPICS):
        write(f"p/{key}/index.html", topic_page(key, name, by[i], gt.get(key), ranks)[0])
        paths.append(f"p/{key}/")
    total = sum(len(q["answers"]) for q in questions(gen))
    write("index.html", front_page(gen, ranks, len(rows)))
    if FLAT:  # 시안 비교용
        write("easy/index.html", easy_page(gen, ranks, len(rows)))
    write("p/index.html", topics_page(by, gen))
    write("about/index.html", about_page(len(rows), rec["fetched"], gen.get("week") or max((g["week"] for g in gt.values()), default="")))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{SITE}/{p}</loc><lastmod>{rec['fetched']}</lastmod></url>" for p in paths) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"화면 {len(paths)}개, 리콜 {len(rows)}건, 품목에 묶인 {len(rows)-len(by[-1])}건, AI 답변 {total}개")
    for i, (k, n, _, _) in enumerate(TOPICS):
        print(f"  {n} {len(by[i])}")


if __name__ == "__main__":
    main()
