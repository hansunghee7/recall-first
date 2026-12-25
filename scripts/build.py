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
    return dict(n=len(hits), model=(hits[0]["model"] or hits[0]["product"])[:24], date=hits[0]["date"][:7], uid=hits[0]["uid"]) if hits else None


def front_data(gen, by):
    """첫 화면의 답변 카드와 순위. 한 질문이 두 품목에 걸치면 한 번만 넣는다."""
    qs = list({q["slug"]: q for g in gen.get("topics", {}).values() for q in g["questions"]}.values())
    models = list(dict.fromkeys(a["model"] for q in qs for a in q["answers"]))
    answers = [[i, models.index(a["model"]), [b["name"] for b in a["brands"][:3]], a["recall"] or 0] for i, q in enumerate(qs) for a in q["answers"]]
    idx = {k: i for i, (k, *_) in enumerate(TOPICS)}
    ranks = [dict(name=name, cat=r["name"], key=r["key"], week=r["week"], recalls=len(by[idx[k]]),
                  rows=[dict(x, hit=rank_hit(x["name"], by[idx[k]])) for x in r["rows"]])
             for k, name, _ in RANKS if (r := gen.get("ranks", {}).get(k))]
    return dict(week=gen.get("week"), models=models, questions=[[q["text"], q["slug"]] for q in qs], answers=answers, ranks=ranks)


def page(path, title, desc, body, script=True):
    root = "../" * path.count("/") or "./"
    url = f"{SITE}/{path}"
    return f"""<!doctype html>
<html lang="ko" data-root="{root}">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}"><meta name="theme-color" content="#d3d7d8">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE}/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{root}assets/icon.svg"><link rel="stylesheet" href="{root}assets/style.css">
<header><div class="wrap"><a class="logo" href="{root}">명판 먼저</a><a href="{root}about/">자료와 한계</a></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap"><p>리콜 기록: <a href="https://www.safetykorea.kr/recall/recallBoard">국가기술표준원 제품안전정보센터</a><br>AI 답변: 출처: <a href="{GR}">GenRank.com</a></p>
<p class="dim">AI가 추천한 횟수는 품질이나 판매 순위가 아닙니다. 리콜 기록은 해당 모델과 제조 시기에 관한 것이며 브랜드 전체의 평가가 아닙니다.</p></div></footer>
{f'<script type="module" src="{root}assets/app.js"></script>' if script else ''}
</html>"""


def plate(label, href):
    return f"""<form class="plate" id="plate" role="search"><dl>
<div class="row ask"><dt><label for="model">모델명</label></dt><dd><input id="model" name="q" placeholder="예: ZP4620" aria-describedby="where" autocomplete="off" autocapitalize="characters" spellcheck="false" enterkeyhint="search"></dd></div>
</dl><p class="where" id="where">제품 뒷면이나 바닥에 붙은 표(명판)에 있어요. 제품 이름으로도 찾을 수 있어요.</p>
<button class="main">리콜 기록 확인</button><p class="other"><a href="{href}">{label}</a></p></form>"""


