"""Deterministic local pixel-art asset generator for Unscripted (Iteration 002).

Generates 100% original, zero-cost, offline pixel-art PNG spritesheets, tilesets,
character portraits, manifest.json, and LICENSES.md using Python + Pillow + NumPy.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SPRITES_DIR = ASSETS / "sprites"
TILES_DIR = ASSETS / "tiles"
PORTRAITS_DIR = ASSETS / "portraits"

TILE = 32

OUTLINE = (12, 17, 16, 255)
SHADOW = (9, 13, 12, 155)


def rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


SURVIVORS = [
    {
        "id": 0,
        "key": "alpha",
        "name": "Alpha",
        "accent": "#66d2c4",
        "accent_dark": "#337a72",
        "accent_light": "#a8efe5",
        "coat": "#394741",
        "coat_dark": "#232d29",
        "coat_light": "#53655d",
        "skin": "#c8b094",
        "skin_dark": "#967e64",
        "hair": "#2a2726",
        "pants": "#212726",
        "style": "hood_scarf",
    },
    {
        "id": 1,
        "key": "beta",
        "name": "Beta",
        "accent": "#e6a952",
        "accent_dark": "#946525",
        "accent_light": "#f7d49a",
        "coat": "#3d3c3a",
        "coat_dark": "#262524",
        "coat_light": "#5a5753",
        "skin": "#d1b393",
        "skin_dark": "#9d7f60",
        "hair": "#4d3629",
        "pants": "#282624",
        "style": "vest_bandana",
    },
    {
        "id": 2,
        "key": "gamma",
        "name": "Gamma",
        "accent": "#c29be6",
        "accent_dark": "#745294",
        "accent_light": "#e3cdf7",
        "coat": "#453e4a",
        "coat_dark": "#2b262f",
        "coat_light": "#615868",
        "skin": "#bfa388",
        "skin_dark": "#8c725a",
        "hair": "#1f1d24",
        "pants": "#25222a",
        "style": "poncho",
    },
    {
        "id": 3,
        "key": "delta",
        "name": "Delta",
        "accent": "#a6cf6b",
        "accent_dark": "#5e7d34",
        "accent_light": "#d1ecaa",
        "coat": "#3d4637",
        "coat_dark": "#262d22",
        "coat_light": "#57644f",
        "skin": "#ccb39a",
        "skin_dark": "#977f67",
        "hair": "#3c3128",
        "pants": "#242921",
        "style": "beanie_pack",
    },
]

SURVIVOR_FRAMES = [
    "idle",
    "walk_s0",
    "walk_s1",
    "walk_n",
    "walk_e",
    "gather",
    "eat",
    "rest",
    "melee",
    "give",
    "fallen",
]


def add_outline(img: Image.Image, outline_color=OUTLINE) -> Image.Image:
    """Adds a crisp 1px dark pixel-art outline around opaque pixels."""
    arr = np.array(img)
    alpha = arr[:, :, 3] > 200
    h, w = alpha.shape
    out = arr.copy()
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        shifted = np.zeros_like(alpha)
        y0 = max(0, dy)
        y1 = h + min(0, dy)
        x0 = max(0, dx)
        x1 = w + min(0, dx)
        shifted[y0:y1, x0:x1] = alpha[y0 - dy : y1 - dy, x0 - dx : x1 - dx]
        border = shifted & (~alpha)
        out[border] = outline_color
    return Image.fromarray(out, "RGBA")


def px(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, color):
    if w > 0 and h > 0:
        draw.rectangle([x, y, x + w - 1, y + h - 1], fill=color)


def draw_survivor_frame(spec: dict, frame_name: str) -> Image.Image:
    base = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)

    acc = rgba(spec["accent"])
    acc_d = rgba(spec["accent_dark"])
    acc_l = rgba(spec["accent_light"])
    coat = rgba(spec["coat"])
    coat_d = rgba(spec["coat_dark"])
    coat_l = rgba(spec["coat_light"])
    skin = rgba(spec["skin"])
    skin_d = rgba(spec["skin_dark"])
    hair = rgba(spec["hair"])
    pants = rgba(spec["pants"])
    boots = rgba("#191d1c")
    style = spec["style"]

    if frame_name == "fallen":
        # Grounded fallen survivor (desaturated prone silhouette)
        px(d, 5, 20, 22, 6, coat_d)
        px(d, 7, 19, 14, 5, coat)
        px(d, 19, 18, 6, 6, skin_d)
        px(d, 22, 18, 3, 5, hair)
        px(d, 13, 19, 5, 3, acc_d)
        px(d, 5, 22, 5, 3, boots)
        outlined = add_outline(base)
        canvas = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
        cd = ImageDraw.Draw(canvas)
        cd.ellipse([4, 21, 27, 27], fill=SHADOW)
        canvas.alpha_composite(outlined)
        return canvas

    # Pose offsets
    bob = 0
    leg_l_dy = 0
    leg_r_dy = 0
    facing = "s"
    crouch = 0

    if frame_name == "walk_s0":
        bob = -1
        leg_l_dy = -2
        leg_r_dy = 1
    elif frame_name == "walk_s1":
        bob = -1
        leg_l_dy = 1
        leg_r_dy = -2
    elif frame_name == "walk_n":
        facing = "n"
        bob = -1
        leg_l_dy = -1
    elif frame_name == "walk_e":
        facing = "e"
        bob = -1
        leg_l_dy = -1
        leg_r_dy = 1
    elif frame_name == "gather":
        crouch = 3
    elif frame_name == "rest":
        crouch = 5
    elif frame_name == "melee":
        facing = "e"
    elif frame_name == "give":
        facing = "e"

    y0 = bob + crouch

    # Legs & boots
    if frame_name == "rest":
        px(d, 10, 23, 12, 4, pants)
        px(d, 9, 25, 4, 3, boots)
        px(d, 19, 25, 4, 3, boots)
    elif facing == "e":
        px(d, 12, 21 + y0 + leg_l_dy, 4, 6 - crouch // 2, pants)
        px(d, 16, 21 + y0 + leg_r_dy, 4, 6 - crouch // 2, pants)
        px(d, 12, 26 + leg_l_dy, 4, 3, boots)
        px(d, 16, 26 + leg_r_dy, 5, 3, boots)
    else:
        px(d, 11, 21 + y0 + leg_l_dy, 4, 6 - crouch // 2, pants)
        px(d, 17, 21 + y0 + leg_r_dy, 4, 6 - crouch // 2, pants)
        px(d, 11, 26 + leg_l_dy, 4, 3, boots)
        px(d, 17, 26 + leg_r_dy, 4, 3, boots)

    # Backpack for Delta (behind torso when facing e or s, visible on n)
    if style == "beanie_pack" and facing == "e":
        px(d, 8, 14 + y0, 4, 8, coat_d)
        px(d, 8, 15 + y0, 3, 2, acc)

    # Torso & distinctive outfit silhouette
    if style == "poncho":
        # Wide asymmetrical poncho
        px(d, 8, 13 + y0, 16, 8, coat)
        px(d, 9, 12 + y0, 14, 3, coat_l)
        px(d, 8, 19 + y0, 16, 2, coat_d)
        px(d, 11, 21 + y0, 10, 2, coat_d)
        # Lavender shoulder clasp & diagonal trim
        px(d, 10, 14 + y0, 4, 2, acc)
        px(d, 14, 16 + y0, 4, 2, acc_d)
        px(d, 11, 14 + y0, 2, 1, acc_l)
    elif style == "hood_scarf":
        # Long field coat
        px(d, 10, 13 + y0, 12, 10, coat)
        px(d, 10, 13 + y0, 5, 9, coat_l)
        px(d, 17, 14 + y0, 5, 9, coat_d)
        # Signature turquoise scarf
        px(d, 10, 12 + y0, 12, 3, acc)
        px(d, 11, 12 + y0, 6, 1, acc_l)
        px(d, 16, 15 + y0, 3, 4, acc_d)
    elif style == "vest_bandana":
        # Tactical jacket + quilted vest
        px(d, 9, 13 + y0, 14, 9, coat)
        px(d, 11, 13 + y0, 10, 8, coat_d)
        px(d, 12, 14 + y0, 8, 2, coat_l)
        px(d, 12, 17 + y0, 8, 2, coat_l)
        # Amber bandana at neck
        px(d, 11, 12 + y0, 10, 2, acc)
        px(d, 14, 14 + y0, 4, 2, acc)
        px(d, 13, 12 + y0, 4, 1, acc_l)
    else:
        # Short jacket + pack straps
        px(d, 10, 13 + y0, 12, 8, coat)
        px(d, 10, 13 + y0, 5, 7, coat_l)
        px(d, 12, 13 + y0, 2, 8, acc_d)
        px(d, 18, 13 + y0, 2, 8, acc_d)
        px(d, 12, 14 + y0, 8, 2, acc)

    if style == "beanie_pack" and facing == "n":
        px(d, 11, 14 + y0, 10, 8, coat_d)
        px(d, 12, 15 + y0, 8, 2, acc)

    # Arms & action poses
    if frame_name == "gather":
        px(d, 8, 16 + y0, 3, 6, coat_d)
        px(d, 21, 16 + y0, 3, 6, coat_d)
        px(d, 9, 21 + y0, 3, 2, skin)
        px(d, 20, 21 + y0, 3, 2, skin)
    elif frame_name == "eat":
        px(d, 8, 14 + y0, 3, 5, coat_d)
        px(d, 20, 12 + y0, 3, 5, coat_d)
        px(d, 18, 10 + y0, 3, 3, skin)
        px(d, 16, 10 + y0, 2, 2, rgba("#f2c683"))
    elif frame_name == "melee":
        # Extended arm + improvised iron bar + motion arc
        px(d, 20, 14 + y0, 5, 3, coat_l)
        px(d, 24, 14 + y0, 2, 3, skin)
        px(d, 25, 9 + y0, 2, 9, rgba("#9ea8a4"))
        px(d, 27, 8 + y0, 2, 4, rgba("#f2e6cf"))
        px(d, 28, 12 + y0, 2, 6, rgba("#d4a259", 220))
    elif frame_name == "give":
        # Extended arm holding bright amber ration bundle
        px(d, 20, 15 + y0, 5, 3, coat_l)
        px(d, 24, 15 + y0, 2, 2, skin)
        px(d, 25, 13 + y0, 4, 4, rgba("#e6a952"))
        px(d, 26, 14 + y0, 2, 2, rgba("#fff0c4"))
    else:
        px(d, 8, 14 + y0, 2, 6, coat_d)
        px(d, 22, 14 + y0, 2, 6, coat_d)

    # Head
    hy = 4 + y0
    px(d, 11, hy, 10, 8, skin)
    px(d, 11, hy + 6, 10, 2, skin_d)

    if facing == "n":
        px(d, 11, hy, 10, 8, hair)
    elif facing == "e":
        px(d, 11, hy, 7, 3, hair)
        px(d, 11, hy, 4, 7, hair)
        # Eye facing east
        px(d, 18, hy + 4, 2, 2, rgba("#151a19"))
    else:
        px(d, 11, hy, 10, 3, hair)
        # Eyes facing south
        px(d, 13, hy + 4, 2, 2, rgba("#151a19"))
        px(d, 17, hy + 4, 2, 2, rgba("#151a19"))

    # Headgear accents
    if style == "hood_scarf":
        px(d, 10, hy - 1, 12, 3, coat)
        px(d, 10, hy, 2, 6, coat_d)
        px(d, 20, hy, 2, 6, coat_d)
        px(d, 11, hy - 1, 6, 1, coat_l)
    elif style == "beanie_pack":
        px(d, 10, hy - 1, 12, 4, coat_d)
        px(d, 10, hy + 2, 12, 1, acc)
        px(d, 12, hy - 1, 6, 2, coat_l)
    elif style == "vest_bandana":
        # Hair highlight
        px(d, 12, hy, 5, 1, rgba("#7a5842"))
    elif style == "poncho":
        # Subtle hood trim
        px(d, 10, hy, 12, 2, coat_d)
        px(d, 12, hy, 4, 1, acc_d)

    outlined = add_outline(base)
    canvas = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    cd = ImageDraw.Draw(canvas)
    cd.ellipse([8, 25, 23, 30], fill=SHADOW)
    canvas.alpha_composite(outlined)
    return canvas


def build_survivors_sheet() -> Image.Image:
    sheet = Image.new("RGBA", (TILE * len(SURVIVOR_FRAMES), TILE * len(SURVIVORS)), (0, 0, 0, 0))
    for r, spec in enumerate(SURVIVORS):
        for c, frame_name in enumerate(SURVIVOR_FRAMES):
            sprite = draw_survivor_frame(spec, frame_name)
            sheet.paste(sprite, (c * TILE, r * TILE))
    return sheet


def draw_wolf_frame(pose: str) -> Image.Image:
    base = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)

    fur_d = rgba("#3d2824")
    fur = rgba("#694137")
    fur_l = rgba("#945e4d")
    mane = rgba("#2b1d1b")
    eye = rgba("#ff9966")
    fang = rgba("#ebe4d4")

    if pose in ("south_0", "south_1", "north_0", "north_1"):
        step = 1 if pose.endswith("1") else 0
        # Front/back compact stalker
        px(d, 10, 11, 12, 11, fur)
        px(d, 11, 10, 10, 4, mane)
        px(d, 12, 12, 8, 6, fur_l)
        # Ears
        px(d, 10, 7, 3, 4, fur_d)
        px(d, 19, 7, 3, 4, fur_d)
        # Legs
        px(d, 10, 21 - step, 3, 6, fur_d)
        px(d, 19, 21 + step, 3, 6, fur_d)
        if pose.startswith("south"):
            px(d, 12, 15, 2, 2, eye)
            px(d, 18, 15, 2, 2, eye)
            px(d, 14, 18, 4, 2, fur_d)
        else:
            px(d, 14, 18, 4, 5, mane)
    else:
        # Side-facing gaunt wolf (east)
        lunge = 2 if pose == "attack" else 0
        stride = -2 if pose == "run_0" else (2 if pose == "run_1" else 0)
        # Tail
        px(d, 3, 13, 5, 3, mane)
        px(d, 2, 12, 3, 2, fur_d)
        # Torso
        px(d, 7 + lunge, 13, 14, 7, fur)
        px(d, 9 + lunge, 12, 11, 3, mane)
        px(d, 9 + lunge, 14, 10, 4, fur_l)
        # Head & snout
        px(d, 18 + lunge, 10, 7, 7, fur)
        px(d, 23 + lunge, 13, 4, 4, fur_d)
        px(d, 19 + lunge, 7, 3, 4, mane)
        px(d, 22 + lunge, 12, 2, 2, eye)
        if pose == "attack":
            px(d, 25 + lunge, 15, 2, 2, fang)
            px(d, 27, 10, 2, 9, rgba("#c45143", 220))
        # Legs
        px(d, 8 + stride, 19, 3, 7, fur_d)
        px(d, 12 - stride, 20, 3, 6, mane)
        px(d, 17 - stride, 19, 3, 7, fur_d)
        px(d, 20 + stride, 20, 3, 6, mane)

    outlined = add_outline(base)
    canvas = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    cd = ImageDraw.Draw(canvas)
    cd.ellipse([5, 23, 26, 29], fill=SHADOW)
    canvas.alpha_composite(outlined)
    return canvas


def build_enemies_sheet() -> Image.Image:
    poses = [
        ["idle", "run_0", "run_1", "attack"],
        ["south_0", "south_1", "north_0", "north_1"],
    ]
    sheet = Image.new("RGBA", (TILE * 4, TILE * 2), (0, 0, 0, 0))
    for r, row in enumerate(poses):
        for c, pose in enumerate(row):
            sheet.paste(draw_wolf_frame(pose), (c * TILE, r * TILE))
    return sheet


def draw_resource_frame(qty: int) -> Image.Image:
    base = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)

    leaf_d = rgba("#263828")
    leaf = rgba("#3e593d")
    leaf_l = rgba("#5e7e54")
    stem = rgba("#47372a")
    berry = rgba("#d9874c")
    berry_hi = rgba("#f7d496")

    # Woody base & foliage mass scaled subtly by quantity
    px(d, 14, 21, 4, 5, stem)
    if qty >= 3:
        d.ellipse([6, 9, 25, 24], fill=leaf_d)
        d.ellipse([8, 10, 23, 21], fill=leaf)
        d.ellipse([10, 11, 18, 16], fill=leaf_l)
        berries = [(11, 13), (18, 12), (14, 17), (20, 17), (10, 19)]
    elif qty == 2:
        d.ellipse([7, 11, 24, 24], fill=leaf_d)
        d.ellipse([9, 12, 22, 21], fill=leaf)
        d.ellipse([11, 13, 17, 17], fill=leaf_l)
        berries = [(12, 14), (19, 15), (15, 19)]
    else:
        d.ellipse([9, 14, 22, 24], fill=leaf_d)
        d.ellipse([11, 15, 20, 21], fill=leaf)
        berries = [(14, 17), (18, 18)]

    for bx, by in berries:
        px(d, bx, by, 3, 3, berry)
        px(d, bx, by, 1, 1, berry_hi)

    outlined = add_outline(base)
    canvas = Image.new("RGBA", (TILE, TILE), (0, 0, 0, 0))
    cd = ImageDraw.Draw(canvas)
    cd.ellipse([7, 22, 25, 28], fill=SHADOW)
    canvas.alpha_composite(outlined)
    return canvas


def build_resources_sheet() -> Image.Image:
    sheet = Image.new("RGBA", (TILE * 3, TILE), (0, 0, 0, 0))
    for i, qty in enumerate((3, 2, 1)):
        sheet.paste(draw_resource_frame(qty), (i * TILE, 0))
    return sheet


def build_terrain_sheet() -> Image.Image:
    """8 walkable 32x32 terrain variants (no false obstacles)."""
    rng = np.random.default_rng(202602)
    sheet = Image.new("RGBA", (TILE * 8, TILE), (0, 0, 0, 0))

    palettes = [
        ("#1d2621", "#25302a", "#171f1b", "#313d35"),  # 0: cracked dry earth
        ("#202924", "#29332d", "#19211d", "#364038"),  # 1: dusty ash soil
        ("#1e2922", "#28362c", "#18211b", "#394d3b"),  # 2: sparse dead grass
        ("#1c2722", "#24332a", "#16201b", "#3b5240"),  # 3: muted lichen moss
        ("#272c27", "#323730", "#1f2420", "#41453c"),  # 4: gravel path
        ("#252a29", "#2e3433", "#1c2120", "#3d4442"),  # 5: weathered asphalt
        ("#232924", "#2c322c", "#1b201c", "#3a3e35"),  # 6: worn dirt tracks
        ("#1f2721", "#28322a", "#171f1a", "#374236"),  # 7: dry scrub soil
    ]

    for idx, (c_base, c_mid, c_dark, c_hi) in enumerate(palettes):
        tile = Image.new("RGBA", (TILE, TILE), rgba(c_base))
        d = ImageDraw.Draw(tile)
        # Organic subtle grain
        for _ in range(90):
            x = int(rng.integers(0, TILE))
            y = int(rng.integers(0, TILE))
            col = rgba(c_mid if rng.random() > 0.45 else c_dark)
            px(d, x, y, int(rng.integers(1, 3)), 1, col)

        if idx == 0:
            # Fine flat dry earth crack
            for cx, cy in ((5, 9), (6, 10), (7, 11), (8, 11), (9, 12), (20, 21), (21, 22), (22, 22)):
                px(d, cx, cy, 1, 1, rgba(c_dark))
        elif idx == 2:
            # Short flat grass blades
            for gx, gy in ((6, 10), (18, 22), (24, 9), (12, 24)):
                px(d, gx, gy, 1, 3, rgba(c_hi))
                px(d, gx + 2, gy + 1, 1, 2, rgba(c_mid))
        elif idx == 3:
            # Flat moss patch
            d.ellipse([7, 11, 17, 19], fill=rgba(c_mid))
            px(d, 10, 14, 3, 2, rgba(c_hi))
        elif idx == 4:
            # Gravel speckles
            for _ in range(28):
                px(d, int(rng.integers(2, 30)), int(rng.integers(2, 30)), 2, 1, rgba(c_hi))
        elif idx == 5:
            # Flat asphalt slab seam
            px(d, 0, 15, 32, 1, rgba(c_dark))
            px(d, 15, 0, 1, 15, rgba(c_dark))
            px(d, 4, 16, 8, 1, rgba(c_hi))
        elif idx == 6:
            # Faint boot/wheel dust tracks
            px(d, 3, 10, 26, 2, rgba(c_dark))
            px(d, 3, 20, 26, 2, rgba(c_dark))
        elif idx == 7:
            # Tiny flat pebbles & dry twig
            px(d, 9, 19, 4, 1, rgba("#463b30"))
            px(d, 21, 11, 2, 2, rgba(c_hi))

        # Very subtle corner tick for quiet grid legibility
        px(d, 0, 0, 1, 1, rgba("#131a17"))
        sheet.paste(tile, (idx * TILE, 0))

    return sheet


def build_perimeter_sheet() -> Image.Image:
    """8 outer-border decorative tiles (ALWAYS rendered outside the 15x11 arena)."""
    sheet = Image.new("RGBA", (TILE * 8, TILE), (0, 0, 0, 0))

    for idx in range(8):
        tile = Image.new("RGBA", (TILE, TILE), rgba("#111715"))
        d = ImageDraw.Draw(tile)
        # Subtle dark ground variation
        px(d, 2, 4, 28, 24, rgba("#151d1a"))
        if idx == 0:
            # Dead gnarled tree
            px(d, 13, 14, 6, 15, rgba("#2d2621"))
            px(d, 14, 15, 2, 13, rgba("#443931"))
            px(d, 7, 8, 8, 3, rgba("#2d2621"))
            px(d, 17, 6, 9, 3, rgba("#2d2621"))
            px(d, 11, 4, 4, 10, rgba("#382f29"))
        elif idx == 1:
            # Crumbling concrete wall
            px(d, 2, 10, 28, 16, rgba("#303634"))
            px(d, 4, 10, 22, 3, rgba("#464e4b"))
            px(d, 10, 15, 5, 11, rgba("#1c2220"))
            px(d, 22, 8, 5, 4, rgba("#3c4340"))
        elif idx == 2:
            # Rusted fence post & wire
            px(d, 14, 4, 4, 25, rgba("#4f382e"))
            px(d, 15, 5, 1, 23, rgba("#735243"))
            for wy in (9, 15, 21):
                px(d, 0, wy, 32, 1, rgba("#3b4240"))
        elif idx == 3:
            # Jagged dark boulder
            d.polygon([(5, 26), (8, 12), (17, 9), (26, 15), (27, 26)], fill=rgba("#2b3330"))
            d.polygon([(9, 13), (17, 10), (21, 15), (12, 17)], fill=rgba("#3f4a46"))
        elif idx == 4:
            # Dense thorny bramble
            d.ellipse([3, 6, 28, 27], fill=rgba("#1c2b21"))
            d.ellipse([6, 9, 25, 23], fill=rgba("#283d2e"))
            px(d, 10, 12, 3, 2, rgba("#3c5440"))
            px(d, 19, 16, 3, 2, rgba("#3c5440"))
        elif idx == 5:
            # Tilted rusted pole
            for k in range(22):
                px(d, 12 + k // 5, 4 + k, 3, 2, rgba("#4b3c35"))
            px(d, 8, 4, 10, 3, rgba("#695246"))
        elif idx == 6:
            # Collapsed rubble pile
            d.polygon([(3, 27), (10, 15), (21, 14), (29, 27)], fill=rgba("#2c312f"))
            px(d, 12, 16, 8, 4, rgba("#414744"))
            px(d, 18, 11, 7, 1, rgba("#6b4437"))
        else:
            # Misty cliff border
            px(d, 0, 0, 32, 32, rgba("#0e1312"))
            d.ellipse([4, 8, 28, 24], fill=rgba("#16201d"))

        sheet.paste(tile, (idx * TILE, 0))

    return sheet


def build_portrait(spec: dict) -> Image.Image:
    """Builds a 32x32 pixel-art portrait upscaled nearest-neighbor to 64x64."""
    p = Image.new("RGBA", (32, 32), rgba("#121917"))
    d = ImageDraw.Draw(p)

    acc = rgba(spec["accent"])
    acc_d = rgba(spec["accent_dark"])
    acc_l = rgba(spec["accent_light"])
    coat = rgba(spec["coat"])
    coat_d = rgba(spec["coat_dark"])
    coat_l = rgba(spec["coat_light"])
    skin = rgba(spec["skin"])
    skin_d = rgba(spec["skin_dark"])
    hair = rgba(spec["hair"])
    style = spec["style"]

    # Atmospheric subtle halo behind head
    d.ellipse([3, 3, 28, 28], fill=rgba("#18221f"))
    d.ellipse([6, 6, 25, 25], fill=(acc_d[0] // 2 + 12, acc_d[1] // 2 + 14, acc_d[2] // 2 + 14, 255))

    # Shoulders & outfit
    px(d, 4, 22, 24, 10, coat_d)
    px(d, 6, 21, 20, 11, coat)
    px(d, 7, 22, 7, 9, coat_l)

    if style == "hood_scarf":
        px(d, 7, 4, 18, 20, coat_d)
        px(d, 8, 5, 16, 4, coat)
        px(d, 8, 21, 16, 5, acc)
        px(d, 9, 21, 10, 2, acc_l)
        px(d, 16, 25, 6, 7, acc_d)
    elif style == "vest_bandana":
        px(d, 8, 22, 16, 10, coat_d)
        px(d, 10, 21, 12, 4, acc)
        px(d, 13, 25, 6, 3, acc)
        px(d, 11, 21, 6, 1, acc_l)
    elif style == "poncho":
        px(d, 3, 21, 26, 11, coat)
        px(d, 7, 22, 6, 3, acc)
        px(d, 8, 22, 3, 1, acc_l)
        px(d, 13, 25, 7, 3, acc_d)
    else:
        px(d, 8, 22, 3, 10, acc_d)
        px(d, 21, 22, 3, 10, acc_d)
        px(d, 11, 23, 10, 2, acc)

    # Neck & head
    px(d, 13, 19, 6, 4, skin_d)
    px(d, 10, 8, 12, 12, skin)
    px(d, 10, 17, 12, 3, skin_d)
    px(d, 19, 10, 3, 9, skin_d)

    # Hair & headgear
    if style == "beanie_pack":
        px(d, 9, 5, 14, 6, coat_d)
        px(d, 10, 5, 8, 3, coat_l)
        px(d, 9, 10, 14, 2, acc)
    elif style == "hood_scarf":
        px(d, 10, 8, 12, 3, hair)
    elif style == "vest_bandana":
        px(d, 9, 6, 14, 5, hair)
        px(d, 11, 6, 6, 2, rgba("#6e4d3a"))
    else:
        px(d, 9, 6, 14, 5, hair)
        px(d, 9, 9, 2, 7, hair)
        px(d, 21, 9, 2, 6, hair)

    # Eyes, brows & expression
    px(d, 12, 12, 3, 1, hair)
    px(d, 17, 12, 3, 1, hair)
    px(d, 12, 14, 2, 2, rgba("#151a19"))
    px(d, 18, 14, 2, 2, rgba("#151a19"))
    px(d, 12, 14, 1, 1, rgba("#d7e0dc"))
    px(d, 18, 14, 1, 1, rgba("#d7e0dc"))
    # Nose & determined mouth
    px(d, 15, 15, 2, 2, skin_d)
    px(d, 14, 18, 4, 1, rgba("#695244"))

    # Crisp frame border with signature accent corner
    d.rectangle([0, 0, 31, 31], outline=rgba("#2a3631"))
    px(d, 1, 1, 4, 1, acc)
    px(d, 1, 1, 1, 4, acc)

    return p.resize((64, 64), Image.Resampling.NEAREST)


def write_licenses():
    text = """# Licencias y procedencia de assets gráficos (`visual/assets/`)

