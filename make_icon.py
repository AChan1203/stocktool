from PIL import Image, ImageDraw

S = 512
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
GOLD, LIGHT, DARK, BG = (217, 180, 91), (242, 230, 184), (20, 27, 60), (11, 15, 36)
d.ellipse((8, 8, S - 8, S - 8), fill=BG, outline=GOLD, width=18)
c, r = S / 2, S * 0.33
d.pieslice((c - r, c - r, c + r, c + r), 90, 270, fill=LIGHT)
d.pieslice((c - r, c - r, c + r, c + r), 270, 90, fill=DARK)
d.ellipse((c - r / 2, c - r, c + r / 2, c), fill=DARK)
d.ellipse((c - r / 2, c, c + r / 2, c + r), fill=LIGHT)
d.ellipse((c - r / 8, c - r / 2 - r / 8, c + r / 8, c - r / 2 + r / 8), fill=LIGHT)
d.ellipse((c - r / 8, c + r / 2 - r / 8, c + r / 8, c + r / 2 + r / 8), fill=DARK)
d.ellipse((c - r, c - r, c + r, c + r), outline=GOLD, width=8)
import math
for i in range(8):
    a = math.radians(i * 45)
    x, y = c + S * 0.41 * math.cos(a), c + S * 0.41 * math.sin(a)
    d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=GOLD)
im.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
im.save("icon.png")
print("ok")