def topic_page(key, name, rows, g):
    latest = "".join(f'<li class="record"><p class="record-model">{e(r["model"] or "모델명 없음")}</p><p>{e(r["product"])}, {e(r["company"])}</p>'
                     f'<p class="dim">{r["date"]} 공표, {e(r["kind"])}</p><p class="links"><a href="{GOV}{r["uid"]}">대상 제조 시기와 환불 연락처 보기</a></p></li>' for r in rows[:20])
    if g and g["questions"]:
        s, week = summarize(g, rows), g["week"]
        said = len(s["said"])
        lead = (f'<p class="count">AI 답변 {s["total"]}개 중 리콜을 말한 답변은 <b>{said}개</b>. 같은 품목의 국내 리콜 기록은 <b>{len(rows)}건</b>.</p>'
                f'<p class="dim">{week} 주 측정, GenRank.com의 질문 {len(g["questions"])}개에 대한 답변을 모두 셌습니다.</p>')
        qs = "".join(f'<li class="record"><a href="{GR}/q/{q["slug"]}">{e(q["text"])}</a><p class="dim">답변 {len(q["answers"])}개, 리콜 언급 {sum(1 for a in q["answers"] if a["recall"])}개</p></li>' for q in g["questions"])
        quotes = "".join(f'<li class="record"><p>"{e(a["recall"])}"</p><p class="dim">{e(a["model"])}, <a href="{GR}/q/{q["slug"]}">원본 답변</a></p></li>' for q, a in s["said"][:5])
        bl = "".join(f'<li class="record"><p class="record-model"><a href="{GR}/e/{b["slug"]}">{e(b["name"])}</a></p><p>답변 {b["n"]}개가 추천. 이 이름이 들어간 {e(name)} 리콜 기록 {len(b["hits"])}건</p>'
                     f'<p class="links">' + "".join(f'<a href="{GOV}{r["uid"]}">{e((r["model"] or r["product"])[:28])}, {r["date"][:7]}</a>' for r in b["hits"][:3]) + '</p></li>' for b in s["matched"])
        ai = lead + (f'<section class="sect"><h2>AI가 추천한 이름 중 리콜 기록이 있는 곳</h2><p>추천받은 브랜드 {len(s["brands"])}곳을 리콜 사업자명, 제품명과 맞췄습니다. 브랜드 이름만으로는 알 수 없으니, 사려는 물건의 모델명으로 확인하세요.</p><ul class="records">{bl}</ul></section>' if bl
                     else f'<p>추천받은 브랜드 {len(s["brands"])}곳 가운데 이름이 그대로 맞는 리콜 기록은 없습니다.</p>')
        ai += (f'<section class="sect"><h2>리콜을 말한 답변</h2><ul class="records">{quotes}</ul></section>' if quotes else "")
        ai += f'<section class="sect"><h2>AI가 받은 질문</h2><ul class="records">{qs}</ul></section>'
        desc = f"{name} 추천 AI 답변 {s['total']}개 중 리콜을 말한 답변은 {said}개, 국내 리콜 기록은 {len(rows)}건. 중고로 사기 전에 모델명을 확인하세요. {week} 주 측정."
    else:
        why = "GenRank.com에 이 품목을 추천받는 질문이 없어 AI 답변은 세지 않았습니다." if g else "이번 주 AI 답변은 아직 읽어 오지 못했습니다."
        ai = f'<p class="count">{e(name)}의 국내 리콜 기록은 <b>{len(rows)}건</b>.</p><p>{why} 리콜 기록은 지금 확인할 수 있어요.</p>'
        desc = f"{name} 국내 리콜 기록 {len(rows)}건. 중고로 사기 전에 명판의 모델명을 확인하세요."
    body = f'<h1>중고 {e(name)}, 사기 전에 뒷면 모델명부터</h1>{plate("모델명을 모르면 최근 리콜 목록 보기", "#latest")}{ai}<section class="sect" id="latest"><h2>최근 {e(name)} 리콜</h2><ul class="records">{latest}</ul></section>'
    return page(f"p/{key}/", f"중고 {name} 리콜 확인 | 명판 먼저", desc, body), desc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "dist"))
    ap.add_argument("--recalls", default=str(ROOT / "data" / "recalls.json"))
    ap.add_argument("--genrank", default=str(ROOT / "data" / "genrank.json"))
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    rec = json.loads(pathlib.Path(a.recalls).read_text("utf-8"))
    gp = pathlib.Path(a.genrank)
    gen = json.loads(gp.read_text("utf-8"))["topics"] if gp.exists() else {}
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
    write("assets/recalls.json", json.dumps(dict(fetched=rec["fetched"], topics=[[k, n] for k, n, _, _ in TOPICS], rows=rows), ensure_ascii=False, separators=(",", ":")))

    paths = ["", "about/"]
    for i, (key, name, _, _) in enumerate(TOPICS):
        write(f"p/{key}/index.html", topic_page(key, name, by[i], gen.get(key))[0])
        paths.append(f"p/{key}/")
    uniq = {q["slug"]: q for g in gen.values() for q in g["questions"]}  # 한 질문이 두 품목에 걸치면 한 번만 센다
    total = sum(len(q["answers"]) for q in uniq.values())
    said = sum(1 for q in uniq.values() for x in q["answers"] if x["recall"])
    fact = (f'<section class="sect"><h2>묻지 않으면 AI는 리콜을 거의 말하지 않습니다</h2><p>질문 {len(uniq)}개는 모두 "추천해 줘" 같은 구매 질문이고, 리콜을 직접 묻지는 않았습니다. 추천만 듣고 사면 리콜은 따로 확인해야 합니다.</p><p class="dim">출처: <a href="{GR}">GenRank.com</a>, {max(g["week"] for g in gen.values())} 주 측정. 품목별 원본은 아래에서 볼 수 있어요.</p></section>' if total else "")
    hook = f'<p>물건을 추천한 AI 답변 {total:,}개 중 리콜을 말한 답변은 <b>{said:,}개</b>였습니다.</p>' if total else '<p>AI에게 추천받은 물건도 중고로 살 때는 따로 봐야 합니다.</p>'
    ex = [r for r in rec["items"] if re.fullmatch(r"[A-Z0-9-]{5,12}", r["model"])][:3]
    tl = "".join(f'<li><a href="p/{k}/">{e(n)}<span>리콜 {len(by[i])}건</span></a></li>' for i, (k, n, _, _) in enumerate(TOPICS))
    write("index.html", page("", "명판 먼저: 중고로 사기 전 리콜 확인", f"중고 물건의 모델명을 넣으면 국내 리콜 기록 {len(rows):,}건에서 찾아 주고, 판매자에게 물어볼 말까지 만들어 줍니다.",
          f'<h1>중고로 사기 전에, 모델명으로 리콜부터 확인하세요</h1>{hook}{plate("모델명을 모르면 품목에서 찾기", "#topics")}'
          f'<p class="try">최근 리콜된 모델: {"".join(f"""<a href="#q={e(r["model"])}">{e(r["model"])}</a>""" for r in ex)}</p>'
          f'<div id="result" aria-live="polite" hidden></div>{fact}<section class="sect" id="topics"><h2>어떤 물건을 사려고 하세요?</h2><ul class="topics">{tl}</ul></section>'))
    write("about/index.html", page("about/", "자료와 한계 | 명판 먼저", "명판 먼저가 쓰는 리콜 기록과 AI 답변 자료, 맞추는 방법, 알 수 없는 것을 적었습니다.",
          f'<h1>자료와 한계</h1><h3>리콜 기록</h3><p>국가기술표준원 제품안전정보센터의 국내 리콜 {len(rows):,}건을 {rec["fetched"]}에 읽었습니다. 자동차, 식품, 의약품, 화장품 리콜은 들어 있지 않습니다. 이 기록은 <a href="https://www.data.go.kr/data/15116894/openapi.do">공공데이터포털</a>에 이용허락범위 제한 없음으로 개방된 자료입니다.</p>'
          f'<h3>AI 답변</h3><p>GenRank.com이 매주 여러 AI 서비스에 같은 질문을 던져 모은 답변을 씁니다. 답변에 "리콜", "자발적 회수", "결함 보상" 중 하나가 있으면 리콜을 말한 것으로 셉니다. 이 숫자는 명판 먼저가 센 것이며 GenRank.com의 발표가 아닙니다.</p>'
          f'<h3>브랜드를 맞추는 방법</h3><p>AI가 추천한 이름이 같은 품목 리콜의 사업자명이나 제품명에 그대로 있을 때만 잇습니다. 상호가 다른 수입사 제품은 놓칠 수 있습니다.</p>'
          f'<h3>알 수 없는 것</h3><p>이미 수리나 교환을 받은 물건인지는 이 기록으로 알 수 없습니다. 그래서 판매자에게 물어볼 말을 함께 만듭니다. 입력한 모델명은 서버로 보내거나 저장하지 않습니다.</p>', script=False))
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f"<url><loc>{SITE}/{p}</loc><lastmod>{rec['fetched']}</lastmod></url>" for p in paths) + "</urlset>")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    print(f"화면 {len(paths)}개, 리콜 {len(rows)}건, 품목에 묶인 {len(rows)-len(by[-1])}건, AI 답변 {total}개")
    for i, (k, n, _, _) in enumerate(TOPICS):
        print(f"  {n} {len(by[i])}")


if __name__ == "__main__":
    main()
