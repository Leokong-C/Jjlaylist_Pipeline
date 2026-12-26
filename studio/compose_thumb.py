"""wide 일러스트 + 제목 → 1920x1080 유튜브 썸네일 (오늘의 날씨 로파이)

사용: compose_thumb.py src out title(\n 줄바꿈) sub [chip] [tag]
영어판: title=thumb_title_en, sub=한국어 제목, chip=thumb_chip_en, tag="Seoul Weather Lofi  ·  No Lyrics"
"""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

src, out, title, sub = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
W, H = 1920, 1080
SERIF = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
SANS = "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc"
SANS_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
KR = 1  # ttc index: JP0 KR1 SC2 TC3

img = Image.open(src).convert("RGB")
r = max(W / img.width, H / img.height)
img = img.resize((round(img.width * r), round(img.height * r)), Image.LANCZOS)
l, t = (img.width - W) // 2, (img.height - H) // 2
img = img.crop((l, t, l + W, t + H))

# left soft shade for legibility
shade = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(shade)
for x in range(W):
    a = max(0, 1 - x / (W * 0.55)) ** 1.6
    d.line([(x, 0), (x, H)], fill=int(170 * a))
img = Image.composite(Image.new("RGB", (W, H), (8, 10, 24)), img, shade)

f_tag = ImageFont.truetype(SANS, 40, index=KR)
f_title = ImageFont.truetype(SERIF, 104, index=KR)
f_sub = ImageFont.truetype(SANS, 44, index=KR)

def wrap(text, font, maxw, dr):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if dr.textlength(test, font=font) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = test
    return lines + [cur]

layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
dr = ImageDraw.Draw(layer)
x, y = 120, 330
TAG = sys.argv[6] if len(sys.argv) > 6 and sys.argv[6] else "Playlist  ·  가사 없음"
dr.text((x, y), TAG, font=f_tag, fill=(255, 236, 205, 235)); y += 82
size = 104
while size > 72:                       # 줄바꿈(\n) 단위로 한 줄에 들어가도록 글자 크기 자동 조절
    f_title = ImageFont.truetype(SERIF, size, index=KR)
    if all(len(wrap(p, f_title, 1260, dr)) == 1 for p in title.split("\n")):
        break
    size -= 4
for line in [l for part in title.split("\n") for l in wrap(part, f_title, 1260, dr)]:
    dr.text((x, y), line, font=f_title, fill=(255, 250, 240, 255)); y += round(size * 1.27)
y += 26
dr.line([(x, y), (x + 120, y)], fill=(255, 205, 140, 230), width=4); y += 34
dr.text((x, y), sub, font=f_sub, fill=(230, 232, 245, 235))

# soft glow behind text
glow = layer.split()[3].filter(ImageFilter.GaussianBlur(14))
img.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0), glow.point(lambda v: int(v * 0.55)))
img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")

# 날짜·날씨 칩 (Muse V1 브랜드: 남색 #101626 바탕, 금색 #F0C46E 글자)
if len(sys.argv) > 5 and sys.argv[5]:
    cd = ImageDraw.Draw(img, "RGBA")
    f_chip = ImageFont.truetype(SANS_B, 40, index=KR)
    txt = sys.argv[5]
    tw = cd.textlength(txt, font=f_chip)
    x0, y0, ph, pw = 80, 72, 76, 34
    cd.rounded_rectangle([x0, y0, x0 + tw + pw * 2, y0 + ph], radius=ph // 2, fill=(16, 22, 38, 235), outline=(240, 196, 110, 150), width=2)
    cd.text((x0 + pw, y0 + ph / 2), txt, font=f_chip, fill=(240, 196, 110, 255), anchor="lm")
img.save(out, quality=94)
print(out, img.size)
