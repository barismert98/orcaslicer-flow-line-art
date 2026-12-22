"""Adaptive Hilbert curve: cells split deeper where the picture is dark, and one line visits each cell once."""
from __future__ import annotations

import math

from . import canvas, stipple, tour
from .art import ArtError, Line, Machine, Params
from .image import GrayImage

LARGEST_CELL = 8.0  # in closest spacings, so white parts still carry a sparse line
FAINTEST = 1e-3  # darkness treated as none, so a white cell never asks for an endless split
STOP_EVERY = 4096  # cells between checks for a newer request
MAX_POINTS = 120000  # cells are cheap to visit; this only bounds the G-code and the saved job


def _summed(dark: list, grid: int) -> list:
    """Summed-area table of darkness, outside the shape counting as none."""
    width = grid + 1
    table = [0.0] * (width * width)
    for row in range(grid):
        running = 0.0
        for column in range(grid):
            value = dark[row * grid + column]
            running += 0.0 if value == stipple.OUTSIDE else value
            table[(row + 1) * width + column + 1] = table[row * width + column + 1] + running
    return table


def _mean(table: list, grid: int, side: float, box: tuple) -> float:
    x0, y0, x1, y1 = (min(grid, max(0, round(value / side * grid))) for value in box)
    # A cell thinner than a pixel at the far edge rounds to the edge itself; read the last pixel instead.
    x0, y0 = min(x0, grid - 1), min(y0, grid - 1)
    x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
    width = grid + 1
    total = table[y1 * width + x1] - table[y0 * width + x1] - table[y1 * width + x0] + table[y0 * width + x0]
    return total / ((x1 - x0) * (y1 - y0))


def _centers(table: list, grid: int, side: float, root: tuple, closest: float, stop: stipple.Stop) -> list:
    """Cell centers in Hilbert order. A cell is a corner and two edge vectors, so each split keeps the order.

    Consecutive cells always share part of an edge, whatever their depths, so the line between their
    centers stays inside the two cells and never meets another part of the curve.
    """
    centers = []

    def visit(x0, y0, xi, xj, yi, yj):
        xs, ys = (x0, x0 + xi, x0 + yi, x0 + xi + yi), (y0, y0 + xj, y0 + yj, y0 + xj + yj)
        short, long_side = sorted((math.hypot(xi, xj), math.hypot(yi, yj)))
        darkness = _mean(table, grid, side, (min(xs), min(ys), max(xs), max(ys)))
        wanted = closest / max(darkness, FAINTEST)  # ink goes with 1 / cell size, as it does with point spacing
        if short / 2 >= closest and (long_side > LARGEST_CELL * closest or math.sqrt(short * long_side) > wanted):
            visit(x0, y0, yi / 2, yj / 2, xi / 2, xj / 2)
            visit(x0 + xi / 2, y0 + xj / 2, xi / 2, xj / 2, yi / 2, yj / 2)
            visit(x0 + xi / 2 + yi / 2, y0 + xj / 2 + yj / 2, xi / 2, xj / 2, yi / 2, yj / 2)
            visit(x0 + xi / 2 + yi, y0 + xj / 2 + yj, -yi / 2, -yj / 2, -xi / 2, -xj / 2)
            return
        centers.append((x0 + (xi + yi) / 2, y0 + (xj + yj) / 2))
        if len(centers) % STOP_EVERY == 0:
            stop()
        if len(centers) > MAX_POINTS:
            raise ArtError(f"This picture needs more than {MAX_POINTS} cells. Use a smaller size or a larger detail spacing.")

    visit(*root)
    return centers


def generate(params: Params, image: GrayImage | None, _machine: Machine, stop: stipple.Stop = stipple.never) -> Line:
    if image is None:
        raise ArtError("Pick an image first.")
    dark, grid = canvas.darkness_grid(image, params)
    half = canvas.half_side(params)
    reach_x, reach_y = canvas.reach(params)
    # the curve covers the art's own bounding box, so a rectangle has no cells to drop
    root = (half - reach_x, half - reach_y, 2 * reach_x, 0.0, 0.0, 2 * reach_y)
    centers = _centers(_summed(dark, grid), grid, 2 * half, root, canvas.closest(params), stop)
    points = tour.clean(canvas.keep_inside(centers, half, params), params.line_width, stop)
    if len(points) < 2:
        raise ArtError("The shape is too small for the curve at this detail spacing.")
    return canvas.to_line(points, half, params)