Todos los archivos gráficos de `visual/assets/` han sido creados **100 % originalmente** en local para el proyecto **Unscripted (Iteración 002)** mediante el script determinista `visual/tools/build_assets.py` (Python 3.11 + Pillow + NumPy), sin utilizar servicios de pago, sin consumir créditos de OpenBot y sin recursos de terceros ni dependencias remotas.

## Inventario de archivos generados

| Archivo | Dimensiones | Descripción | Origen y licencia |
| --- | --- | --- | --- |
| `sprites/survivors.png` | `352×128` (`11×4` frames `32×32`) | Sprites pixel art de Alpha, Beta, Gamma y Delta (reposo, caminar N/S/E, recolectar, comer, descansar, combate, compartir, caído). | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `sprites/enemies.png` | `128×64` (`4×2` frames `32×32`) | Depredadores/lobos postapocalípticos (reposo, carrera, embestida, vistas N/S). | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `sprites/resources.png` | `96×32` (`3×1` frames `32×32`) | Arbustos de alimento silvestre en 3 niveles de cantidad (`3`, `2`, `1`). | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `tiles/terrain.png` | `256×32` (`8×1` tiles `32×32`) | Variantes de suelo transitable (tierra seca, ceniza, musgo, grava, asfalto agrietado). | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `tiles/perimeter.png` | `256×32` (`8×1` tiles `32×32`) | Decoración perimetral exterior (ruinas, árboles muertos, vallas, rocas, niebla), renderizada siempre fuera de la arena jugable `15×11`. | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `portraits/alpha.png` | `64×64` | Retrato pixel art de Alpha. | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `portraits/beta.png` | `64×64` | Retrato pixel art de Beta. | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `portraits/gamma.png` | `64×64` | Retrato pixel art de Gamma. | Original del proyecto Unscripted (generado por `build_assets.py`). |
| `portraits/delta.png` | `64×64` | Retrato pixel art de Delta. | Original del proyecto Unscripted (generado por `build_assets.py`). |
"""
    (ASSETS / "LICENSES.md").write_text(text.strip() + "\n", encoding="utf-8")


def main():
    for folder in (SPRITES_DIR, TILES_DIR, PORTRAITS_DIR):
        folder.mkdir(parents=True, exist_ok=True)

    survivors_img = build_survivors_sheet()
    survivors_img.save(SPRITES_DIR / "survivors.png")

    enemies_img = build_enemies_sheet()
    enemies_img.save(SPRITES_DIR / "enemies.png")

    resources_img = build_resources_sheet()
    resources_img.save(SPRITES_DIR / "resources.png")

    terrain_img = build_terrain_sheet()
    terrain_img.save(TILES_DIR / "terrain.png")

    perimeter_img = build_perimeter_sheet()
    perimeter_img.save(TILES_DIR / "perimeter.png")

    portraits_meta = {}
    for spec in SURVIVORS:
        img = build_portrait(spec)
        path = PORTRAITS_DIR / f"{spec['key']}.png"
        img.save(path)
        portraits_meta[spec["key"]] = {
            "url": f"/assets/portraits/{spec['key']}.png",
            "width": img.width,
            "height": img.height,
            "accent": spec["accent"],
            "name": spec["name"],
        }

    manifest = {
        "schemaVersion": 1,
        "tileSize": TILE,
        "origin": "100% local procedural pixel art (visual/tools/build_assets.py)",
        "license": "Project-owned original assets (see visual/assets/LICENSES.md)",
        "sheets": {
            "survivors": {
                "url": "/assets/sprites/survivors.png",
                "width": survivors_img.width,
                "height": survivors_img.height,
                "tileSize": TILE,
                "rows": [s["key"] for s in SURVIVORS],
                "frames": SURVIVOR_FRAMES,
            },
            "enemies": {
                "url": "/assets/sprites/enemies.png",
                "width": enemies_img.width,
                "height": enemies_img.height,
                "tileSize": TILE,
                "cols": 4,
                "rows": 2,
            },
            "resources": {
                "url": "/assets/sprites/resources.png",
                "width": resources_img.width,
                "height": resources_img.height,
                "tileSize": TILE,
                "states": [3, 2, 1],
            },
            "terrain": {
                "url": "/assets/tiles/terrain.png",
                "width": terrain_img.width,
                "height": terrain_img.height,
                "tileSize": TILE,
                "variants": 8,
            },
            "perimeter": {
                "url": "/assets/tiles/perimeter.png",
                "width": perimeter_img.width,
                "height": perimeter_img.height,
                "tileSize": TILE,
                "variants": 8,
            },
        },
        "portraits": portraits_meta,
    }
    (ASSETS / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_licenses()
    print("Assets generated successfully in", ASSETS)


if __name__ == "__main__":
    main()
