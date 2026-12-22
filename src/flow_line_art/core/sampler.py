"""A sampler plate: small numbered drafts of every style, shape and look option, filled in one slice.

Each draft is its own object on the plate, named with its number and label so the slicer's
object list doubles as the map. The slicing step finds each object's own top layers by its
name and replaces them with that draft's line, the way a single base is filled.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from . import art as art_module
from . import constant_styles, gcode, splice
from .image import GrayImage

SAMPLER_MODE = "sampler"
SPACING = 40.0  # mm between draft centers; the widest draft is 36 mm
COLUMNS = 5
ROWS = 5
RELIEF_LAYERS = 3
RING = 1.0  # a 2 mm ring takes too much of a 30 mm draft
SQUARE, WIDE, HEX = (30.0, 30.0), (36.0, 24.0), (32.0, 32.0)
NAME_PREFIX = "FLA "
SIZE_TOLERANCE = 1.5  # mm between a sliced object's extent and its draft's outline
TOWER_CLEARANCE = 3.0  # mm kept clear around the prime tower, for its brim
EXCLUDED_CLEARANCE = 15.0  # mm kept from a printer's excluded area; OrcaSlicer 2.5.2 refused a draft 8 mm away as "too close"
NUDGES = (0.0, -0.5, 0.5, -1.0, 1.0)  # shares of the bed's spare room to shift the grid by, nearest first
NUMBER = r"-?\d+(?:\.\d+)?"

# Label, then the settings that differ from the tab's own.
DRAFTS = (
    ("Spiral circle", {"mode": "spiral", "shape": "circle", "size": SQUARE}),
    ("Spiral square", {"mode": "spiral", "shape": "square", "size": SQUARE}),
    ("Spiral rectangle", {"mode": "spiral", "shape": "rectangle", "size": WIDE}),
    ("Spiral oval", {"mode": "spiral", "shape": "oval", "size": WIDE}),
    ("Spiral hexagon", {"mode": "spiral", "shape": "hexagon", "size": HEX}),
    ("Zigzag circle", {"mode": "raster", "shape": "circle", "size": SQUARE}),
    ("Zigzag square", {"mode": "raster", "shape": "square", "size": SQUARE}),
    ("Zigzag rectangle", {"mode": "raster", "shape": "rectangle", "size": WIDE}),
    ("Zigzag oval", {"mode": "raster", "shape": "oval", "size": WIDE}),
    ("Zigzag hexagon", {"mode": "raster", "shape": "hexagon", "size": HEX}),
    ("Zigzag diagonal rows", {"mode": "raster", "shape": "square", "size": SQUARE, "row_angle": 45.0}),
    ("Zigzag rows down", {"mode": "raster", "shape": "square", "size": SQUARE, "row_angle": 90.0}),
    ("Waves square", {"mode": "wave", "shape": "square", "size": SQUARE}),
    ("Waves hexagon", {"mode": "wave", "shape": "hexagon", "size": HEX}),
    ("Hilbert square", {"mode": "hilbert", "shape": "square", "size": SQUARE}),
    ("Relief circle, 3 layers", {"mode": "relief", "shape": "circle", "size": SQUARE, "art_layers": RELIEF_LAYERS}),
    ("Calibration, no picture", {"mode": "calibration", "shape": "circle", "size": SQUARE}),
    ("Zigzag inverted", {"mode": "raster", "shape": "square", "size": SQUARE, "invert": True}),
    ("Zigzag automatic tone off", {"mode": "raster", "shape": "square", "size": SQUARE, "auto_tone": False, "contrast": 1.0, "gamma": 1.0}),
    ("Zigzag contrast 2", {"mode": "raster", "shape": "square", "size": SQUARE, "contrast": 2.0}),
    ("Zigzag gamma 1.8", {"mode": "raster", "shape": "square", "size": SQUARE, "gamma": 1.8}),
    ("Zigzag narrow widths", {"mode": "raster", "shape": "square", "size": SQUARE, "narrow": True}),
    ("Zigzag wide rows", {"mode": "raster", "shape": "square", "size": SQUARE, "wide_rows": True}),
    ("Zigzag without ring", {"mode": "raster", "shape": "square", "size": SQUARE, "ring": 0.0}),
)
NARROW_WIDTHS_PER_NOZZLE = (0.75, 1.25)
WIDE_PITCH_PER_NOZZLE = 2.5
WIDE_WIDTH_MAX_PER_NOZZLE = 2.0


ONE_WIDTH_SIDE = (64.0, 64.0)  # the one-width styles need 60 mm per side
ONE_WIDTH_DRAFTS = (
    ("TSP square", {"mode": "tsp", "shape": "square", "size": ONE_WIDTH_SIDE}),
    ("TSP circle", {"mode": "tsp", "shape": "circle", "size": ONE_WIDTH_SIDE}),
    ("Freq. waves square", {"mode": "frequency", "shape": "square", "size": ONE_WIDTH_SIDE}),
    ("Freq. waves circle", {"mode": "frequency", "shape": "circle", "size": ONE_WIDTH_SIDE}),
    ("Adaptive square", {"mode": "adaptive", "shape": "square", "size": ONE_WIDTH_SIDE}),
    ("Adaptive circle", {"mode": "adaptive", "shape": "circle", "size": ONE_WIDTH_SIDE}),
    ("TSP detail spacing 2", {"mode": "tsp", "shape": "square", "size": ONE_WIDTH_SIDE, "spacing": 2.0}),
    ("Freq. waves detail spacing 2", {"mode": "frequency", "shape": "square", "size": ONE_WIDTH_SIDE, "spacing": 2.0}),
)


@dataclass(frozen=True)
class Layout:
    """One sampler plate: its drafts and the grid they sit on, one cell left free for the prime tower."""
    key: str
    drafts: tuple
    columns: int
    rows: int
    spacing: float  # mm between draft centers
    reach: float  # mm from a draft's center to its farthest edge
    first_number: int  # the plates number their drafts on from each other, so names never clash

    @property
    def back_left(self) -> tuple:
        return (0, self.rows - 1)

    @property
    def middle(self) -> tuple:
        return ((self.columns - 1) / 2, (self.rows - 1) / 2)


FLOW = Layout("flow", DRAFTS, COLUMNS, ROWS, SPACING, max(max(SQUARE), max(WIDE), max(HEX)) / 2, 1)
ONE_WIDTH_GRID = 3  # 3 x 3 cells: eight drafts and the tower
ONE_WIDTH_SPACING = 72.0  # mm: 64 mm drafts, 208 mm in all, leaving room to steer clear of the tower and excluded area
ONE_WIDTH = Layout("one_width", ONE_WIDTH_DRAFTS, ONE_WIDTH_GRID, ONE_WIDTH_GRID, ONE_WIDTH_SPACING, max(ONE_WIDTH_SIDE) / 2, len(DRAFTS) + 1)
LAYOUTS = {layout.key: layout for layout in (FLOW, ONE_WIDTH)}
DRAFT_REACH = FLOW.reach


def name(index: int, layout: Layout = FLOW) -> str:
    """The object name: its number and label, as the slicer's object list shows it."""
    return f"{NAME_PREFIX}{index + layout.first_number:02d} {layout.drafts[index][0]}"


