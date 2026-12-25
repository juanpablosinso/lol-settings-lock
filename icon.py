"""Draws the program icon: a golden L with a padlock in the color of the state.

Run "python icon.py" to write icon.ico for the EXE build.
"""

from PIL import Image, ImageDraw

from settings_files import LOCKED, MISSING, PARTIAL, UNLOCKED

SCALE = 16  # drawn on a 64 x 64 grid at 16 times the size, then smoothly reduced
CANVAS_SIZE = (64 * SCALE, 64 * SCALE)
EXE_ICON_SIZES = [(size, size) for size in (16, 20, 24, 32, 40, 48, 64, 128, 256)]

BACKGROUND_COLOR = "#0B2038"
GOLD_TOP = "#F0D080"
GOLD_BOTTOM = "#BE8E3A"
STATE_COLORS = {
    LOCKED: "#2ECC71",
    UNLOCKED: "#FF7A1A",
    PARTIAL: "#F0353B",
    MISSING: "#93A1A8",
}


def draw_icon(state, size=64):
    """The padlock is closed when locked and open otherwise."""
    image = Image.new("RGBA", CANVAS_SIZE)
    _rounded_box(ImageDraw.Draw(image), (0, 0, 64, 64), 13, BACKGROUND_COLOR)
    _draw_letter(image)
    _draw_padlock(ImageDraw.Draw(image), STATE_COLORS[state], closed=state == LOCKED)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def _draw_letter(image):
    mask = Image.new("L", CANVAS_SIZE)
    draw = ImageDraw.Draw(mask)
    _rounded_box(draw, (9, 9, 21, 55), 1.5, 255)
    _rounded_box(draw, (9, 43, 55, 55), 1.5, 255)
    gold = Image.composite(
        Image.new("RGBA", CANVAS_SIZE, GOLD_BOTTOM),
        Image.new("RGBA", CANVAS_SIZE, GOLD_TOP),
        Image.linear_gradient("L").resize(CANVAS_SIZE),
    )
    image.paste(gold, mask=mask)


def _draw_padlock(draw, color, closed):
    top = 9 if closed else 7
    right_leg_end = 24 if closed else top + 11
    draw.arc(_scaled((31.5, top, 51.5, top + 20)), 180, 360, fill=color, width=5 * SCALE)
    draw.rectangle(_scaled((31.5, top + 9.5, 36.5, 24)), fill=color)
    draw.rectangle(_scaled((46.5, top + 9.5, 51.5, right_leg_end)), fill=color)
    _rounded_box(draw, (27, 22, 56, 39), 3.5, color)


def _rounded_box(draw, box, radius, color):
    draw.rounded_rectangle(_scaled(box), radius=radius * SCALE, fill=color)


def _scaled(box):
    return [value * SCALE for value in box]


if __name__ == "__main__":
    draw_icon(LOCKED, size=256).save("icon.ico", sizes=EXE_ICON_SIZES)
