"""공유 그림(og.png)을 그린다. Pillow와 윈도 맑은 고딕을 쓴다."""
from PIL import Image, ImageDraw, ImageFont
B = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
im = Image.new("RGB", (1200, 630), "#d3d7d8"); d = ImageDraw.Draw(im)
d.rounded_rectangle((60, 60, 1140, 570), 24, fill="#eceeee", outline="#15181a", width=6)
for x in (92, 1108): d.ellipse((x - 11, 81, x + 11, 103), outline="#15181a", width=4)
d.rectangle((120, 130, 1080, 290), outline="#15181a", width=4); d.line((340, 130, 340, 290), fill="#15181a", width=4)
d.text((155, 182), "모델명", font=B(46), fill="#15181a"); d.rectangle((343, 133, 1077, 287), fill="#fff")
d.text((380, 168), "사기 전에 확인", font=B(66), fill="#15181a")
d.text((120, 345), "명판 먼저", font=B(96), fill="#15181a"); d.text((124, 480), "중고 물건의 리콜 기록 찾기", font=B(40), fill="#4b5256")
s = Image.new("RGBA", (330, 110)); t = ImageDraw.Draw(s); t.rounded_rectangle((4, 4, 325, 105), 10, outline="#c4230f", width=8); t.text((40, 20), "리콜 기록", font=B(56), fill="#c4230f")
s = s.rotate(5, expand=True, resample=Image.BICUBIC); im.paste(s, (730, 385), s)
im.save("site/assets/og.png", optimize=True)
