"""Waves, the spiral that follows any shape, and the row direction."""
import math
from dataclasses import replace

import pytest

from core import art as A, shape
from core.image import GrayImage

MACHINE = A.Machine(max_volumetric=15.0, relative_e=True)
SIZES = {"square": (60.0, 60.0), "circle": (60.0, 60.0), "rectangle": (80.0, 50.0), "oval": (80.0, 50.0), "hexagon": (60.0, 60.0)}
GRAY_SIDE = 64


def flat(level):
    return GrayImage(GRAY_SIDE, GRAY_SIDE, bytes([level]) * (GRAY_SIDE * GRAY_SIDE))


def dark_left():
    """Black on the left half, white on the right."""
    return GrayImage(GRAY_SIDE, GRAY_SIDE, bytes(0 if x < GRAY_SIDE // 2 else 255 for y in range(GRAY_SIDE) for x in range(GRAY_SIDE)))


def job(mode, name, size=None, **extra):
    width, height = size or SIZES[name]
    return A.Params(mode=mode, shape=name, width=width, height=height, diameter=max(width, height), ring=0.0, **extra)


def smallest_gap(points, skip):
    """Closest distance between two path points at least `skip` points apart along the path."""
    cell = 1.0
    grid = {}
    for index, (x, y) in enumerate(points):
        grid.setdefault((int(x // cell), int(y // cell)), []).append(index)
    best = math.inf
    for index, (x, y) in enumerate(points):
        cx, cy = int(x // cell), int(y // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other in grid.get((cx + dx, cy + dy), ()):
                    if other - index >= skip:
                        best = min(best, math.dist(points[index], points[other]))
    return best


def stays_inside(art):
    outline = art.params.outline
    return min(outline.inset(x, y) for x, y in art.points) >= art.params.edge - 0.05


@pytest.mark.parametrize("name", list(SIZES))
def test_waves_fit_every_shape(name):
    art = A.build(job("wave", name), flat(0), MACHINE, 0.2)
    assert stays_inside(art)


def test_waves_swing_only_where_the_picture_is_dark():
    art = A.build(job("wave", "square"), dark_left(), MACHINE, 0.2)

    def rise_per_run(keep):
        """Up-and-down travel per millimeter along the rows; the joins between rows are left out."""
        rows = [(a, b) for a, b in zip(art.points, art.points[1:]) if abs(b[0] - a[0]) > 1e-9 and keep(a[0]) and keep(b[0])]
        return sum(abs(b[1] - a[1]) for a, b in rows) / sum(abs(b[0] - a[0]) for a, b in rows)

    assert rise_per_run(lambda x: x < -5) > 0.15
    assert rise_per_run(lambda x: x > 5) < 0.01


def test_waves_never_touch_the_next_row():
    art = A.build(job("wave", "square", size=(30.0, 30.0)), flat(0), MACHINE, 0.2)
    assert smallest_gap(art.points, skip=40) > 0.8 * art.params.pitch


@pytest.mark.parametrize("name", ["oval", "hexagon"])
@pytest.mark.parametrize("mode", ["spiral", "relief"])
def test_the_spiral_follows_ovals_and_hexagons(mode, name):
    extra = {"art_layers": 3} if mode == "relief" else {}
    art = A.build(job(mode, name, **extra), flat(128), MACHINE, 0.2)
    assert stays_inside(art)
    insets = [art.params.outline.inset(x, y) for x, y in art.points]
    assert insets[0] > insets[-1]  # from the middle outward, like the other spirals
    assert max(math.dist(a, b) for a, b in zip(art.points, art.points[1:])) <= art.params.chord + 1e-6


@pytest.mark.parametrize("name", ["oval", "hexagon"])
def test_shape_spiral_turns_keep_one_pitch(name):
    params = job("spiral", name, size=(40.0, 30.0) if name == "oval" else (40.0, 40.0))
    art = A.build(params, flat(128), MACHINE, 0.2)
    assert smallest_gap(art.points, skip=60) == pytest.approx(params.pitch, rel=0.08)


def test_every_shape_takes_the_spiral_now():
    assert shape.SHAPES_BY_MODE["spiral"] == shape.NAMES
    assert shape.SHAPES_BY_MODE["relief"] == shape.NAMES
    assert shape.SHAPES_BY_MODE["wave"] == shape.NAMES


@pytest.mark.parametrize("mode", ["raster", "wave"])
@pytest.mark.parametrize("angle", [45.0, 90.0])
@pytest.mark.parametrize("name", list(SIZES))
def test_rows_can_run_diagonally_or_down(mode, angle, name):
    art = A.build(job(mode, name, row_angle=angle), flat(255), MACHINE, 0.2)  # white, so waves lie flat
    assert stays_inside(art)
    direction = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))
    along = [abs((b[0] - a[0]) * direction[0] + (b[1] - a[1]) * direction[1]) / math.dist(a, b) for a, b in zip(art.points, art.points[1:])]
    assert sum(share > 0.99 for share in along) > 0.8 * len(along)


def test_rows_across_stay_as_they_were():
    params = job("raster", "rectangle")
    assert A.build(params, flat(128), MACHINE, 0.2).points == A.build(replace(params, row_angle=0.0), flat(128), MACHINE, 0.2).points


def test_an_unknown_row_direction_is_refused():
    with pytest.raises(A.ArtError, match="Row direction"):
        A.build(job("raster", "square", row_angle=30.0), flat(128), MACHINE, 0.2)


def test_a_job_saved_without_a_row_direction_still_loads():
    data = job("raster", "square").to_dict()
    del data["row_angle"]
    assert A.Params.from_dict(data).row_angle == 0.0