@dataclass(frozen=True)
class Tower:
    """The prime tower as the process preset places it: front-left corner and width, in plate millimeters."""
    x: float
    y: float
    width: float


def offsets(free_cell: tuple | None = None, layout: Layout = FLOW) -> list:
    """Draft centers around the grid's middle, front row first; one cell (back left by default) stays free for the prime tower."""
    free_cell = free_cell or layout.back_left
    middle = layout.middle
    cells = [(column, row) for row in range(layout.rows) for column in range(layout.columns) if (column, row) != free_cell]
    return [((column - middle[0]) * layout.spacing, (row - middle[1]) * layout.spacing) for column, row in cells[: len(layout.drafts)]]


def tower_from_config(get_config) -> Tower | None:
    """The tower from the process preset, or None when a value is missing. Per-plate lists use their first value."""
    values = []
    for key in ("wipe_tower_x", "wipe_tower_y", "prime_tower_width"):
        match = re.search(NUMBER, str(get_config(key) or ""))
        if not match:
            return None
        values.append(float(match.group()))
    return Tower(*values)


def tower_box(tower: Tower, bed: tuple) -> tuple:
    """Where the tower lands with its clearance. OrcaSlicer keeps the tower on the plate, so a position past the
    back edge moves in. The depth depends on the purge volume; the width is a safe bound for two filaments."""
    depth = tower.width
    x = min(max(tower.x, bed[0]), bed[2] - tower.width)
    y = min(max(tower.y, bed[1]), bed[3] - depth)
    return (x - TOWER_CLEARANCE, y - TOWER_CLEARANCE, x + tower.width + TOWER_CLEARANCE, y + depth + TOWER_CLEARANCE)


