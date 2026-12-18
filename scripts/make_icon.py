"""Draw the Paint4Kids icon (assets/paint4kids.png and .ico). Run once: uv run python scripts/make_icon.py"""

from pathlib import Path

from PIL import Image, ImageDraw

S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((40, 40, S - 40, S - 40), radius=200, fill=(255, 255, 255, 255), outline=(31, 95, 191, 255), width=40)
# A smiley drawn with thick black lines: the "coloring page".
d.ellipse((200, 230, 740, 770), outline=(0, 0, 0, 255), width=46)
d.ellipse((340, 380, 410, 470), fill=(0, 0, 0, 255))
d.ellipse((530, 380, 600, 470), fill=(0, 0, 0, 255))
d.arc((320, 420, 620, 680), 25, 155, fill=(0, 0, 0, 255), width=42)
# Colored crayon.
d.polygon([(620, 900), (930, 590), (990, 650), (680, 960)], fill=(46, 158, 91, 255))
d.polygon([(620, 900), (680, 960), (575, 1000)], fill=(255, 205, 80, 255))
img = img.resize((256, 256), Image.LANCZOS)

out = Path(__file__).resolve().parent.parent / "assets"
out.mkdir(exist_ok=True)
img.save(out / "paint4kids.png")
img.save(out / "paint4kids.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("wrote", out)
