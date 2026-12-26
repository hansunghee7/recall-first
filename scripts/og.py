"""공유 그림(og.png)을 그린다. 만들 때만 쓰는 도구라 playwright와 Edge가 필요하다."""
from playwright.sync_api import sync_playwright
from build import APP, LOGO

LOGO = LOGO.replace("#0f6e56", "#fff").replace("#fbfbf9", "#0f6e56")
HTML = f"""<meta charset="utf-8"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@500;700;800&display=block">
<style>*{{box-sizing:border-box;margin:0}}body{{width:1200px;height:630px;padding:76px 84px;background:#0f6e56;color:#fff;font:700 40px 'Noto Sans KR';word-break:keep-all}}
.l{{display:flex;align-items:center;gap:22px;font-size:62px;font-weight:800;letter-spacing:-.03em}}svg{{width:118px;height:90px}}
h1{{font-size:78px;line-height:1.28;letter-spacing:-.03em;margin:58px 0 44px}}p{{font-weight:500;font-size:36px}}</style>
<div class="l">{LOGO}{APP}</div><h1>AI가 추천한 브랜드,<br>리콜 기록도 같이 봐요</h1><p>모델명만 넣으면 국내 리콜 기록을 찾아 드려요</p>"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    q = b.new_page(viewport={"width": 1200, "height": 630})
    q.set_content(HTML, wait_until="networkidle")
    q.evaluate("document.fonts.ready")
    q.screenshot(path="site/assets/og.png")
    b.close()
