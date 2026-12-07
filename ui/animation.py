import math

from rich.text import Text

_GLYPH = (
    "1111100",
    "1100110",
    "1100110",
    "1111100",
    "1101100",
    "1100110",
    "1100011",
)


def spinning_r(frame: int) -> Text:
    """Render a compact, extruded R with a perspective-width rotation."""
    angle = frame * math.tau / 32
    width = max(1, round(7 * abs(math.cos(angle))))
    mirrored = math.cos(angle) < 0
    pixels: set[tuple[int, int]] = set()
    for y, row in enumerate(_GLYPH):
        for x, pixel in enumerate(row):
            if pixel == "1":
                projected = round((x if not mirrored else 6 - x) * (width - 1) / 6)
                pixels.add((projected, y))

    height = len(_GLYPH)
    depth = 2
    canvas = [[" " for _ in range(width + depth)] for _ in range(height + 1)]
    for x, y in pixels:
        for offset in range(depth, 0, -1):
            canvas[y][min(width + depth - 1, x + offset)] = "▪"
    for x, y in pixels:
        canvas[y][x] = "R"

    result = Text()
    for index, row in enumerate(canvas[:-1]):
        if index:
            result.append("\n")
        for character in row:
            style = "bold #1769d2" if character == "R" else "#082b5a"
            result.append(character, style=style)
    return result
