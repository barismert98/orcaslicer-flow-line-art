"""The constant-width styles brought over from Line Art Studio: TSP line, frequency waves, adaptive Hilbert."""
import math
from dataclasses import replace

import pytest

from core import art as A, constant_styles, gcode, pipeline, shape as shape_module
from core.constant import stipple, tour
from core.image import GrayImage

MACHINE = A.Machine(max_volumetric=15.0)
SIDE = 60.0
LAYER = 0.2


def gradient(size=64):
    """Dark on the left, light on the right."""
    return GrayImage(size, size, bytes(int(255 * x / (size - 1)) for _ in range(size) for x in range(size)))


def flat(value, size=16):
    return GrayImage(size, size, bytes([value]) * (size * size))


def params(mode="tsp", **changes):
    return replace(A.Params(mode=mode, shape="square", width=SIDE, height=SIDE, auto_tone=False, contrast=1.25), **changes)


def test_the_three_styles_are_modes_with_every_shape():
    for mode in constant_styles.MODES:
        assert mode in A.MODES
        assert set(shape_module.SHAPES_BY_MODE[mode]) == set(shape_module.NAMES)


@pytest.mark.parametrize("mode", constant_styles.MODES)
def test_each_style_draws_one_line_of_one_width_inside_the_shape(mode):
    art = A.build(params(mode), gradient(), MACHINE, LAYER)
    assert len(art.points) > 100 and len(art.widths) == len(art.points) - 1
    assert set(art.widths) == {art.params.line_width}
    half = SIDE / 2
    assert all(abs(x) <= half and abs(y) <= half for x, y in art.points)


def test_the_tsp_line_never_crosses_itself_and_keeps_a_line_width_apart():
    points = A.build(params("tsp"), gradient(), MACHINE, LAYER).points
    assert tour.crossings(list(points)) == []
    assert tour.crowded(list(points), A.Params().line_width) == set()


def test_the_dark_side_gets_more_line():
    points = A.build(params("tsp"), gradient(), MACHINE, LAYER).points
    left = sum(1 for x, _ in points if x < 0)
    assert left > 2 * (len(points) - left)


def test_a_saved_route_is_used_as_it_is():
    route = constant_styles.route(params("tsp"), gradient(), MACHINE)
    art = A.build(params("tsp"), None, MACHINE, LAYER, route=route)
    assert [tuple(p) for p in art.points] == [tuple(p) for p in route]


def test_the_same_settings_give_the_same_key_and_line():
    first = constant_styles.route(params("frequency"), gradient(), MACHINE)
    assert constant_styles.route(params("frequency"), gradient(), MACHINE) == first
    key = constant_styles.route_key(params("tsp"), gradient())
    assert key == constant_styles.route_key(params("tsp", speed=20.0, base_layers=6), gradient())
    assert key != constant_styles.route_key(params("tsp", spacing=2.0), gradient())


def test_speed_keeps_flow_within_the_volumetric_limit():
    art = A.build(params("tsp", speed=500.0), gradient(), A.Machine(max_volumetric=4.0), LAYER)
    assert art.speed * art.params.line_width * LAYER <= 4.0 + 1e-9


@pytest.mark.parametrize(("change", "message"), [
    ({"width": 40.0, "height": 40.0}, "at least 60"),
    ({"line_width": 0.8}, "Line width"),
    ({"spacing": 5.0}, "spacing"),
])
def test_bad_settings_are_refused(change, message):
    with pytest.raises(A.ArtError, match=message):
        A.build(params("tsp", **change), gradient(), MACHINE, LAYER)


def test_a_white_picture_is_refused():
    with pytest.raises(A.ArtError, match="too light"):
        A.build(params("tsp"), flat(255), MACHINE, LAYER)


def test_cancel_stops_the_work():
    def stop():
        raise stipple.Canceled()

    with pytest.raises(stipple.Canceled):
        constant_styles.route(params("tsp"), gradient(), MACHINE, stop)


def test_the_job_keeps_the_route_so_slicing_does_not_redo_it():
    route = constant_styles.route(params("adaptive"), gradient(), MACHINE)
    job = pipeline.job_to_dict(params("adaptive"), gradient(), route)
    assert job["route"] == [list(p) for p in route]
    assert pipeline.route_from_dict(job) == [tuple(p) for p in route]


def test_variable_width_jobs_keep_no_route():
    job = pipeline.job_to_dict(params("spiral", shape="circle"), gradient())
    assert job.get("route") is None and pipeline.route_from_dict(job) is None


def test_the_line_prints_as_one_block():
    art = A.build(params("tsp"), gradient(), MACHINE, LAYER)
    block = gcode.emit(art, 128.0, 128.0, 1.0, True, debt_before=0.0, e_after=None, pause=False, upper_layers=[])
    assert block[0] == gcode.START_MARK and block[-1] == gcode.END_MARK
    lengths = sum(math.dist(a, b) for a, b in zip(art.points, art.points[1:]))
    assert lengths > SIDE


@pytest.mark.parametrize("shape", shape_module.NAMES)
def test_the_line_stays_inside_flows_own_outline_of_every_shape(shape):
    """The engine draws its own outline; it must match the base Flow Line Art puts on the plate."""
    wide = shape in shape_module.TWO_SIZES
    side = 70.0  # a 60 mm hexagon is only 52 mm from flat side to flat side, below the 60 mm minimum
    art = A.build(params("adaptive", shape=shape, width=90.0 if wide else side, height=side), gradient(), MACHINE, LAYER)
    outline = art.params.outline
    assert min(outline.inset(x, y) for x, y in art.points) >= art.params.line_width / 2 - 1e-6