def _grid_center_on_bed(center: tuple, bed: tuple, layout: Layout) -> tuple:
    half_width = layout.middle[0] * layout.spacing + layout.reach
    half_depth = layout.middle[1] * layout.spacing + layout.reach
    return (min(max(center[0], bed[0] + half_width), bed[2] - half_width),
            min(max(center[1], bed[1] + half_depth), bed[3] - half_depth))


def _clear_of(box: tuple, positions: list, reach: float) -> bool:
    return all(x + reach <= box[0] or x - reach >= box[2] or y + reach <= box[1] or y - reach >= box[3]
               for x, y in positions)


def excluded_boxes(get_config) -> list:
    """The printer's excluded areas (such as the X1's front-left corner) as boxes, from its preset."""
    boxes = []
    for area in str(get_config("bed_exclude_area") or "").split(";"):
        points = [tuple(float(value) for value in point.split("x")) for point in area.split(",") if "x" in point]
        if len(points) >= 3:
            xs, ys = zip(*points)
            boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return boxes


def _grow(box: tuple, margin: float) -> tuple:
    return (box[0] - margin, box[1] - margin, box[2] + margin, box[3] + margin)


def _cell_offset(cell: tuple, layout: Layout) -> tuple:
    return ((cell[0] - layout.middle[0]) * layout.spacing, (cell[1] - layout.middle[1]) * layout.spacing)


def _candidates(layout: Layout, bed: tuple, center: tuple, tower_middle: tuple | None):
    """(free cell, grid center) pairs, best first: the free cell under the tower (or back left), then nudges of the grid."""
    cells = [(column, row) for row in range(layout.rows) for column in range(layout.columns)]
    if tower_middle is None:
        cells.sort(key=lambda cell: cell != layout.back_left)
    else:
        plate_middle = ((bed[0] + bed[2]) / 2, (bed[1] + bed[3]) / 2)
        cells.sort(key=lambda cell: sum((plate_middle[i] + _cell_offset(cell, layout)[i] - tower_middle[i]) ** 2 for i in (0, 1)))
    width, depth = footprint(layout)
    spare = ((bed[2] - bed[0] - width) / 2, (bed[3] - bed[1] - depth) / 2)
    for cell in cells:
        offset = _cell_offset(cell, layout)
        wanted = center if tower_middle is None else (tower_middle[0] - offset[0], tower_middle[1] - offset[1])
        for nudge_x in NUDGES:
            for nudge_y in NUDGES:
                yield cell, _grid_center_on_bed((wanted[0] + nudge_x * spare[0], wanted[1] + nudge_y * spare[1]), bed, layout)


def footprint(layout: Layout = FLOW) -> tuple:
    """Width and depth the whole sampler needs."""
    return tuple((count - 1) * layout.spacing + 2 * layout.reach for count in (layout.columns, layout.rows))


def draft_params(base: art_module.Params, index: int, layout: Layout = FLOW) -> art_module.Params:
    """The tab's settings with one draft's style, shape and look option."""
    settings = dict(layout.drafts[index][1])
    width, height = settings.pop("size")
    nozzle = base.nozzle or art_module.Machine().nozzle
    if settings.pop("narrow", False):
        settings["width_min"], settings["width_max"] = (round(nozzle * share, 2) for share in NARROW_WIDTHS_PER_NOZZLE)
    if settings.pop("wide_rows", False):
        settings["pitch"] = round(nozzle * WIDE_PITCH_PER_NOZZLE, 2)
        settings["width_max"] = round(nozzle * WIDE_WIDTH_MAX_PER_NOZZLE, 2)
    settings.setdefault("ring", RING)
    settings.setdefault("art_layers", 1)
    settings.setdefault("row_angle", 0.0)
    return replace(base, width=width, height=height, diameter=max(width, height), **settings)


def all_params(base: art_module.Params, layout: Layout = FLOW) -> list:
    return [draft_params(base, index, layout) for index in range(len(layout.drafts))]


def check_fits(machine: art_module.Machine, layout: Layout = FLOW) -> None:
    width, depth = footprint(layout)
    bed_width, bed_depth = machine.bed[2] - machine.bed[0], machine.bed[3] - machine.bed[1]
    if width > bed_width or depth > bed_depth:
        raise art_module.ArtError(f"The sampler needs a {width:g} x {depth:g} mm plate; this printer has {bed_width:g} x {bed_depth:g} mm.")


