"""Colour parsing: names, 'R,G,B', 'R G B', '#rrggbb', 'rgb(r,g,b)'."""
from __future__ import annotations

import re

# palette of the group's plot2-cont2.tex, plus common names
NAMED = {
    "black": (0, 0, 0), "b": (0, 0, 0), "bl": (0, 115, 153), "blue": (0, 115, 153),
    "nblue": (25, 49, 152), "red": (204, 0, 0), "yellow": (255, 191, 0), "green": (0, 153, 51),
    "gray1": (189, 189, 189), "gray2": (150, 150, 150), "gray3": (115, 115, 115),
    "gray4": (82, 82, 82), "gray5": (37, 37, 37), "light_cyan": (15, 140, 207),
    "dark_pink": (179, 46, 89), "dark_blue": (27, 83, 141), "deep_purple": (127, 1, 46),
    "sky_blue": (141, 212, 230), "crimson_red": (207, 50, 57), "rose_pink": (232, 99, 144),
    "coral": (245, 119, 130), "light_purple": (249, 133, 175), "muted_gray": (153, 144, 136),
    "beige": (205, 192, 183), "olive_green": (119, 152, 61), "lime": (174, 206, 105),
    # generic names
    "white": (255, 255, 255), "gray": (128, 128, 128), "grey": (128, 128, 128),
    "orange": (230, 120, 0), "purple": (120, 40, 140), "violet": (143, 0, 255),
    "magenta": (200, 0, 160), "pink": (230, 90, 150), "cyan": (0, 170, 200),
    "teal": (0, 128, 128), "brown": (140, 80, 30), "olive": (128, 128, 0),
    "navy": (0, 0, 128), "darkgreen": (0, 100, 0), "darkred": (139, 0, 0),
    "lightblue": (100, 170, 230), "gold": (212, 160, 0),
}

_NUM = r"\s*(\d{1,3})\s*"


def parse_color(spec) -> tuple[int, int, int]:
    """Return (r, g, b) 0-255 for a colour specification, or raise ValueError."""
    if spec is None or str(spec).strip() == "":
        raise ValueError("empty colour")
    s = str(spec).strip()
    key = s.lower().replace(" ", "_").replace("-", "_")
    if key in NAMED:
        return NAMED[key]
    if key.replace("_", "") in NAMED:
        return NAMED[key.replace("_", "")]
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", s)
    if m and (s.startswith("#") or not s.isdigit()):
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"(?:rgb|RGB)?\s*[\(\{\[]?" + _NUM + r"[,;\s]" + _NUM + r"[,;\s]" + _NUM + r"[\)\}\]]?", s)
    if m:
        rgb = tuple(int(v) for v in m.groups())
        if all(0 <= v <= 255 for v in rgb):
            return rgb
    raise ValueError(f"unknown colour '{s}' (use a name such as blue, 'R,G,B' or #rrggbb)")
