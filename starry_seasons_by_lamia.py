"""
Starry Seasons
A Van Gogh style landscape painted by code, one brush stroke at a time.
It moves through summer, autumn, winter and a starry night, then starts again.
"""
import argparse
import io
import os
import shutil
import subprocess
import tokenize

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 720, 900
CODE_WIDTH = 720
FPS = 30
YEAR_SECONDS = 28.0
FULL_TURN = 2 * np.pi
FLOAT = np.float32
randomizer = np.random.default_rng(1890)

SEASONS = ["summer", "autumn", "winter", "starry night"]


def ease(amount):
    amount = np.clip(amount, 0, 1)
    return amount * amount * (3 - 2 * amount)


def season_mix(seconds):
    # Each season holds for a while, then melts into the next one.
    position = (seconds % YEAR_SECONDS) / YEAR_SECONDS * 4
    season = int(position) % 4
    progress = position - int(position)
    blend = ease((progress - 0.62) / 0.38)
    mix = np.zeros(4, FLOAT)
    mix[season] += 1 - blend
    mix[(season + 1) % 4] += blend
    return mix, season, progress


def hex_to_rgb(code):
    code = code.lstrip("#")
    return [int(code[start:start + 2], 16) / 255 for start in (0, 2, 4)]


# Palette
# Every part of the scene has four paints in every season: base, light, dark, accent.
SKY, HILLS, ORCHARD, FIELD, ROAD, WALL, ROOF, WINDOW, CYPRESS, OLIVE, TRUNK = range(11)
PAINT = {
    SKY:     [("#2f6fd6", "#9fd8ff", "#1d47a8", "#ffe680"),
              ("#3f78c8", "#ffd9a0", "#2a4f9e", "#ff9a4a"),
              ("#7d8fe0", "#ffd6ea", "#5463c4", "#ffc8a0"),
              ("#1a3aa0", "#8fd0ff", "#0a1a6a", "#ffe66a")],
    HILLS:   [("#4f63c0", "#8fb0ff", "#2f3f9a", "#5fb08a"),
              ("#7a5ab8", "#d08ab8", "#4a3a90", "#ff8a50"),
              ("#8a8ae0", "#eef0ff", "#5a58b8", "#c8a8f0"),
              ("#1f2e80", "#4a64c8", "#0e1858", "#2f7a8a")],
    ORCHARD: [("#3a8a3a", "#9ad84a", "#1f5a2a", "#e0e04a"),
              ("#d0602a", "#ffa030", "#8a2a1a", "#ffd040"),
              ("#6a78a8", "#ffffff", "#404c80", "#c8d0f0"),
              ("#10304a", "#2f6a6a", "#061826", "#4a8a5a")],
    FIELD:   [("#f0c020", "#ffe45a", "#c89018", "#9ac040"),
              ("#e07a20", "#ffb050", "#9a4010", "#c84a2a"),
              ("#eef4ff", "#ffffff", "#7fa4ea", "#f6c8dc"),
              ("#23525e", "#4a9080", "#102a34", "#9aa040")],
    ROAD:    [("#f4e0a0", "#fff4c8", "#c8a060", "#e0a860"),
              ("#e8c088", "#fff0c0", "#b08050", "#e09050"),
              ("#d8e2ff", "#ffffff", "#9ab4ec", "#f0d0e0"),
              ("#3e5480", "#6a84b0", "#24304e", "#9a9a60")],
    WALL:    [("#fff0c8", "#ffffff", "#d8c090", "#9ac4f0"),
              ("#ffe8b8", "#fffaf0", "#d0a870", "#e8b080"),
              ("#e8eeff", "#ffffff", "#a8b8e8", "#b0b8f0"),
              ("#2a3a80", "#4058a8", "#18225a", "#4a5ab0")],
    ROOF:    [("#e05a28", "#ff8a3a", "#9a3018", "#3a6ad0"),
              ("#d04820", "#ff7040", "#8a2414", "#c07030"),
              ("#ffffff", "#ffffff", "#b8c4ee", "#e0e8ff"),
              ("#1a2668", "#2c4090", "#0c1440", "#3a4c9a")],
    WINDOW:  [("#2f5aa0", "#4a76c0", "#1f3a78", "#5a82c0"),
              ("#34508a", "#4a68a0", "#24386a", "#6a7090"),
              ("#ffc850", "#ffe690", "#f0a030", "#ffd870"),
              ("#ffd84a", "#fff2a0", "#f0a830", "#ffe880")],
    CYPRESS: [("#1c3f26", "#5e8f3a", "#08170f", "#2c4f7a"),
              ("#2a4022", "#8a8a30", "#120f0a", "#8a5a2a"),
              ("#173030", "#ffffff", "#081616", "#3a5a7a"),
              ("#0c2420", "#2f5a3a", "#030a0a", "#1c3a6a")],
    OLIVE:   [("#5a8f4a", "#b8d47a", "#2a5236", "#7f9ccf"),
              ("#c8702a", "#f4b840", "#7a3418", "#e0d050"),
              ("#5a6a92", "#ffffff", "#34406a", "#c0c8ec"),
              ("#163a3a", "#3a6a5a", "#081c1c", "#3a6a8a")],
    TRUNK:   [("#4a3020", "#7a5a3a", "#24160c", "#3a4a7a"),
              ("#4a2a18", "#7a4a2a", "#20120a", "#5a3a3a"),
              ("#3a3040", "#e8eeff", "#1a1420", "#5a5a8a"),
              ("#141418", "#2a2a3a", "#060608", "#1a2440")],
}
PALETTE = np.array([[[hex_to_rgb(code) for code in PAINT[part][season]] for season in range(4)]
                    for part in range(len(PAINT))], FLOAT)

# The sun by day and the moon by night: three rings of disc, three rings of halo.
SUN_MOON_COLORS = np.array([[hex_to_rgb(code) for code in row] for row in [
    ("#ffffe8", "#ffe838", "#ffc410", "#fff080", "#e0f0a0", "#9fd0ff"),
    ("#fff4c8", "#ffc838", "#ff9020", "#ffc870", "#ffd8a8", "#b0d0f0"),
    ("#fff8f0", "#ffe0c0", "#ffb890", "#ffc8b8", "#f0c8e0", "#9aa8ec"),
    ("#fffad0", "#ffe858", "#ffc838", "#f0e070", "#d0e890", "#5a8ae0"),
]], FLOAT)
STAR_COLORS = np.array([hex_to_rgb(code) for code in ("#ffffff", "#fff6c0", "#ffe470", "#f0f8c0", "#9ed4ff")], FLOAT)
LEAF_COLORS = np.array([hex_to_rgb(code) for code in ("#ff7a20", "#e8402a", "#ffc030", "#a85020", "#ff5a20")], FLOAT)
OUTLINE_COLORS = np.array([hex_to_rgb(code) for code in ("#1f2f78", "#3a2a6a", "#3a4a98", "#0a1040")], FLOAT)


# Scene
def horizon_line(across):
    return 0.47 + 0.03 * np.sin(FULL_TURN * across * 1.2 + 0.8) + 0.012 * np.sin(FULL_TURN * across * 3.3 + 2)


def village_line(across):
    return 0.545 + 0.018 * np.sin(FULL_TURN * across * 0.8 + 2.4) + 0.006 * np.sin(FULL_TURN * across * 4)


COLUMNS = np.arange(WIDTH)
HORIZON = horizon_line(COLUMNS / WIDTH) * HEIGHT
VILLAGE_GROUND = village_line(COLUMNS / WIDTH) * HEIGHT
HORIZON_SLOPE = np.gradient(HORIZON)
VANISHING_POINT = (0.58 * WIDTH, village_line(0.58) * HEIGHT)
SUN_POSITION = (0.79 * WIDTH, 0.15 * HEIGHT)
# Swirls in the sky: centre x, centre y, radius, strength. The sign sets which way it turns.
SWIRLS = [(0.43 * WIDTH, 0.25 * HEIGHT, 120, 4.0),
          (0.66 * WIDTH, 0.31 * HEIGHT, 85, -3.4),
          (SUN_POSITION[0], SUN_POSITION[1], 95, 2.6)]
