"""The sampler plate: numbered drafts on one plate, each filled by the slicing step."""
import re
import zipfile
import io
from pathlib import Path

import pytest

from core import art as A, gcode, pipeline, placeholder, sampler, splice
from core.image import GrayImage

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "sampler_x1c_relative.gcode"
BASE = A.Params(nozzle=0.4, layer_height=0.2, base_layers=4, base_filament=1, art_filament=2, auto_tone=True, contrast=1.2)
FILLED = {"FLA 01 Spiral circle": 1, "FLA 10 Zigzag hexagon": 1, "FLA 16 Relief circle, 3 layers": 3}


def noise(size=64):
    state, data = 12345, bytearray()
    for _ in range(size * size):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        data.append(state >> 23 & 0xFF)
    return GrayImage(size, size, bytes(data))


def config_of(text):
    values = {}
    for line in text.splitlines():
        match = re.match(r"^; ([a-z_0-9]+) = (.*)$", line)
        if match:
            values.setdefault(match.group(1), match.group(2))
    return values


def sampler_job():
    return sampler.job(BASE, noise(), pipeline.JOB_FORMAT_VERSION)


def test_every_draft_builds_with_the_tab_defaults():
    for index in range(len(sampler.DRAFTS)):
        params = sampler.draft_params(BASE, index)
        A.build(params, None if params.mode == "calibration" else noise(), A.Machine(), 0.2)


def test_names_are_numbered_and_the_back_left_cell_stays_free():
    names = [sampler.name(i) for i in range(len(sampler.DRAFTS))]
    assert names[0] == "FLA 01 Spiral circle" and len(set(names)) == len(names)
    offsets = sampler.offsets()
    assert len(set(offsets)) == len(offsets) == len(sampler.DRAFTS)
    back_left = (-(sampler.COLUMNS - 1) / 2 * sampler.SPACING, (sampler.ROWS - 1) / 2 * sampler.SPACING)
    assert back_left not in offsets


def test_the_sampler_fits_an_x1_plate_but_not_a_small_one():
    sampler.check_fits(A.Machine(bed=(0.0, 0.0, 256.0, 256.0)))
    with pytest.raises(A.ArtError, match="plate"):
        sampler.check_fits(A.Machine(bed=(0.0, 0.0, 180.0, 180.0)))


def test_the_slicing_step_fills_each_draft_in_its_own_layers():
    text = FIXTURE.read_text(encoding="utf-8")
    outcome = pipeline.process(text, sampler_job(), config_of(text).get)
    assert outcome.changed and "3 sampler drafts" in outcome.message
    out = outcome.text.split("\n")
    assert out.count(gcode.START_MARK) == sum(FILLED.values()) == out.count(gcode.END_MARK)
    assert sum(1 for line in out if line.startswith(splice._LAYER_MARKS)) == sum(1 for line in text.split("\n") if line.startswith(splice._LAYER_MARKS))