def job(base: art_module.Params, image: GrayImage | None, version: int, layout: Layout = FLOW, routes: dict | None = None) -> dict:
    """`routes`: each one-width draft's path by object name, found when the plate was added, so slicing never searches."""
    data = {"version": version, "mode": SAMPLER_MODE, "layout": layout.key, "params": base.to_dict(), "image": None}
    if image is not None:
        data["image"] = {"width": image.width, "height": image.height, "data": image.to_base64()}
    if routes:
        data["routes"] = {draft: [list(point) for point in points] for draft, points in routes.items()}
    return data


def find_routes(base: art_module.Params, image: GrayImage | None, machine: art_module.Machine, layout: Layout, stop=None) -> dict:
    """Each one-width draft's path by object name. Slow: seconds per draft, up to a minute for a detailed picture."""
    extra = {} if stop is None else {"stop": stop}
    return {
        name(index, layout): art_module.constant_route(params, image, machine, **extra)
        for index, params in enumerate(all_params(base, layout))
        if constant_styles.is_constant(params.mode)
    }


@dataclass(frozen=True)
class Segment:
    """One object's part of one layer: the lines to replace and where they sit."""
    first: int
    last: int  # exclusive
    name: str
    layer_z: float
    center: tuple
    size: tuple


_START = re.compile(r"; start printing object, unique label id: (\d+)")
_STOP_NAMED = re.compile(r"; stop printing object (.+) id:\d+ copy \d+")
_STOP = "; stop printing object, unique label id: {}"


def _object_names(lines: list) -> dict:
    """Unique label id to object name, read from the named stop marker before each closing one."""
    names, last_name = {}, None
    for line in lines:
        match = _STOP_NAMED.match(line)
        if match:
            last_name = match.group(1).strip()
            continue
        if line.startswith("; stop printing object, unique label id: ") and last_name is not None:
            names.setdefault(line.rsplit(" ", 1)[1].strip(), last_name)
    return names


def _extent(lines: list, first: int, last: int) -> tuple | None:
    xs, ys = [], []
    for line in lines[first:last]:
        match = re.match(r"G1 X([-\d.]+) Y([-\d.]+) E([\d.]+)", line)
        if match and float(match.group(3)) > 0:
            xs.append(float(match.group(1)))
            ys.append(float(match.group(2)))
    if not xs:
        return None
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), (max(xs) - min(xs), max(ys) - min(ys))


def segments(lines: list) -> list:
    """Every object's extruding part of every layer, bottom layer first.

    A stop marker can come after the next layer's header; the replaced part ends before that header.
    """
    marks = [i for i, line in enumerate(lines) if line.startswith(splice._LAYER_MARKS)]
    names = _object_names(lines)
    found = []
    for number, mark in enumerate(marks):
        layer_end = marks[number + 1] if number + 1 < len(marks) else len(lines)
        z, _height = splice._layer_values(lines, mark)
        index = mark
        while index < layer_end:
            match = _START.match(lines[index])
            if match:
                label = match.group(1)
                stop = next((i for i in range(index + 1, len(lines)) if lines[i].startswith(_STOP.format(label))), None)
                if stop is None:
                    raise splice.NotPlaceholder("an object has no closing marker")
                first = index + 2 if lines[index + 1].startswith("M624") else index + 1
                last = min(stop, layer_end)
                extent = _extent(lines, first, last)
                if extent is not None and label in names:
                    found.append(Segment(first, last, names[label], z, *extent))
                index = last
            index += 1
    return found


def _retraction_debts(lines: list) -> list:
    """How far the filament is retracted before each line, in a file with relative extrusion."""
    pos = high = 0.0
    debts = []
    for line in lines:
        debts.append(high - pos)
        code = line.split(";", 1)[0].strip()
        if code[:2] in ("G0", "G1", "G2", "G3"):
            match = re.search(r"\bE(-?[0-9.]+)", code)
            if match:
                pos += float(match.group(1))
                high = max(high, pos)
    return debts


class _OneLayer:
    """An art seen as one of its layers, so each relief layer goes into its own sliced layer."""

    def __init__(self, art, index: int, count: int):
        self._art, self._index, self._count = art, index, count

    def __getattr__(self, attribute):
        return getattr(self._art, attribute)

    def drawn_layers(self, _count: int) -> list:
        return [self._art.drawn_layers(self._count)[self._index]]


