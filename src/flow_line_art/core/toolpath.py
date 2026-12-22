"""Toolpaths about the origin, in millimeters. Each is one unbroken polyline."""
from __future__ import annotations

import math

Point = tuple[float, float]
SHAPE_SPIRAL_FIRST_STEP = 0.01  # radians; the step then adapts to the chord length
SHAPE_SPIRAL_SMALLEST_STEP = 1e-6


def spiral(radius: float, pitch: float, chord: float) -> list[Point]:
    """Archimedean spiral from the center outward, with near-constant chord length."""
    if radius <= pitch:
        raise ValueError("the spiral needs a radius larger than its pitch")
    a = pitch / (2 * math.pi)
    theta = 2 * math.pi  # starts one pitch from the center, where the curve is printable
    points = [(a * theta * math.cos(theta), a * theta * math.sin(theta))]
    while True:
        r = a * theta
        step = chord / math.hypot(r, a)
        for _ in range(3):  # correct the first-order step to the true chord
            nr = a * (theta + step)
            length = math.sqrt(r * r + nr * nr - 2 * r * nr * math.cos(step))
            step *= chord / length
        theta += step
        r = a * theta
        if r > radius:
            return points
        points.append((r * math.cos(theta), r * math.sin(theta)))


def _subdivide(start: Point, end: Point, chord: float) -> list[Point]:
    """Points after `start` up to and including `end`, at most `chord` apart."""
    length = math.dist(start, end)
    count = max(1, math.ceil(length / chord - 1e-9))
    return [
        (start[0] + (end[0] - start[0]) * i / count, start[1] + (end[1] - start[1]) * i / count)
        for i in range(1, count + 1)
    ]


def hilbert_order(half: float, pitch: float) -> int:
    """Finest curve whose line spacing inside +/-half is not below `pitch`; 0 if none fits."""
    order = 0
    while 2 * half / (2 ** (order + 1) - 1) >= pitch * (1 - 1e-9):
        order += 1
    return order


def _hilbert_cell(order: int, index: int) -> tuple[int, int]:
    x = y = 0
    rest = index
    for level in range(order):
        size = 1 << level
        rx = 1 & (rest // 2)
        ry = 1 & (rest ^ rx)
        if ry == 0:
            if rx == 1:
                x, y = size - 1 - x, size - 1 - y
            x, y = y, x
        x += size * rx
        y += size * ry
        rest //= 4
    return x, y


def hilbert(half: float, pitch: float, chord: float) -> list[Point]:
    """Hilbert curve filling the square +/-half, its spacing snapped to fit that square."""
    order = hilbert_order(half, pitch)
    if order < 2:
        raise ValueError("The square is too small for a Hilbert curve at this pitch.")
    cells = 1 << order
    step = 2 * half / (cells - 1)
    corners = [_hilbert_cell(order, index) for index in range(cells * cells)]
    points = [(-half + corners[0][0] * step, -half + corners[0][1] * step)]
    for x, y in corners[1:]:
        points.extend(_subdivide(points[-1], (-half + x * step, -half + y * step), chord))
    return points


def serpentine(half_height: float, pitch: float, chord: float, span_at) -> list[Point]:
    """Rows inside a convex shape, joined at their ends into one polyline.

    `span_at(y)` gives a row's (left, right) ends, or None where the shape has no room.
    """
    rows = int(2 * half_height / pitch)
    first = (rows * pitch) / 2
    points: list[Point] = []
    for index in range(rows + 1):
        y = first - index * pitch
        span = span_at(y)
        if span is None or (span[1] - span[0]) / 2 < chord:
            continue
        ends = ((span[0], y), (span[1], y)) if len(points) == 0 or index % 2 == 0 else ((span[1], y), (span[0], y))
        if points:
            points.extend(_subdivide(points[-1], ends[0], chord))
        else:
            points.append(ends[0])
        points.extend(_subdivide(ends[0], ends[1], chord))
    return points


def raster(radius: float, pitch: float, chord: float) -> list[Point]:
    """Serpentine lines clipped to a circle."""
    if radius <= pitch:
        raise ValueError("the raster needs a radius larger than its pitch")

    def span_at(y: float) -> tuple[float, float]:
        half = math.sqrt(max(radius * radius - y * y, 0.0))
        return (-half, half)

    return serpentine(radius, pitch, chord, span_at)


def shape_spiral(reach, outer_inset: float, inner_inset: float, pitch: float, chord: float) -> list[Point]:
    """One line from the middle outward, each turn one pitch further from the outline than the last.

    `reach(direction, inset)` gives the distance from the middle to the point `inset` inside the
    outline along `direction`. The turns are level lines of that inside distance, so they keep one
    pitch apart in any convex shape, not only in a circle or a rectangle.
    """
    def point(theta: float) -> Point:
        r = reach(theta, outer_inset + pitch * theta / (2 * math.pi))
        return (r * math.cos(theta), r * math.sin(theta))

    end = 2 * math.pi * (inner_inset - outer_inset - pitch / 2) / pitch
    if end <= 2 * math.pi:
        raise ValueError("The shape is too small for a spiral at this pitch.")
    theta, step = 0.0, SHAPE_SPIRAL_FIRST_STEP
    points = [point(theta)]
    while theta < end:
        step = min(step, end - theta)
        candidate = point(theta + step)
        if math.dist(points[-1], candidate) > chord and step > SHAPE_SPIRAL_SMALLEST_STEP:
            step /= 2
            continue
        theta += step
        points.append(candidate)
        if math.dist(points[-2], candidate) < chord / 2:
            step *= 1.5
    return points[::-1]


def rectangular_spiral(half_width: float, half_height: float, pitch: float, chord: float) -> list[Point]:
    """One line winding at an even pitch from the middle of a rectangle out to its edge."""
    x0, y0, x1, y1 = -half_width, -half_height, half_width, half_height
    corners = [(x0, y0)]
    while x1 - x0 >= pitch and y1 - y0 >= pitch:
        corners += [(x1, y0), (x1, y1), (x0, y1)]
        y0 += pitch
        corners.append((x0, y0))
        x0, x1, y1 = x0 + pitch, x1 - pitch, y1 - pitch
    points = [corners[0]]
    for start, end in zip(corners, corners[1:]):
        points.extend(_subdivide(start, end, chord))
    return points[::-1]
