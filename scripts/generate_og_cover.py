"""Generate the branded 1200x630 OpenGraph cover (frontend/public/og-cover.png) with Pillow.

Run from the repo root with the backend venv (Pillow is already a backend dependency):
    backend/.venv/Scripts/python.exe scripts/generate_og_cover.py      # Windows
    backend/.venv/bin/python scripts/generate_og_cover.py              # Linux

The PNG is committed as a static asset; regenerate only when branding changes.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1200, 630
SLATE = (15, 23, 42)        # #0F172A
SLATE_LIGHT = (30, 41, 59)  # #1E293B
GREEN = (22, 163, 74)       # #16A34A
GREEN_SOFT = (209, 250, 229)
AMBER = (245, 158, 11)      # #F59E0B
WHITE = (255, 255, 255)
MUTED = (203, 213, 225)     # slate-300

OUTPUT = Path(__file__).resolve().parent.parent / "frontend" / "public" / "og-cover.png"

FONT_CANDIDATES_BOLD = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "DejaVuSans-Bold.ttf",
]
FONT_CANDIDATES_REGULAR = [
    "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "DejaVuSans.ttf",
]


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def draw_background(img: Image.Image) -> None:
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        draw.line([(0, y), (WIDTH, y)], fill=lerp(SLATE, SLATE_LIGHT, t))
    # Soft brand glow circles (drawn on an overlay for translucency).
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.ellipse((820, -180, 1420, 420), fill=GREEN + (46,))
    odraw.ellipse((-160, 380, 360, 900), fill=AMBER + (30,))
    odraw.ellipse((980, 420, 1300, 740), fill=GREEN + (36,))
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"), (0, 0))


def draw_shopping_bag(draw: ImageDraw.ImageDraw) -> None:
    """Stylized green shopping bag with amber handle on the right side."""
    cx, cy = 985, 300
    # Handle
    draw.arc((cx - 78, cy - 168, cx + 78, cy - 12), start=180, end=360, fill=AMBER, width=16)
    # Bag body
    draw.rounded_rectangle((cx - 128, cy - 92, cx + 128, cy + 148), radius=30, fill=GREEN)
    draw.rounded_rectangle((cx - 128, cy - 92, cx + 128, cy - 52), radius=18, fill=(21, 128, 61))
    # White check mark on the bag
    draw.line([(cx - 46, cy + 22), (cx - 10, cy + 62), (cx + 58, cy - 26)], fill=WHITE, width=18, joint="curve")
    # Small amber price tag
    draw.rounded_rectangle((cx + 62, cy + 78, cx + 168, cy + 128), radius=16, fill=AMBER)
    tag_font = load_font(FONT_CANDIDATES_BOLD, 30)
    draw.text((cx + 115, cy + 103), "-30%", font=tag_font, fill=SLATE, anchor="mm")


def draw_chip(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, bg: tuple, fg: tuple, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0] + 44
    draw.rounded_rectangle((x, y, x + w, y + 54), radius=27, fill=bg)
    draw.text((x + 22, y + 27), text, font=font, fill=fg, anchor="lm")
    return x + w + 16


def main() -> None:
    img = Image.new("RGB", (WIDTH, HEIGHT), SLATE)
    draw_background(img)
    draw = ImageDraw.Draw(img)

    draw_shopping_bag(draw)

    # Amber badge
    badge_font = load_font(FONT_CANDIDATES_BOLD, 26)
    badge_text = "CLICK & COLLECT"
    bbox = draw.textbbox((0, 0), badge_text, font=badge_font)
    badge_w = bbox[2] - bbox[0] + 48
    draw.rounded_rectangle((72, 78, 72 + badge_w, 132), radius=27, fill=AMBER)
    draw.text((96, 105), badge_text, font=badge_font, fill=SLATE, anchor="lm")

    # Brand title
    title_font = load_font(FONT_CANDIDATES_BOLD, 92)
    draw.text((72, 168), "Yelkadosh", font=title_font, fill=WHITE)
    draw.text((72, 268), "Market", font=title_font, fill=GREEN_SOFT)

    # Uzbek tagline
    sub_font = load_font(FONT_CANDIDATES_REGULAR, 38)
    draw.text((72, 396), "Oldindan band qiling — navbatsiz olib keting", font=sub_font, fill=MUTED)

    # Feature chips
    chip_font = load_font(FONT_CANDIDATES_BOLD, 27)
    x = 72
    x = draw_chip(draw, x, 486, "20–30 daqiqada tayyor", GREEN, WHITE, chip_font)
    x = draw_chip(draw, x, 486, "3% keshbek", AMBER, SLATE, chip_font)
    draw_chip(draw, x, 486, "@yelkadosh_market_", SLATE_LIGHT, MUTED, chip_font)

    # Bottom accent bar
    draw.rectangle((0, HEIGHT - 12, WIDTH, HEIGHT), fill=GREEN)
    draw.rectangle((0, HEIGHT - 12, 320, HEIGHT), fill=AMBER)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUTPUT, format="PNG", optimize=True)
    print(f"OK: {OUTPUT} ({WIDTH}x{HEIGHT})")


if __name__ == "__main__":
    main()