def test_each_line_stays_on_its_own_base():
    text = FIXTURE.read_text(encoding="utf-8")
    before = {s.name: s for s in sampler.segments(text.split("\n"))}
    out = pipeline.process(text, sampler_job(), config_of(text).get).text.split("\n")
    blocks, inside = [], None
    for line in out:
        if line == gcode.START_MARK:
            inside = []
        elif line == gcode.END_MARK:
            blocks.append(inside)
            inside = None
        elif inside is not None:
            inside.append(line)
    for block in blocks:
        points = [(float(x), float(y)) for x, y in re.findall(r"^G1 X([-\d.]+) Y([-\d.]+) E", "\n".join(block), re.M)]
        middle = (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
        segment = min(before.values(), key=lambda s: (s.center[0] - middle[0]) ** 2 + (s.center[1] - middle[1]) ** 2)
        assert all(abs(x - segment.center[0]) <= segment.size[0] / 2 + 0.01 and abs(y - segment.center[1]) <= segment.size[1] / 2 + 0.01 for x, y in points)


def test_a_printer_with_absolute_extrusion_is_refused():
    text = re.sub(r"\bM83\b", "M82", FIXTURE.read_text(encoding="utf-8"))
    with pytest.raises(A.ArtError, match="relative extrusion"):
        pipeline.process(text, sampler_job(), config_of(text).get)


def test_a_plate_without_drafts_is_left_alone():
    text = FIXTURE.read_text(encoding="utf-8").replace("FLA ", "XYZ ")
    outcome = pipeline.process(text, sampler_job(), config_of(text).get)
    assert not outcome.changed and outcome.text == text


def test_the_base_file_names_every_draft():
    objects = [placeholder.TwoPartObject(sampler.name(i), sampler.draft_params(BASE, i).outline.outline(), 0.8, 1.0, (128.0, 128.0)) for i in range(3)]
    archive = zipfile.ZipFile(io.BytesIO(placeholder.objects_3mf(objects, 1, 2, "2.5.1")))
    settings = archive.read("Metadata/model_settings.config").decode()
    assert all(f'value="{sampler.name(i)}"' in settings for i in range(3))


X1_BED = (0.0, 0.0, 256.0, 256.0)
BAMBU_TOWER = sampler.Tower(x=165.0, y=250.0, width=35.0)  # X1C 0.20mm Standard on OrcaSlicer 2.5.2


def draft_boxes(positions):
    half = max(sampler.SQUARE[0], sampler.WIDE[0], sampler.HEX[0]) / 2
    return [(x - half, y - half, x + half, y + half) for x, y in positions]


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def test_no_draft_sits_under_the_prime_tower():
    tower = sampler.tower_box(BAMBU_TOWER, X1_BED)
    positions = sampler.plate_positions((128.0, 128.0), X1_BED, BAMBU_TOWER)
    assert not any(overlaps(box, tower) for box in draft_boxes(positions))
    assert all(0 <= b[0] and 0 <= b[1] and b[2] <= 256 and b[3] <= 256 for b in draft_boxes(positions))


@pytest.mark.parametrize("tower", [sampler.Tower(15.0, 220.0, 35.0), sampler.Tower(200.0, 10.0, 35.0), sampler.Tower(110.0, 120.0, 35.0)])
def test_the_free_cell_follows_the_tower(tower):
    box = sampler.tower_box(tower, X1_BED)
    positions = sampler.plate_positions((128.0, 128.0), X1_BED, tower)
    assert len(positions) == len(sampler.DRAFTS)
    assert not any(overlaps(b, box) for b in draft_boxes(positions))


def test_without_a_tower_the_back_left_cell_stays_free():
    assert sampler.plate_positions((128.0, 128.0), X1_BED, None) == [(128.0 + dx, 128.0 + dy) for dx, dy in sampler.offsets()]


def test_tower_reads_the_preset_values():
    values = {"wipe_tower_x": "165", "wipe_tower_y": "250", "prime_tower_width": "35"}
    assert sampler.tower_from_config(values.get) == BAMBU_TOWER
    assert sampler.tower_from_config({"wipe_tower_x": "165"}.get) is None
    assert sampler.tower_from_config({"wipe_tower_x": "[165.5, 20]", "wipe_tower_y": "250", "prime_tower_width": "35"}.get).x == 165.5


ONE = sampler.ONE_WIDTH


def test_the_one_width_plate_has_its_own_numbered_drafts():
    names = [sampler.name(i, ONE) for i in range(len(ONE.drafts))]
    flow_names = {sampler.name(i) for i in range(len(sampler.DRAFTS))}
    assert names[0].startswith("FLA 25 ") and len(set(names)) == len(names) and not flow_names & set(names)
    assert {sampler.draft_params(BASE, i, ONE).mode for i in range(len(ONE.drafts))} == {"tsp", "frequency", "adaptive"}


def test_every_one_width_draft_is_big_enough_and_builds():
    for index in range(len(ONE.drafts)):
        params = sampler.draft_params(BASE, index, ONE)
        art = A.build(params, noise(), A.Machine(), 0.2)
        assert set(art.widths) == {params.line_width}


def test_the_one_width_plate_fits_an_x1_and_keeps_clear_of_the_tower():
    sampler.check_fits(A.Machine(bed=X1_BED), ONE)
    tower = sampler.tower_box(BAMBU_TOWER, X1_BED)
    positions = sampler.plate_positions((128.0, 128.0), X1_BED, BAMBU_TOWER, ONE)
    assert len(positions) == len(ONE.drafts)
    reach = ONE.reach
    boxes = [(x - reach, y - reach, x + reach, y + reach) for x, y in positions]
    assert not any(overlaps(box, tower) for box in boxes)
    assert all(0 <= b[0] and 0 <= b[1] and b[2] <= 256 and b[3] <= 256 for b in boxes)


def test_the_one_width_job_keeps_each_drafts_route():
    routes = {sampler.name(0, ONE): [(0.0, 0.0), (1.0, 1.0)]}
    data = sampler.job(BASE, noise(), pipeline.JOB_FORMAT_VERSION, ONE, routes)
    assert data["layout"] == "one_width" and data["routes"][sampler.name(0, ONE)] == [[0.0, 0.0], [1.0, 1.0]]
    assert sampler.job(BASE, noise(), pipeline.JOB_FORMAT_VERSION)["layout"] == "flow"


X1_EXCLUDED = "0x0,18x0,18x28,0x28"  # the X1C's front-left corner, from its printer preset


@pytest.mark.parametrize("layout", [sampler.FLOW, sampler.ONE_WIDTH])
@pytest.mark.parametrize("tower", [BAMBU_TOWER, None])
def test_no_draft_comes_near_the_printers_excluded_area(layout, tower):
    excluded = sampler.excluded_boxes({"bed_exclude_area": X1_EXCLUDED}.get)
    assert excluded == [(0.0, 0.0, 18.0, 28.0)]
    positions = sampler.plate_positions((128.0, 128.0), X1_BED, tower, layout, excluded)
    margin = sampler.EXCLUDED_CLEARANCE
    near = [(box[0] - margin, box[1] - margin, box[2] + margin, box[3] + margin) for box in excluded]
    reach = layout.reach
    boxes = [(x - reach, y - reach, x + reach, y + reach) for x, y in positions]
    assert len(positions) == len(layout.drafts)
    assert not any(overlaps(b, n) for b in boxes for n in near)
    if tower:
        assert not any(overlaps(b, sampler.tower_box(tower, X1_BED)) for b in boxes)
