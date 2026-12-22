"""The picture as a darkness grid over the square around the shape, shared by every style.

Grid coordinates run 0..side on both axes, x to the right and y down, top row first. Styles work there
and hand their points to `to_line`, which centers them on the origin with y up.
"""
from __future__ import annotations

from . import shapes, stipple
from .art import Line, Params
from .image import GrayImage, tone


def reach(params: Params) -> tuple:
    """How far the line's center can go from the middle, along X and along Y."""
    width, height = shapes.extents(params.outline)
    return width / 2 - params.inset, height / 2 - params.inset


def half_side(params: Params) -> float:
    return max(reach(params))


def closest(params: Params) -> float:
    """The closest two strands may come, center to center."""
    return params.spacing * params.line_width


def darkness_grid(image: GrayImage, params: Params) -> tuple:
    """How much line each pixel wants, 0..1 or `stipple.OUTSIDE`, and the grid side in pixels."""
    width, height = shapes.extents(params.outline)
    picture = image.center_crop(width / height)
    levels = [tone(v / 255.0, params.contrast, params.gamma) for v in range(256)]
    table = levels if params.invert else [1.0 - v for v in levels]
    grid = max(picture.width, picture.height)
    reach_x, reach_y = reach(params)
    half = max(reach_x, reach_y)
    planes = shapes.half_planes(params.outline)
    cell = 2 * half / grid
    across = [-half + (column + 0.5) * cell for column in range(grid)]
    dark = []
    for row in range(grid):
        y = half - (row + 0.5) * cell
        room = shapes.span(planes, y, params.inset)
        picture_row = min(picture.height - 1, max(0, int((reach_y - y) / (2 * reach_y) * picture.height)))
        for x in across:
            if room is None or not room[0] <= x <= room[1]:
                dark.append(stipple.OUTSIDE)
            else:
                column = min(picture.width - 1, max(0, int((x + reach_x) / (2 * reach_x) * picture.width)))
                dark.append(table[picture.data[picture_row * picture.width + column]])
    return dark, grid


def darkness_at(dark: list, grid: int, side: float, x: float, y: float) -> float:
    """The darkness under a point in grid coordinates; outside the shape counts as white."""
    value = dark[min(grid - 1, max(0, int(y / side * grid))) * grid + min(grid - 1, max(0, int(x / side * grid)))]
    return 0.0 if value == stipple.OUTSIDE else value


def keep_inside(points: list, half: float, params: Params) -> list:
    """Drops points past the true outline: grids and pixels only approximate it."""
    planes = shapes.half_planes(params.outline)
    kept = []
    for x, y in points:
        room = shapes.span(planes, half - y, params.inset)
        if room is not None and room[0] <= x - half <= room[1]:
            kept.append((x, y))
    return kept


def to_line(points: list, half: float, params: Params) -> Line:
    return Line([(x - half, half - y) for x, y in points], [params.line_width] * (len(points) - 1))
