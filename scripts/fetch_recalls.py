"""국가기술표준원 제품안전정보센터의 국내 리콜 목록을 천천히 받아 data/recalls.json에 쌓는다.

처음 한 번은 전체를, 그다음부터는 이미 아는 번호가 나올 때까지만 읽는다.
사용: python scripts/fetch_recalls.py [--full] [--pages N]
"""
import argparse, html, json, pathlib, re, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "recalls.json"
BASE = "https://www.safetykorea.kr/recall/recallBoard"
UA = "recall-first/1.0 (weekly public recall reader)"


def get(url, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(5 * (n + 1))


def clean(s):
    s = re.sub(r"<!--.*?-->", " ", s, flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def parse_list(page):
    rows = []
    for m in re.finditer(r"<tr[^>]*goDetail\('(\d+)'\)[^>]*>(.*?)</tr>", page, re.S):
        tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", m[2], re.S)]
        if len(tds) != 8:
            raise ValueError(f"목록 모양이 바뀌었다: 칸 {len(tds)}개")
        rows.append(dict(uid=m[1], product=tds[2], model=tds[3], company=tds[4],
                         kind=tds[5], barcode=tds[6].strip("- "), date=tds[7]))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--pages", type=int, default=600)
    a = ap.parse_args()
    have = {} if a.full or not OUT.exists() else {r["uid"]: r for r in json.loads(OUT.read_text("utf-8"))["items"]}
    for n in range(a.pages):
        q = urllib.parse.urlencode(dict(selectedOption=0, textWord="", pageNo=n))
        rows = parse_list(get(f"{BASE}?{q}"))
        new = [r for r in rows if r["uid"] not in have]
        have.update({r["uid"]: r for r in new})
        if n % 25 == 0:
            print(n, len(have), flush=True)
        if not new:
            break
        time.sleep(0.9)
    items = sorted(have.values(), key=lambda r: (r["date"], int(r["uid"])), reverse=True)
    OUT.write_text(json.dumps(dict(source=BASE, fetched=time.strftime("%Y-%m-%d"), items=items), ensure_ascii=False, indent=0), "utf-8")
    print("끝", len(items))


if __name__ == "__main__":
    main()
