import sys
from PIL import Image, ImageDraw
src, prefix, out = sys.argv[1], sys.argv[2], sys.argv[3]
n = int(sys.argv[4]); per = 4
for s in range(0, n, per):
    sheet = Image.new("RGB", (2560, 1440), "white")
    d = ImageDraw.Draw(sheet)
    for k, i in enumerate(range(s + 1, min(s + per, n) + 1)):
        im = Image.open(f"{src}/{prefix}-{i}.png").convert("RGB")
        x, y = (k % 2) * 1280, (k // 2) * 720
        sheet.paste(im, (x, y)); d.rectangle([x, y, x + 60, y + 30], fill="red"); d.text((x + 8, y + 8), str(i), fill="white")
    sheet.save(f"{out}/sheet-{s // per + 1:02d}.png")