def _check_size(segment: Segment, params: art_module.Params) -> None:
    outline = params.outline
    expected = (outline.width - 2 * params.margin, outline.height - 2 * params.margin)
    if any(abs(got - want) > SIZE_TOLERANCE + 2 * params.margin for got, want in zip(segment.size, expected)):
        raise splice.NotPlaceholder(f"{segment.name} is not the size of its draft; add the sampler again")


def process(text: str, data: dict, get_config) -> tuple:
    """(new text, number of drafts filled). Raises ArtError, ValueError or NotPlaceholder."""
    lines = text.split("\n")
    if not any(line.split(";", 1)[0].strip() == "M83" for line in lines):
        raise art_module.ArtError("The sampler needs relative extrusion, as Bambu Lab printers use.")
    base = art_module.Params.from_dict(data["params"])
    raw = data.get("image")
    image = GrayImage.from_base64(raw["width"], raw["height"], raw["data"]) if raw else None
    found = segments(lines)
    by_draft = {}
    for segment in found:
        if segment.name.startswith(NAME_PREFIX):
            by_draft.setdefault(segment.name, []).append(segment)
    if not by_draft:
        raise splice.NotPlaceholder("no sampler drafts on this plate")
    machine = art_module.machine_from_config(get_config, base.art_filament - 1)
    machine = replace(machine, relative_e=True)
    debts = _retraction_debts(lines)
    replacements = []
    routes = data.get("routes") or {}
    drafts = [(layout, index) for layout in LAYOUTS.values() for index in range(len(layout.drafts))]
    for layout, index in drafts:
        draft = name(index, layout)
        parts = by_draft.get(draft)
        if not parts:
            continue
        params = draft_params(base, index, layout)
        art_layers = parts[-params.art_layers:]
        if len(parts) <= params.art_layers:
            raise splice.NotPlaceholder(f"{draft} has no base under its line")
        _check_size(art_layers[0], params)
        layer_height = art_layers[0].layer_z - parts[-params.art_layers - 1].layer_z
        route = [tuple(point) for point in routes[draft]] if draft in routes else None
        art = art_module.build(params, None if params.mode == "calibration" else image, machine, layer_height, route)
        for layer, segment in enumerate(art_layers):
            view = _OneLayer(art, layer, params.art_layers) if params.art_layers > 1 else art
            block = gcode.emit(view, *segment.center, segment.layer_z, True, debt_before=max(0.0, debts[segment.first]))
            settle = machine.retract_length - max(0.0, debts[segment.last])
            if abs(settle) > 1e-6:
                block.append(f"G1 E{settle:.5f} F{machine.deretract_speed * 60:.0f}")
            block.append(f"G1 Z{segment.layer_z:.3f} F{gcode.Z_FEED}")
            replacements.append((segment.first, segment.last, block))
    for first, last, block in sorted(replacements, reverse=True):
        lines[first:last] = block
    return "\n".join(lines), len(by_draft)


def plate_positions(center: tuple, bed: tuple | None = None, tower: Tower | None = None, layout: Layout = FLOW, excluded: list = ()) -> list:
    """Draft centers on the plate, clear of the prime tower and the printer's excluded areas.

    The free cell goes under the tower, or stays at the back left without one; the grid moves within the bed
    when that is not enough. With no bed, or no clear place, the grid sits around `center`."""
    if bed is not None:
        obstacles = [_grow(box, EXCLUDED_CLEARANCE) for box in excluded]
        tower_middle = None
        if tower is not None:
            box = tower_box(tower, bed)
            obstacles.append(box)
            tower_middle = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        for cell, grid_center in _candidates(layout, bed, center, tower_middle):
            positions = [(grid_center[0] + dx, grid_center[1] + dy) for dx, dy in offsets(cell, layout)]
            if all(_clear_of(box, positions, layout.reach) for box in obstacles):
                return positions
    return [(center[0] + dx, center[1] + dy) for dx, dy in offsets(layout=layout)]


def outlines(base: art_module.Params, layout: Layout = FLOW) -> list:
    return [params.outline.outline() for params in all_params(base, layout)]


def heights(base: art_module.Params, layer_height: float, first_layer: float) -> list:
    """(base top, total height) per draft."""
    base_top = first_layer + (base.base_layers - 1) * layer_height
    return [(base_top, base_top + params.art_layers * layer_height) for params in all_params(base)]