ROAD_START = village_line(0.58) + 0.03


def road_centre(down):
    nearness = (down - ROAD_START) / (1.02 - ROAD_START)
    return 0.58 + 0.17 * np.sin(nearness * 3.6) * nearness


def road_half_width(down):
    nearness = np.clip((down - ROAD_START) / (1.02 - ROAD_START), 0, 1)
    return 0.004 + 0.11 * nearness ** 1.5


VILLAGE = {}


def build_scene():
    # A map of what every pixel is. Colour comes later, from the strokes.
    rows = np.arange(HEIGHT)[:, None]
    scene = np.full((HEIGHT, WIDTH), SKY, np.uint8)
    scene[rows >= HORIZON[None, :]] = HILLS
    orchard_top = VILLAGE_GROUND - 4 - 9 * np.abs(np.sin(COLUMNS * 0.07 + 1.3)) ** 0.5
    field_top = VILLAGE_GROUND + 0.028 * HEIGHT + 3 * np.sin(COLUMNS * 0.05)
    scene[rows >= orchard_top[None, :]] = ORCHARD
    scene[rows >= field_top[None, :]] = FIELD

    steps = np.linspace(ROAD_START, 1.02, 120)
    left_edge = np.stack([(road_centre(steps) - road_half_width(steps)) * WIDTH, steps * HEIGHT], 1)
    right_edge = np.stack([(road_centre(steps) + road_half_width(steps)) * WIDTH, steps * HEIGHT], 1)[::-1]
    cv2.fillPoly(scene, [np.concatenate([left_edge, right_edge]).astype(np.int32)], ROAD)

    houses = [(0.36, 0.045, 0.030), (0.42, 0.050, 0.038), (0.475, 0.040, 0.028),
              (0.53, 0.050, 0.034), (0.69, 0.048, 0.032), (0.745, 0.040, 0.026),
              (0.80, 0.055, 0.036), (0.865, 0.045, 0.030), (0.925, 0.050, 0.034)]
    windows = np.zeros((HEIGHT, WIDTH), np.uint8)
    house_map = np.full((HEIGHT, WIDTH), -1, np.int16)
    shapes, doors, house_edges, chimneys = [], [], [], []

    def add(shape, part, house_number):
        cv2.fillPoly(scene, [shape], part)
        cv2.fillPoly(house_map, [shape], house_number)
        shapes.append(shape)

    for number, (centre, house_width, house_height) in enumerate(houses):
        left, right = int((centre - house_width / 2) * WIDTH), int((centre + house_width / 2) * WIDTH)
        bottom = int(village_line(centre) * HEIGHT + 0.012 * HEIGHT)
        top = int(bottom - house_height * HEIGHT)
        roof_height = int(0.022 * HEIGHT)
        if number % 3 != 1:
            chimney_x = left + int((right - left) * 0.74)
            roof_y = top - roof_height * (1 - abs(chimney_x - (left + right) / 2) / ((right - left) / 2 + 4))
            add(np.array([[chimney_x - 3, roof_y + 3], [chimney_x - 3, roof_y - 9],
                          [chimney_x + 3, roof_y - 9], [chimney_x + 3, roof_y + 3]], np.int32), ROOF, number)
            chimneys.append((chimney_x, roof_y - 10))
        add(np.array([[left, top], [right, top], [right, bottom], [left, bottom]], np.int32), WALL, number)
        add(np.array([[left - 4, top], [(left + right) // 2, top - roof_height], [right + 4, top]], np.int32), ROOF, number)
        window_x = left + int((right - left) * (0.3 if number % 2 else 0.68))
        cv2.rectangle(windows, (window_x - 3, top + 5), (window_x + 3, top + 11), 1, -1)
        door_x = left + int((right - left) * (0.7 if number % 2 else 0.3))
        doors.append((door_x - 3, bottom - 11, door_x + 3, bottom))
        house_edges.append((left, right))

    church = len(houses)
    centre = 0.605
    left, right = int((centre - 0.03) * WIDTH), int((centre + 0.03) * WIDTH)
    bottom = int(village_line(centre) * HEIGHT + 0.012 * HEIGHT)
    top = bottom - int(0.05 * HEIGHT)
    tower_x = int(centre * WIDTH)
    tower_top = top - int(0.045 * HEIGHT)
    add(np.array([[left, top], [right, top], [right, bottom], [left, bottom]], np.int32), WALL, church)
    add(np.array([[tower_x - 7, tower_top], [tower_x + 7, tower_top], [tower_x + 7, top], [tower_x - 7, top]],
                 np.int32), WALL, church)
    add(np.array([[tower_x - 9, tower_top], [tower_x, top - int(0.12 * HEIGHT)], [tower_x + 9, tower_top]],
                 np.int32), ROOF, church)
    add(np.array([[left - 4, top], [tower_x, top - int(0.02 * HEIGHT)], [right + 4, top]], np.int32), ROOF, church)
    house_edges.append((left, right))
    doors.append((tower_x - 5, bottom - 16, tower_x + 5, bottom))
    cv2.rectangle(windows, (tower_x - 3, top - int(0.035 * HEIGHT)), (tower_x + 3, top - int(0.025 * HEIGHT)), 1, -1)
    scene[windows > 0] = WINDOW
    VILLAGE.update(shapes=shapes, doors=doors, edges=np.array(house_edges, FLOAT), house_map=house_map,
                   chimneys=chimneys)

    for across, down, size in OLIVES:
        olive_tree(scene, across * WIDTH, down * HEIGHT, size)
    for across, tree_height, tree_width in SMALL_CYPRESSES:
        small_cypress(scene, across * WIDTH, village_line(across) * HEIGHT + 0.012 * HEIGHT, tree_height, tree_width)
    big_cypress(scene)
    return scene, windows


# Trees
# Van Gogh painted his trees as masses of curling strokes. Each tree here is a
# set of clumps, and the strokes inside a clump swirl around its centre.
CLUMPS = []
OLIVES = [(0.40, 0.67, 30), (0.86, 0.635, 22), (0.955, 0.79, 40)]
SMALL_CYPRESSES = [(0.33, 80, 9), (0.65, 90, 9), (0.978, 100, 11)]


def cypress_centre(down):
    return (0.175 + 0.02 * np.sin(down * 6 + 0.5)) * WIDTH


def cypress_half_width(down):
    growth = np.clip((down - 0.06) / 0.97, 0, 1)
    return 0.12 * WIDTH * growth ** 0.5 * (1 - 0.3 * growth) + 2


def flame(base_x, base_y, length, start_angle, curl, width, points=24):
    # A flame shaped lick of leaves: it bends as it rises and thins to a point.
    along = np.linspace(0, 1, points)
    angle = start_angle + curl * along
    step = length / (points - 1)
    centre_x = base_x + np.concatenate([[0], np.cumsum(np.cos(angle[:-1]) * step)])
    centre_y = base_y + np.concatenate([[0], np.cumsum(np.sin(angle[:-1]) * step)])
    thickness = width * (1 - along) ** 0.9 + 0.5
    normal_x, normal_y = -np.sin(angle), np.cos(angle)
    one_side = np.stack([centre_x + normal_x * thickness, centre_y + normal_y * thickness], 1)
    other_side = np.stack([centre_x - normal_x * thickness, centre_y - normal_y * thickness], 1)[::-1]
    middle = (centre_x[points // 2], centre_y[points // 2])
    return np.concatenate([one_side, other_side]).astype(np.int32), middle


def big_cypress(scene):
    steps = np.linspace(0.06, 1.03, 260)
    centre, half_width = cypress_centre(steps), cypress_half_width(steps)
    left_bumps = 1 + 0.2 * np.sin(steps * 40 + 1.0) + 0.1 * np.sin(steps * 97)
    right_bumps = 1 + 0.2 * np.sin(steps * 36 + 2.6) + 0.1 * np.sin(steps * 83 + 1)
    body = np.concatenate([np.stack([centre - half_width * left_bumps, steps * HEIGHT], 1),
                           np.stack([centre + half_width * right_bumps, steps * HEIGHT], 1)[::-1]])
    cv2.fillPoly(scene, [body.astype(np.int32)], CYPRESS)
    # Flames: where each one starts across the trunk, how long it is, how far
    # it leans out, and how much it curls back up.
    straight_up = -np.pi / 2
    flames = [(0.09, 0.0, 100, 0.08, -0.5, 14), (0.12, 0.5, 85, 0.7, -0.9, 14),
              (0.15, -0.5, 80, -0.7, 0.9, 14), (0.24, 0.8, 75, 0.9, -1.1, 16),
              (0.33, -0.8, 75, -0.9, 1.1, 17), (0.44, 0.85, 70, 1.0, -1.2, 18),
              (0.56, -0.85, 70, -1.0, 1.2, 19), (0.70, 0.9, 62, 1.1, -1.2, 19)]
    for down, across, length, lean, curl, width in flames:
        shape, middle = flame(cypress_centre(down) + across * cypress_half_width(down), down * HEIGHT,
                              length, straight_up + lean, curl, width)
        cv2.fillPoly(scene, [shape], CYPRESS)
        CLUMPS.append((middle[0], middle[1], length * 0.45, 1.6 * np.sign(curl)))
    for number, down in enumerate(np.arange(0.09, 1.0, 0.045)):
        side = 1 if number % 2 else -1
        half_width = cypress_half_width(down)
        CLUMPS.append((cypress_centre(down) + side * 0.35 * half_width, down * HEIGHT, 0.6 * half_width + 14, 1.8 * side))


def small_cypress(scene, centre_x, base, tree_height, tree_width):
    steps = np.linspace(0, 1, 40)
    half_width = tree_width * steps ** 0.6 * (1 - 0.25 * steps) * (1 + 0.15 * np.sin(steps * 25)) + 0.5
    heights = base - tree_height * (1 - steps)
    shape = np.concatenate([np.stack([centre_x - half_width, heights], 1),
                            np.stack([centre_x + half_width, heights], 1)[::-1]])
    cv2.fillPoly(scene, [shape.astype(np.int32)], CYPRESS)
    for number, level in enumerate((0.25, 0.5, 0.75)):
        side = 1 if number % 2 else -1
        CLUMPS.append((centre_x + side * tree_width * 0.3, base - tree_height * (1 - level), tree_width * 1.3, 1.5 * side))


def olive_top(base, size):
    return base - size * 1.5


def olive_tree(scene, centre_x, base, size):
    # A twisted trunk under a wide, lumpy crown.
    top = olive_top(base, size)
    trunk = np.array([[centre_x - size * 0.14, base], [centre_x - size * 0.02, base - size * 0.5],
                      [centre_x - size * 0.16, top + size * 0.3], [centre_x + size * 0.2, top + size * 0.3],
                      [centre_x + size * 0.12, base - size * 0.55], [centre_x + size * 0.16, base]], np.int32)
    cv2.fillPoly(scene, [trunk], TRUNK)
    for number in range(7):
        angle = number / 7 * FULL_TURN + 0.4
        lump = size * (0.45 + 0.12 * np.sin(number * 2.3))
        lump_centre = (int(centre_x + size * 0.7 * np.cos(angle)), int(top + size * 0.38 * np.sin(angle)))
        cv2.circle(scene, lump_centre, int(lump), OLIVE, -1)
    cv2.circle(scene, (int(centre_x), int(top)), int(size * 0.65), OLIVE, -1)
    CLUMPS.append((centre_x, top, size * 0.9, 1.6))
    CLUMPS.append((centre_x - size * 0.6, top + size * 0.1, size * 0.5, -1.4))
    CLUMPS.append((centre_x + size * 0.6, top - size * 0.1, size * 0.5, -1.4))


def leaf_direction(pos_x, pos_y, upward, seconds):
    flow_x = np.zeros_like(pos_x)
    flow_y = -upward
    for centre_x, centre_y, radius, strength in CLUMPS:
        dist_x, dist_y = pos_x - centre_x, pos_y - centre_y
        pull = strength * np.exp(-(dist_x * dist_x + dist_y * dist_y) / (radius * radius)) / radius
        flow_x = flow_x - dist_y * pull
        flow_y = flow_y + dist_x * pull
    sway = 0.12 * np.sin(seconds * 0.9 + pos_y * 0.012)
    cos_sway, sin_sway = np.cos(sway), np.sin(sway)
    flow_x, flow_y = flow_x * cos_sway - flow_y * sin_sway, flow_x * sin_sway + flow_y * cos_sway
    length = np.hypot(flow_x, flow_y) + 1e-6
    return flow_x / length, flow_y / length


def curved_strokes(canvas, pos_x, pos_y, upward, length, thickness, colors, seconds):
    """Strokes that bend with the leaves: five points traced along the flow."""
    step_size = length / 4

    def step(from_x, from_y, direction):
        along_x, along_y = leaf_direction(from_x, from_y, upward, seconds)
        return from_x + direction * along_x * step_size, from_y + direction * along_y * step_size

    ahead = step(pos_x, pos_y, 1)
    further_ahead = step(*ahead, 1)
    behind = step(pos_x, pos_y, -1)
    further_behind = step(*behind, -1)
    path = np.stack([np.stack(point, 1) for point in (further_behind, behind, (pos_x, pos_y), ahead, further_ahead)], 1)
    path = np.round(path * 16).astype(np.int32)
    colors = np.clip(colors * 255, 0, 255).astype(np.int32).tolist()
    thickness = thickness.tolist()
    draw_path, smooth_edges = cv2.polylines, cv2.LINE_AA
    for number in range(len(path)):
        draw_path(canvas, [path[number]], False, colors[number], thickness[number], smooth_edges, 4)


SCENE, WINDOW_MASK = build_scene()
WINDOW_GLOW = cv2.GaussianBlur(WINDOW_MASK.astype(FLOAT), (0, 0), 7) * 6


# Brushes
def scattered_grid(spacing, left=0, top=0, right=WIDTH, bottom=HEIGHT):
    grid_y, grid_x = np.mgrid[top:bottom:spacing, left:right:spacing]
    points = np.stack([grid_x.ravel(), grid_y.ravel()], 1).astype(FLOAT)
    return points + randomizer.uniform(0, spacing, points.shape).astype(FLOAT)


def pick_shades(count, chances=(0.45, 0.2, 0.2, 0.15)):
    return randomizer.choice(4, count, p=chances)


def straight_strokes(canvas, pos_x, pos_y, angle, length, thickness, colors):
    """One brush stroke per point: a short line with round ends, turned to angle."""
    half_x, half_y = np.cos(angle) * length * 0.5, np.sin(angle) * length * 0.5
    ends = np.round(np.stack([pos_x - half_x, pos_y - half_y, pos_x + half_x, pos_y + half_y], 1) * 16)
    ends = ends.astype(np.int32).tolist()
    colors = np.clip(np.asarray(colors) * 255, 0, 255).astype(np.int32)
    if colors.ndim == 1:
        colors = np.broadcast_to(colors, (len(ends), 3))
    colors = colors.tolist()
    thickness = np.broadcast_to(np.asarray(thickness, np.int32), (len(ends),)).tolist()
    draw_line, smooth_edges = cv2.line, cv2.LINE_AA
    for (start_x, start_y, end_x, end_y), color, width in zip(ends, colors, thickness):
        draw_line(canvas, (start_x, start_y), (end_x, end_y), color, width, smooth_edges, 4)


class GroundStrokes:
    """The strokes that stay in place: hills, orchard, field, road, village, trees."""
    LAYERS = [HILLS, ORCHARD, FIELD, ROAD, WALL, ROOF, WINDOW, TRUNK, OLIVE, CYPRESS]

    def __init__(self):
        grids = [scattered_grid(6),
                 scattered_grid(4, 0, int(0.5 * HEIGHT), WIDTH, int(0.7 * HEIGHT)),
                 scattered_grid(3, int(0.3 * WIDTH), int(0.3 * HEIGHT), WIDTH, int(0.62 * HEIGHT)),
                 scattered_grid(5, 0, 0, int(0.36 * WIDTH), HEIGHT),
                 scattered_grid(4, 0, int(0.3 * HEIGHT), WIDTH, int(0.85 * HEIGHT))]
        points = np.concatenate(grids)
        source = np.concatenate([np.full(len(grid), number) for number, grid in enumerate(grids)])
        inside = (points[:, 0] < WIDTH) & (points[:, 1] < HEIGHT)
        points, source = points[inside], source[inside]
        part = SCENE[points[:, 1].astype(int), points[:, 0].astype(int)]
        small_tree = np.isin(part, [OLIVE, TRUNK]) | ((part == CYPRESS) & (points[:, 0] > 0.3 * WIDTH))
        keep = ((part != SKY) & ((source != 2) | np.isin(part, [WALL, ROOF, WINDOW]))
                & ((source != 3) | (part == CYPRESS)) & ((source != 4) | small_tree))
        points, part = points[keep], part[keep]

        # Far strokes first and near strokes on top, so the field overlaps like real paint.
        layer_of = np.zeros(len(PAINT), int)
        layer_of[self.LAYERS] = np.arange(len(self.LAYERS))
        within_layer = np.where(np.isin(part, [FIELD, ROAD]), points[:, 1], randomizer.random(len(points)) * HEIGHT)
        order = np.lexsort((within_layer, layer_of[part]))
        self.pos_x, self.pos_y, self.part = points[order, 0], points[order, 1], part[order]
        count = self.count = len(self.pos_x)
        column = self.pos_x.astype(int)
        depth = np.clip((self.pos_y - VILLAGE_GROUND[column]) / (HEIGHT - VILLAGE_GROUND[column]), 0, 1)
        dice = randomizer.random(count)

        # Every stroke picks its paint separately for each season, so the same
        # stroke can be wheat in summer and a ploughed furrow in autumn.
        shade = np.repeat(pick_shades(count)[:, None], 4, 1)
        in_field = self.part == FIELD
        wheat_row = depth ** 0.6 * 9 + 0.35 * np.sin(self.pos_x * 0.009 + 1.7) + 0.2 * np.sin(self.pos_x * 0.023)
        row_position = wheat_row % 1
        wheat = np.where(row_position < 0.3, 1, np.where(row_position < 0.82, 0, 2))
        wheat = np.where(dice < 0.05, 3, wheat)
        furrow_angle = np.arctan2(self.pos_y - VANISHING_POINT[1], self.pos_x - VANISHING_POINT[0])
        furrow_wave = np.sin(furrow_angle * 70)
        furrows = np.where(furrow_wave > 0.25, 1, np.where(furrow_wave < -0.55, 2, 0))
        snow = np.where(dice < 0.05, 3, furrows)
        for season, pattern in ((0, wheat), (1, furrows), (2, snow), (3, wheat)):
            shade[in_field, season] = pattern[in_field]
        self.row_tint = np.where((np.floor(wheat_row) % 2 == 0) & in_field, 1.0, -1.0).astype(FLOAT)
        self.row_tint[~in_field] = 0

        on_road = self.part == ROAD
        from_centre = (self.pos_x / WIDTH - road_centre(self.pos_y / HEIGHT)) / road_half_width(self.pos_y / HEIGHT)
        road_shade = np.where(np.abs(from_centre) > 0.78, 2,
                              np.where(np.abs(np.abs(from_centre) - 0.42) < 0.11, 3, np.where(dice < 0.5, 1, 0)))
        shade[on_road] = road_shade[on_road, None]
        grass_edge = on_road & (np.abs(from_centre) > 0.78)

        house = VILLAGE["house_map"][self.pos_y.astype(int).clip(0, HEIGHT - 1), column]
        house_left, house_right = VILLAGE["edges"][np.maximum(house, 0)].transpose()
        across_house = (self.pos_x - house_left) / np.maximum(house_right - house_left, 1)
        is_wall = self.part == WALL
        shade[is_wall] = np.where(across_house[is_wall] < 0.3, 3, np.where(dice[is_wall] < 0.6, 0, 1))[:, None]
        is_roof = self.part == ROOF
        shade[is_roof] = np.where(across_house[is_roof] < 0.5, 1, np.where(dice[is_roof] < 0.7, 0, 2))[:, None]
        self.roof_side = np.where(across_house < 0.5, -1.0, 1.0).astype(FLOAT)

        # The big cypress is lit from the left and darkest at its edges.
        big_tree = (self.part == CYPRESS) & (self.pos_x < 0.3 * WIDTH)
        down = self.pos_y / HEIGHT
        from_trunk = (self.pos_x - cypress_centre(down)) / cypress_half_width(down)
        tree_shade = np.where((np.abs(from_trunk) > 0.88) & (np.abs(from_trunk) < 1.3), 2,
                              np.where((from_trunk < -0.25) & (dice < 0.55), 1,
                                       np.where(dice < 0.1, 3, np.where(dice < 0.45, 2, 0))))
        shade[big_tree] = tree_shade[big_tree, None]
        small_cypress_part = (self.part == CYPRESS) & ~big_tree
        shade[small_cypress_part] = np.where(dice[small_cypress_part] < 0.3, 1,
                                             np.where(dice[small_cypress_part] < 0.6, 2, 0))[:, None]
        crowns = np.array([(across * WIDTH, olive_top(down_at * HEIGHT, size)) for across, down_at, size in OLIVES], FLOAT)
        nearest = np.argmin(np.hypot(self.pos_x[:, None] - crowns[None, :, 0],
                                     self.pos_y[:, None] - crowns[None, :, 1]), 1)
        sunny = (self.pos_x - crowns[nearest, 0]) + (self.pos_y - crowns[nearest, 1]) < 0
        is_olive = self.part == OLIVE
        olive_shade = np.where(dice > 0.92, 3, np.where(sunny & (dice < 0.6), 1, np.where(~sunny & (dice < 0.5), 2, 0)))
        shade[is_olive] = olive_shade[is_olive, None]
        is_trunk = self.part == TRUNK
        shade[is_trunk] = np.where(dice[is_trunk] < 0.5, 2, 0)[:, None]
        leafy = np.isin(self.part, [CYPRESS, OLIVE])
        shade[leafy, 2] = np.where(dice[leafy] < 0.3, 1, np.where(shade[leafy, 2] == 1, 0, shade[leafy, 2]))

        self.paints = PALETTE[self.part[:, None], np.arange(4)[None, :], shade]
        self.paints[grass_edge] = self.paints[grass_edge] * 0.5 + PALETTE[CYPRESS, :, 1][None] * 0.5
        calm = np.isin(self.part, [FIELD, ROAD, WALL, ROOF, WINDOW])
        self.color_wobble = (randomizer.normal(0, 0.035, (count, 3)) + randomizer.normal(0, 0.06, (count, 1))).astype(FLOAT)
        self.color_wobble[calm] *= 0.45
        self.angle_wobble = randomizer.normal(0, 1, count).astype(FLOAT)
        self.phase = randomizer.uniform(0, FULL_TURN, count).astype(FLOAT)

        length = np.full(count, 12, FLOAT)
        thickness = np.full(count, 4)
        length[self.part == HILLS] = 14
        length[self.part == ORCHARD] = 8
        ground = np.isin(self.part, [FIELD, ROAD])
        length[ground] = 5 + 17 * depth[ground]
        thickness[ground] = (2 + 3.2 * depth[ground]).astype(int)
        buildings = np.isin(self.part, [WALL, ROOF, WINDOW])
        length[buildings] = 5
        thickness[buildings] = 2
        length[big_tree] = 16 + 8 * randomizer.random(big_tree.sum())
        thickness[big_tree] = randomizer.choice([4, 4, 5], big_tree.sum())
        length[small_cypress_part] = 7
        thickness[small_cypress_part] = 2
        length[is_olive] = 9
        thickness[is_olive] = 3
        length[is_trunk] = 6
        thickness[is_trunk] = 3
        self.length = length * (0.85 + 0.3 * randomizer.random(count))
        self.thickness = thickness
        self.leafy = leafy
        self.upward = np.where(self.part == CYPRESS, 1.0, 0.15).astype(FLOAT)[leafy]

    def angles(self, seconds, mix):
        pos_x, pos_y, part = self.pos_x, self.pos_y, self.part
        angle = np.zeros(self.count, FLOAT)
        on = part == HILLS
        angle[on] = np.arctan(HORIZON_SLOPE[pos_x[on].astype(int)]) + 0.2 * self.angle_wobble[on]
        on = part == ORCHARD
        angle[on] = self.phase[on] + 0.4 * np.sin(seconds * 0.8 + pos_x[on] * 0.05)

        # Wheat stands up and sways in summer and at night. In autumn and
        # winter the strokes lie along the furrows instead.
        on = part == FIELD
        to_x, to_y = pos_x[on] - VANISHING_POINT[0], pos_y[on] - VANISHING_POINT[1]
        distance = np.hypot(to_x, to_y) + 1e-3
        sway = 0.3 * np.sin(seconds * 1.8 - pos_x[on] * 0.012 + pos_y[on] * 0.004) + 0.12
        standing = mix[0] + 0.85 * mix[3]
        flow_x = (1 - standing) * to_x / distance - standing * np.sin(sway)
        flow_y = (1 - standing) * to_y / distance + standing * np.cos(sway)
        angle[on] = np.arctan2(flow_y, flow_x) + 0.07 * self.angle_wobble[on]

        on = part == ROAD
        nearness = (pos_y[on] / HEIGHT - ROAD_START) / (1.02 - ROAD_START)
        bend = 0.17 * (3.6 * np.cos(nearness * 3.6) * nearness + np.sin(nearness * 3.6)) / (1.02 - ROAD_START)
        angle[on] = np.arctan2(HEIGHT, bend * WIDTH) + 0.06 * self.angle_wobble[on]

        angle[part == WALL] = np.pi / 2 + 0.08 * self.angle_wobble[part == WALL]
        angle[part == ROOF] = self.roof_side[part == ROOF] * 0.55
        angle[part == WINDOW] = np.pi / 2
        angle[part == TRUNK] = np.pi / 2 + 0.3 * self.angle_wobble[part == TRUNK]
        return angle

    def draw(self, canvas, seconds, mix):
        colors = (self.paints * mix[None, :, None]).sum(1) + self.color_wobble
        warmth = (1 - mix[2]) * 0.07 * self.row_tint[:, None]
        colors = colors + warmth * np.array([[1.0, 0.25, -0.8]], FLOAT)
        flat = ~self.leafy
        angle = self.angles(seconds, mix)
        straight_strokes(canvas, self.pos_x[flat], self.pos_y[flat], angle[flat], self.length[flat],
                         self.thickness[flat], colors[flat])
        # Trees lean a little in the wind, the tall cypress most of all.
        leafy = self.leafy
        leaning_x = self.pos_x[leafy] + 4 * np.sin(seconds * 0.9 + self.pos_y[leafy] * 0.01) * (1 - self.pos_y[leafy] / HEIGHT)
        curved_strokes(canvas, leaning_x, self.pos_y[leafy], self.upward, self.length[leafy],
                       self.thickness[leafy], colors[leafy], seconds)


class Sky:
    """Sky strokes are alive. They drift with the wind and circle the swirls."""

    def __init__(self, count=9500):
        self.count = count
        self.pos_x, self.pos_y = self.new_positions(count)
        self.base_shade = pick_shades(count, (0.55, 0.15, 0.25, 0.05))
        self.dice = randomizer.random(count).astype(FLOAT)
        self.length = (13 + 9 * randomizer.random(count)).astype(FLOAT)
        self.thickness = randomizer.choice([3, 4, 4, 5], count)
        self.color_wobble = (randomizer.normal(0, 0.03, (count, 3)) + randomizer.normal(0, 0.05, (count, 1))).astype(FLOAT)

    def new_positions(self, count):
        pos_x = randomizer.uniform(0, WIDTH, count).astype(FLOAT)
        pos_y = (randomizer.uniform(0, 1, count) * (HORIZON[pos_x.astype(int)] + 4)).astype(FLOAT)
        return pos_x, pos_y

    def wind(self, pos_x, pos_y, seconds):
        flow_x = 0.6 + 0.4 * np.sin(pos_y * 0.025 + 0.6)
        flow_y = 0.35 * np.sin(pos_x * 0.012 + seconds * 0.3)
        distances = []
        for centre_x, centre_y, radius, strength in SWIRLS:
            dist_x, dist_y = pos_x - centre_x, pos_y - centre_y
            pull = strength * np.exp(-(dist_x * dist_x + dist_y * dist_y) / (radius * radius)) / radius
            flow_x = flow_x - dist_y * pull
            flow_y = flow_y + dist_x * pull
            distances.append(np.hypot(dist_x, dist_y) / radius)
        return flow_x, flow_y, np.min(distances[:2], axis=0)

    def draw(self, canvas, seconds, mix):
        flow_x, flow_y, swirl_distance = self.wind(self.pos_x, self.pos_y, seconds)
        self.pos_x = (self.pos_x + flow_x) % WIDTH
        self.pos_y = self.pos_y + flow_y
        lost = ((self.pos_y > HORIZON[self.pos_x.astype(int)] + 4) | (self.pos_y < -12)
                | (randomizer.random(self.count) < 0.002))
        if lost.any():
            self.pos_x[lost], self.pos_y[lost] = self.new_positions(lost.sum())

        # Bright bands ride round the swirls, like in The Starry Night.
        shade = self.base_shade.copy()
        shade[(swirl_distance > 0.42) & (swirl_distance < 0.7) & (self.dice < 0.8)] = 1
        shade[(swirl_distance > 0.88) & (swirl_distance < 1.05) & (self.dice < 0.45)] = 3
        colors = np.einsum("s,snc->nc", mix, PALETTE[SKY][:, shade])
        light = np.einsum("s,sc->c", mix, PALETTE[SKY, :, 1])
        nearness_to_hills = np.clip(self.pos_y / HORIZON[self.pos_x.astype(int)], 0, 1)[:, None]
        colors = colors + (light - colors) * 0.28 * nearness_to_hills ** 2 * (1 - mix[3]) + self.color_wobble
        speed = np.hypot(flow_x, flow_y)
        straight_strokes(canvas, self.pos_x, self.pos_y, np.arctan2(flow_y, flow_x),
                         self.length * np.clip(0.7 + 0.3 * speed, 0.7, 1.4), self.thickness, colors)


class SunAndMoon:
    """The sun by day, the moon by night: dabs of paint in turning rings."""

    def __init__(self, radius=34):
        dabs = 260
        distances = radius * np.sqrt(randomizer.random(dabs))
        distance, angle = list(distances), list(randomizer.uniform(0, FULL_TURN, dabs))
        ring = list(np.where(distances < 0.45 * radius, 0, np.where(distances < 0.75 * radius, 1, 2)))
        length = [8] * dabs
        for number, ring_size in enumerate([1.3, 1.65, 2.05]):
            around = int(FULL_TURN * ring_size * radius / 6)
            distance += list(ring_size * radius + randomizer.normal(0, 3, around))
            angle += list(np.linspace(0, FULL_TURN, around, endpoint=False) + randomizer.random(around) * 0.1)
            ring += [3 + number] * around
            length += [12] * around
        self.distance, self.angle = np.array(distance, FLOAT), np.array(angle, FLOAT)
        self.ring, self.length = np.array(ring), np.array(length, FLOAT)
        self.spin = np.array([0.1, -0.15, 0.2, -0.25, 0.3, -0.35])[self.ring]
        self.radius = radius

    def draw(self, canvas, seconds, mix):
        angle = self.angle + self.spin * seconds
        pos_x = SUN_POSITION[0] + self.distance * np.cos(angle)
        pos_y = SUN_POSITION[1] + self.distance * np.sin(angle)
        colors = np.einsum("s,snc->nc", mix, SUN_MOON_COLORS[:, self.ring])
        # At night a shadow covers part of the disc and leaves a crescent moon.
        shadow = (np.hypot(pos_x - SUN_POSITION[0] - 0.45 * self.radius, pos_y - SUN_POSITION[1] + 0.3 * self.radius)
                  < 0.85 * self.radius) & (self.ring < 3)
        colors[shadow] += (PALETTE[SKY, 3, 0] - colors[shadow]) * mix[3]
        straight_strokes(canvas, pos_x, pos_y, angle + np.pi / 2, self.length, np.full(len(pos_x), 4), colors)


class Stars:
    def __init__(self):
        places = [(0.30, 0.07), (0.42, 0.13), (0.55, 0.06), (0.62, 0.18), (0.36, 0.33), (0.92, 0.05),
                  (0.88, 0.35), (0.50, 0.40), (0.97, 0.22), (0.26, 0.20), (0.74, 0.42)]
        self.stars = []
        for across, down in places:
            size = randomizer.uniform(0.6, 1.3)
            distance, angle, ring = [], [], []
            for number, ring_size in enumerate([0, 3, 7, 12, 18]):
                around = 3 if ring_size == 0 else int(FULL_TURN * ring_size * size / 4.5) + 4
                distance += [ring_size * size] * around
                angle += list(np.linspace(0, FULL_TURN, around, endpoint=False))
                ring += [number] * around
            self.stars.append((across * WIDTH, down * HEIGHT, np.array(distance, FLOAT), np.array(angle, FLOAT),
                               np.array(ring), randomizer.uniform(0, FULL_TURN)))

    def draw(self, canvas, seconds, mix):
        for centre_x, centre_y, distance, angle, ring, phase in self.stars:
            pulse = 1 + 0.18 * np.sin(seconds * 3 + phase)
            turning = angle + 0.4 * seconds * (1 if phase > np.pi else -1)
            pos_x = centre_x + distance * pulse * np.cos(turning)
            pos_y = centre_y + distance * pulse * np.sin(turning)
            straight_strokes(canvas, pos_x, pos_y, turning + np.pi / 2, np.full(len(pos_x), 7, FLOAT),
                             np.full(len(pos_x), 3), STAR_COLORS[ring])


# Life in each season
class SeasonLife:
    def __init__(self):
        count = 260
        self.leaves = dict(start_x=randomizer.uniform(0, WIDTH, count), start_y=randomizer.uniform(0, HEIGHT, count),
                           speed=randomizer.uniform(25, 60, count), swing=randomizer.uniform(10, 40, count),
                           rate=randomizer.uniform(0.8, 2.0, count), phase=randomizer.uniform(0, FULL_TURN, count),
                           color=LEAF_COLORS[randomizer.integers(0, len(LEAF_COLORS), count)])
        count = 650
        self.snow = dict(start_x=randomizer.uniform(0, WIDTH, count), start_y=randomizer.uniform(0, HEIGHT, count),
                         closeness=randomizer.uniform(0, 1, count) ** 1.5, phase=randomizer.uniform(0, FULL_TURN, count))
        count = 9
        self.crows = dict(start_x=randomizer.uniform(0, WIDTH, count), start_y=randomizer.uniform(0.2, 0.4, count) * HEIGHT,
                          size=randomizer.uniform(6, 11, count), speed=randomizer.uniform(20, 45, count),
                          phase=randomizer.uniform(0, FULL_TURN, count))
        self.poppies = self.scatter_in_field(9, 0.72, 100)
        poppy_reds = np.array([hex_to_rgb(code) for code in ("#e8202a", "#ff3a2a", "#c8102a")], FLOAT)
        self.poppies["color"] = poppy_reds[randomizer.integers(0, 3, len(self.poppies["start_x"]))]
        self.sparkles = self.scatter_in_field(7, 0.58, 220)
        count = 70
        self.fireflies = dict(start_x=randomizer.uniform(0, WIDTH, count), start_y=randomizer.uniform(0.58, 0.97, count) * HEIGHT,
                              phase=randomizer.uniform(0, FULL_TURN, count))

    @staticmethod
    def scatter_in_field(spacing, top, count):
        points = scattered_grid(spacing, 0, int(top * HEIGHT), WIDTH, HEIGHT - 6)
        points = points[(points[:, 0] < WIDTH - 1) & (points[:, 1] < HEIGHT - 1)]
        points = points[SCENE[points[:, 1].astype(int), points[:, 0].astype(int)] == FIELD]
        points = points[randomizer.permutation(len(points))[:count]]
        return dict(start_x=points[:, 0], start_y=points[:, 1], phase=randomizer.uniform(0, FULL_TURN, len(points)))

    def summer_poppies(self, canvas, seconds, amount):
        poppies = self.poppies
        count = int(len(poppies["start_x"]) * amount)
        if count == 0:
            return
        pos_y = poppies["start_y"][:count]
        nearness = (pos_y / HEIGHT - 0.72) / 0.28
        pos_x = poppies["start_x"][:count] + 2.5 * np.sin(seconds * 1.8 - poppies["start_x"][:count] * 0.012)
        straight_strokes(canvas, pos_x, pos_y, poppies["phase"][:count], 2 + 3 * nearness,
                         (3 + 3 * nearness).astype(int), poppies["color"][:count])

    def summer_crows(self, canvas, seconds, amount):
        crows = self.crows
        for number in range(int(round(len(crows["start_x"]) * amount))):
            pos_x = (crows["start_x"][number] + crows["speed"][number] * seconds) % (WIDTH + 60) - 30
            pos_y = crows["start_y"][number] + 6 * np.sin(seconds * 1.3 + crows["phase"][number])
            wing = crows["size"][number]
            flap = 0.35 + 0.4 * np.sin(seconds * 9 + crows["phase"][number])
            for side in (-1, 1):
                body = (int(pos_x * 16), int(pos_y * 16))
                wing_tip = (int((pos_x + side * wing * np.cos(flap)) * 16), int((pos_y - wing * np.sin(flap)) * 16))
                cv2.line(canvas, body, wing_tip, (22, 20, 30), 3, cv2.LINE_AA, 4)

    def autumn_leaves(self, canvas, seconds, amount):
        leaves = self.leaves
        count = int(len(leaves["start_x"]) * amount)
        if count == 0:
            return
        pos_y = (leaves["start_y"][:count] + leaves["speed"][:count] * seconds) % (HEIGHT + 40) - 20
        drift = leaves["swing"][:count] * np.sin(seconds * leaves["rate"][:count] + leaves["phase"][:count])
        pos_x = (leaves["start_x"][:count] + 30 * seconds + drift) % WIDTH
        spin = leaves["phase"][:count] + seconds * leaves["rate"][:count] * 2
        straight_strokes(canvas, pos_x, pos_y, spin, np.full(count, 7, FLOAT), np.full(count, 4), leaves["color"][:count])

    def winter_snow(self, canvas, seconds, amount):
        # Close flakes are bigger, faster and pushed harder by the wind.
        # Each one gets a soft blue edge and a white core.
        snow = self.snow
        count = int(len(snow["start_x"]) * amount)
        if count == 0:
            return
        closeness = snow["closeness"][:count]
        gust = 40 * np.sin(seconds * 0.35) + 15 * np.sin(seconds * 1.1)
        pos_y = (snow["start_y"][:count] + (30 + 90 * closeness) * seconds) % (HEIGHT + 20) - 10
        pos_x = (snow["start_x"][:count] + (12 * seconds + gust) * (0.4 + closeness)
                 + 8 * np.sin(seconds * 1.3 + snow["phase"][:count])) % WIDTH
        size = (1.5 + 4.5 * closeness).astype(int)
        big = closeness > 0.45
        straight_strokes(canvas, pos_x[big], pos_y[big], snow["phase"][:count][big], np.ones(big.sum(), FLOAT),
                         size[big] + 2, np.array([0.70, 0.80, 1.0], FLOAT))
        straight_strokes(canvas, pos_x, pos_y, snow["phase"][:count], np.ones(count, FLOAT), size,
                         np.array([1.0, 1.0, 1.0], FLOAT))

    def winter_sparkles(self, canvas, seconds, amount):
        # The snow on the ground sparkles: tiny crosses that blink on and off.
        sparkles = self.sparkles
        count = int(len(sparkles["start_x"]) * amount)
        if count == 0:
            return
        shining = np.sin(seconds * 3 + sparkles["phase"][:count] * 5) ** 16 > 0.3
        pos_x, pos_y = sparkles["start_x"][:count][shining], sparkles["start_y"][:count][shining]
        length = np.full(len(pos_x), 6, FLOAT)
        for angle in (0, np.pi / 2):
            straight_strokes(canvas, pos_x, pos_y, np.full(len(pos_x), angle, FLOAT), length, 1,
                             np.array([1.0, 1.0, 1.0], FLOAT))

    def chimney_smoke(self, canvas, seconds, amount, mix):
        # Puffs rise, curl and fade into the sky.
        puffs = int(14 * amount)
        if puffs == 0:
            return
        sky = np.einsum("s,sc->c", mix, PALETTE[SKY, :, 0])
        smoke = np.array([0.93, 0.93, 1.0], FLOAT)
        for number, (chimney_x, chimney_y) in enumerate(VILLAGE["chimneys"]):
            age = (seconds * 0.22 + np.arange(puffs) / 14 + number * 0.37) % 1
            pos_x = chimney_x + age * 28 + 6 * age * np.sin(age * 8 + seconds * 1.5 + number)
            pos_y = chimney_y - age * 75
            colors = smoke + (sky - smoke) * (age ** 1.4)[:, None]
            straight_strokes(canvas, pos_x, pos_y, age * 4 + number, 3 + 9 * age, (3 + 5 * age).astype(int), colors)

    def night_fireflies(self, canvas, seconds, amount):
        fireflies = self.fireflies
        count = int(len(fireflies["start_x"]) * amount)
        if count == 0:
            return
        phase = fireflies["phase"][:count]
        pos_x = fireflies["start_x"][:count] + 18 * np.sin(seconds * 0.5 + phase)
        pos_y = fireflies["start_y"][:count] + 10 * np.sin(seconds * 0.7 + 2 * phase)
        glow = (0.5 + 0.5 * np.sin(seconds * 2.5 + phase * 3))[:, None]
        colors = np.array([[1.0, 0.95, 0.4]], FLOAT) * glow + np.array([[0.1, 0.25, 0.25]], FLOAT) * (1 - glow)
        straight_strokes(canvas, pos_x, pos_y, phase, np.full(count, 2, FLOAT), np.full(count, 3), colors)


def village_outlines(canvas, mix):
    # Van Gogh outlined his houses in dark blue, so these get a blue outline too.
    ink = tuple(int(channel) for channel in np.clip(mix @ OUTLINE_COLORS * 255, 0, 255))
    for shape in VILLAGE["shapes"]:
        cv2.polylines(canvas, [shape * 16], True, ink, 2, cv2.LINE_AA, 4)
    for left, top, right, bottom in VILLAGE["doors"]:
        cv2.rectangle(canvas, (left, top), (right, bottom), ink, -1, cv2.LINE_AA)


# Canvas
SCENE_SMALL = cv2.resize(SCENE, (WIDTH // 4, HEIGHT // 4), interpolation=cv2.INTER_NEAREST)
PIXEL_Y, PIXEL_X = np.mgrid[0:HEIGHT, 0:WIDTH].astype(FLOAT)
CANVAS_WEAVE = (1 + 0.03 * np.sin(PIXEL_X * 1.9) * np.sin(PIXEL_Y * 1.9)
                + cv2.GaussianBlur(randomizer.normal(0, 0.05, (HEIGHT, WIDTH)).astype(FLOAT), (0, 0), 0.8))[..., None]
VIGNETTE = (1 - 0.32 * (((PIXEL_X / WIDTH - 0.5) * 1.6) ** 2 + ((PIXEL_Y / HEIGHT - 0.5) * 1.3) ** 2))[..., None]


def underpaint(mix):
    base_colors = np.einsum("s,rsc->rc", mix, PALETTE[:, :, 0])
    layer = cv2.resize(base_colors[SCENE_SMALL], (WIDTH, HEIGHT), interpolation=cv2.INTER_LINEAR)
    return np.clip(cv2.GaussianBlur(layer, (0, 0), 6) * 255, 0, 255).astype(np.uint8)


def finish(canvas, mix):
    picture = canvas.astype(FLOAT) / 255
    # Light the thick paint from the top left, so every stroke has a little relief.
    brightness = cv2.GaussianBlur(cv2.cvtColor(picture, cv2.COLOR_RGB2GRAY), (0, 0), 1.1)
    slope_x = cv2.Sobel(brightness, cv2.CV_32F, 1, 0, ksize=3)
    slope_y = cv2.Sobel(brightness, cv2.CV_32F, 0, 1, ksize=3)
    picture = picture * (1 + 0.13 * np.clip(-(slope_x + slope_y), -2, 2))[..., None] * CANVAS_WEAVE
    picture += ((mix[3] + 0.6 * mix[2]) * WINDOW_GLOW)[..., None] * np.array([1.0, 0.8, 0.35], FLOAT) * 0.5
    grey = picture @ np.array([0.3, 0.59, 0.11], FLOAT)
    picture = grey[..., None] + (picture - grey[..., None]) * 1.22
    small = cv2.resize(picture, (WIDTH // 4, HEIGHT // 4), interpolation=cv2.INTER_AREA)
    bloom = cv2.resize(cv2.GaussianBlur(np.clip(small - 0.75, 0, None), (0, 0), 5), (WIDTH, HEIGHT))
    picture = (picture + bloom * (0.5 + 0.6 * mix[3])) * VIGNETTE
    return np.clip(picture * 255, 0, 255).astype(np.uint8)


class Painter:
    def __init__(self):
        self.ground = GroundStrokes()
        self.sky = Sky()
        self.sun_and_moon = SunAndMoon()
        self.stars = Stars()
        self.life = SeasonLife()
        self.stroke_count = self.ground.count + self.sky.count

    def paint(self, seconds):
        mix, season, progress = season_mix(seconds)
        canvas = underpaint(mix)
        self.sky.draw(canvas, seconds, mix)
        if mix[3] > 0.01:
            starry = canvas.copy()
            self.stars.draw(starry, seconds, mix)
            canvas = cv2.addWeighted(starry, float(mix[3]), canvas, float(1 - mix[3]), 0)
        self.sun_and_moon.draw(canvas, seconds, mix)
        self.ground.draw(canvas, seconds, mix)
        village_outlines(canvas, mix)
        life = self.life
        life.chimney_smoke(canvas, seconds, min(1.0, mix[2] + 0.7 * mix[3]), mix)
        life.summer_poppies(canvas, seconds, mix[0])
        life.summer_crows(canvas, seconds, mix[0])
        life.autumn_leaves(canvas, seconds, mix[1])
        life.winter_sparkles(canvas, seconds, mix[2])
        life.winter_snow(canvas, seconds, mix[2])
        life.night_fireflies(canvas, seconds, mix[3])
        return finish(canvas, mix), season, progress


# Code panel
FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "DejaVuSansMono.ttf",
              "/System/Library/Fonts/Menlo.ttc", "C:/Windows/Fonts/consola.ttf"]


def load_font(size):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


class CodePanel:
    """An editor beside the painting, showing this file at the season playing now."""
    LINE_HEIGHT, TAB_HEIGHT, STATUS_HEIGHT = 18, 34, 24
    BACKGROUND, LINE_NUMBER_COLOR = (13, 17, 23), (90, 100, 112)
    SYNTAX_COLORS = {"keyword": (255, 123, 114), "string": (165, 214, 255), "comment": (125, 133, 144),
                     "number": (121, 192, 255), "symbol": (201, 209, 217), "definition": (210, 168, 255),
                     "name": (201, 209, 217)}
    KEYWORDS = {"def", "class", "return", "for", "in", "if", "else", "elif", "while", "import", "from", "as",
                "and", "or", "not", "with", "try", "except", "pass", "None", "True", "False", "lambda", "yield"}

    def __init__(self, path):
        source = open(path, encoding="utf-8").read()
        self.name = os.path.basename(path)
        self.lines = source.split("\n")
        self.font = load_font(13)
        self.small_font = load_font(12)
        self.char_width = self.font.getlength("M")
        self.gutter = 58
        sheet = Image.new("RGB", (CODE_WIDTH, len(self.lines) * self.LINE_HEIGHT + HEIGHT), self.BACKGROUND)
        pen = ImageDraw.Draw(sheet)
        previous = None
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            kind, text, (row, column) = token.type, token.string, token.start
            if not text.strip():
                continue
            if kind == tokenize.COMMENT:
                style = "comment"
            elif kind == tokenize.STRING:
                style = "string"
            elif kind == tokenize.NUMBER:
                style = "number"
            elif kind == tokenize.OP:
                style = "symbol"
            elif kind == tokenize.NAME:
                style = "definition" if previous in ("def", "class") else "keyword" if text in self.KEYWORDS else "name"
            else:
                style = "name"
            for line_offset, piece in enumerate(text.split("\n")):
                start = column if line_offset == 0 else 0
                pen.text((self.gutter + start * self.char_width, (row - 1 + line_offset) * self.LINE_HEIGHT + 2),
                         piece, font=self.font, fill=self.SYNTAX_COLORS[style])
            previous = text
        self.sheet = np.array(sheet)
        self.view_height = HEIGHT - self.TAB_HEIGHT - self.STATUS_HEIGHT
        self.visible_lines = self.view_height // self.LINE_HEIGHT
        self.season_code = [self.find("def summer_crows"), self.find("def autumn_leaves"),
                            self.find("def winter_snow"), self.find("def night_fireflies")]
        self.scroll = self.season_code[0][0] - self.visible_lines * 0.35

    def find(self, text):
        first = next(number for number, line in enumerate(self.lines) if text in line)
        after = next((number for number in range(first + 1, len(self.lines))
                      if self.lines[number].strip().startswith("def ")), first + 12)
        return first, after - 1

    def draw(self, season, progress, seconds, stroke_count):
        first, last = self.season_code[season]
        current = int(first + min(progress / 0.62, 1) * (last - first))
        self.scroll += (current - self.visible_lines * 0.35 - self.scroll) * 0.1
        top = int(np.clip(self.scroll * self.LINE_HEIGHT, 0, self.sheet.shape[0] - self.view_height - 1))
        body = Image.fromarray(self.sheet[top:top + self.view_height].copy())
        pen = ImageDraw.Draw(body)
        current_y = current * self.LINE_HEIGHT - top
        pen.rectangle((0, current_y, CODE_WIDTH, current_y + self.LINE_HEIGHT - 1), fill=None, outline=(48, 54, 61))
        first_visible = top // self.LINE_HEIGHT
        for number in range(first_visible, min(first_visible + self.visible_lines + 2, len(self.lines))):
            color = (230, 237, 243) if number == current else self.LINE_NUMBER_COLOR
            pen.text((self.gutter - 16, number * self.LINE_HEIGHT - top + 3), str(number + 1),
                     font=self.small_font, fill=color, anchor="ra")
        if int(seconds * 2) % 2 == 0:
            cursor_x = self.gutter + len(self.lines[current]) * self.char_width + 1
            pen.rectangle((cursor_x, current_y + 2, cursor_x + 1, current_y + self.LINE_HEIGHT - 2), fill=(230, 237, 243))

        tab = Image.new("RGB", (CODE_WIDTH, self.TAB_HEIGHT), (1, 4, 9))
        pen = ImageDraw.Draw(tab)
        tab_width = self.font.getlength(self.name) + 46
        pen.rectangle((0, 0, tab_width, self.TAB_HEIGHT), fill=self.BACKGROUND)
        pen.rectangle((0, 0, tab_width, 1), fill=(240, 196, 70))
        pen.ellipse((14, 13, 22, 21), fill=(240, 196, 70))
        pen.text((30, 9), self.name, font=self.font, fill=(230, 237, 243))

        status = Image.new("RGB", (CODE_WIDTH, self.STATUS_HEIGHT), (31, 42, 68))
        pen = ImageDraw.Draw(status)
        pen.text((12, 5), f"Python    UTF-8    Ln {current + 1}, Col 1", font=self.small_font, fill=(220, 228, 240))
        clock = f"{int(seconds) // 60:02d}:{int(seconds) % 60:02d}"
        right_text = f"{SEASONS[season]}    {stroke_count:,} strokes    {FPS} fps    {clock}"
        pen.text((CODE_WIDTH - 12, 5), right_text, font=self.small_font, fill=(220, 228, 240), anchor="ra")

        panel = np.concatenate([np.array(tab), np.array(body), np.array(status)])
        panel[:, 0] = (48, 54, 61)
        return panel


def frames(total_seconds):
    painter = Painter()
    panel = CodePanel(os.path.abspath(__file__))
    for frame_number in range(int(total_seconds * FPS)):
        seconds = frame_number / FPS
        painting, season, progress = painter.paint(seconds)
        yield np.concatenate([painting, panel.draw(season, progress, seconds, painter.stroke_count)], axis=1)


def main():
    options = argparse.ArgumentParser(description="Starry Seasons: a Van Gogh style landscape painted by code.")
    options.add_argument("--out", help="save a video to this file instead of opening a window")
    options.add_argument("--seconds", type=float, default=YEAR_SECONDS, help="video length in seconds (default: one year)")
    options.add_argument("--still", type=float, help="save one frame at this many seconds as a PNG")
    args = options.parse_args()

    if args.still is not None:
        for frame in frames(args.still + 1 / FPS):
            pass
        name = f"still_{args.still:05.2f}.png"
        Image.fromarray(frame).save(name)
        print(f"saved {name}")
        return

    if args.out:
        size = f"{WIDTH + CODE_WIDTH}x{HEIGHT}"
        if shutil.which("ffmpeg"):
            encoder = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                        "-s", size, "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                                        "-crf", "19", "-pix_fmt", "yuv420p", args.out], stdin=subprocess.PIPE)
            write = lambda frame: encoder.stdin.write(frame.tobytes())
            close = lambda: (encoder.stdin.close(), encoder.wait())
        else:
            writer = cv2.VideoWriter(args.out, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (WIDTH + CODE_WIDTH, HEIGHT))
            write = lambda frame: writer.write(cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
            close = writer.release
        total = int(args.seconds * FPS)
        for frame_number, frame in enumerate(frames(args.seconds)):
            write(frame)
            if frame_number % FPS == 0:
                print(f"\rpainting frame {frame_number} of {total}", end="", flush=True)
        close()
        print(f"\nsaved {args.out}")
        return

    title = "Starry Seasons  (press Q to quit)"
    cv2.namedWindow(title, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(title, (WIDTH + CODE_WIDTH) * 2 // 3, HEIGHT * 2 // 3)
    for frame in frames(10 ** 7):
        cv2.imshow(title, cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
        if cv2.waitKey(1) & 0xFF in (27, ord("q")):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
