"""Frequency waves: rows of one line that wave faster where the picture is dark."""
from __future__ import annotations

import math

from . import canvas, shapes, stipple, tour
from .art import ArtError, Line, Machine, Params
from .image import GrayImage

ROW_PITCH = 3.0  # row to row, in closest spacings: one spacing stays free between neighboring rows' crests
SHORTEST_WAVE = 4.0  # wavelength at full darkness, in closest spacings, so a wave's two sides stay apart
LIGHTEST = 0.08  # darkness below this waves no slower, so white parts still carry a gentle wave
FULL_SWING = 0.5  # darkness from which a wave swings its full height; lighter waves flatten, which reads as lighter
SAMPLES_PER_WAVE = 8
MAX_POINTS = 80000


def _row_room(planes: list, y: float, amplitude: float, inset: float) -> tuple | None:
    """The x range where the whole wave height fits; the outline is convex, so its ends decide."""
    rooms = [shapes.span(planes, y + offset, inset) for offset in (-amplitude, 0.0, amplitude)]
    if any(room is None for room in rooms):
        return None
    low, high = max(room[0] for room in rooms), min(room[1] for room in rooms)
    return (low, high) if low < high else None


def _row(dark: list, grid: int, half: float, y: float, room: tuple, closest: float, amplitude: float) -> list:
    """One row in grid coordinates, left to right, starting on its center line."""
    low, high = room
    x, phase = low, 0.0
    row_y = half - y
    points = [(half + x, row_y)]
    while x < high:
        darkness = max(canvas.darkness_at(dark, grid, 2 * half, half + x, row_y), LIGHTEST)
        wavelength = SHORTEST_WAVE * closest / darkness
        step = min(closest, wavelength / SAMPLES_PER_WAVE, high - x)
        x += step
        phase += 2 * math.pi * step / wavelength
        swing = amplitude * min(1.0, darkness / FULL_SWING)
        points.append((half + x, row_y - swing * math.sin(phase)))
    return points


def generate(params: Params, image: GrayImage | None, _machine: Machine, stop: stipple.Stop = stipple.never) -> Line:
    """Rows from the top, every other one run backwards, so they join into one line."""
    if image is None:
        raise ArtError("Pick an image first.")
    dark, grid = canvas.darkness_grid(image, params)
    half = canvas.half_side(params)
    closest = canvas.closest(params)
    pitch = ROW_PITCH * closest
    amplitude = (pitch - closest) / 2
    count = int(2 * (canvas.reach(params)[1] - amplitude) // pitch) + 1
    top = (count - 1) * pitch / 2
    planes = shapes.half_planes(params.outline)
    points, rows = [], 0
    for index in range(count):
        stop()
        y = top - index * pitch
        room = _row_room(planes, y, amplitude, params.inset)
        if room is None:
            continue
        row = _row(dark, grid, half, y, room, closest, amplitude)
        points.extend(row[::-1] if rows % 2 else row)
        rows += 1
        if len(points) > MAX_POINTS:
            raise ArtError("These waves need too many points. Use a smaller size or a larger detail spacing.")
    points = tour.clean(canvas.keep_inside(points, half, params), params.line_width, stop)
    if len(points) < 2:
        raise ArtError("The shape is too small for waves at this detail spacing.")
    return canvas.to_line(points, half, params)
