from icon import STATE_COLORS, draw_icon


def test_every_state_has_its_own_icon():
    icons = {draw_icon(state).tobytes() for state in STATE_COLORS}
    assert len(icons) == 4


def test_icon_keeps_transparent_corners():
    assert draw_icon("locked", size=32).getpixel((0, 0))[3] < 128
