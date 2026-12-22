"""Automatic tone measures the subject, not a plain ground around it (finding 2026-11-21).

Synthetic pictures only: the factory benchmark is a private photo and never a fixture.
Subject tone range = 5th to 95th percentile of the prepared levels inside the subject.
Measured on 2026-12-22 (variable-width / one-width styles):
    gradient heart on white: before 0-1 / 0-123, after 28-242 / 0-240
    on black:                before 223-255 / 130-255, after 36-248 / 16-255
    on mid gray:             before 0-255 / 0-255, after 59-244 / 0-255
    full-frame photo-like:   56-231 / 1-253, byte-identical before and after
"""
import hashlib
import math

import pytest

from core import subject, tone_prep
from core.constant import autotone
from core.constant.image import GrayImage as ConstantImage
from core.image import GrayImage

SIZE = 128
HEART_SCALE = 4.0  # about a quarter of the frame, like a clip-art heart on a page
WHITE, BLACK, MID_GRAY = 255, 0, 128
SUBJECT_DARK, SUBJECT_SPAN = 20, 210
MIN_SUBJECT_RANGE = 150  # levels; the flattened heart had 1
MIN_ONE_WIDTH_RANGE = 200  # the one-width styles had about 125
# prepare() output for the photo-like picture, taken from the code before this change
PHOTO_VARIABLE_WIDTH_SHA = "60b54797d26fa35aff06d905e6a9b86117f4495a04e68108df34062cf66dd771"
PHOTO_ONE_WIDTH_SHA = "f059b077949888250e31fac26ff265ebb9eb2b1a8d49c2c8417ed4f0ee6ce242"


def inside_heart(x, y):
    u, v = (x / SIZE - 0.5) * HEART_SCALE, (0.45 - y / SIZE) * HEART_SCALE
    return (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0


def heart_on(ground):
    """A left-to-right gradient heart on a plain ground, and which pixels are the heart."""
    data, mask = bytearray(), []
    for y in range(SIZE):
        for x in range(SIZE):
            inside = inside_heart(x, y)
            mask.append(inside)
            data.append(round(SUBJECT_DARK + SUBJECT_SPAN * x / (SIZE - 1)) if inside else ground)
    return bytes(data), mask


def photo_like():
    """Smooth shapes, a slope and fine texture over the whole frame, so no border is plain."""
    data = bytearray()
    for y in range(SIZE):
        for x in range(SIZE):
            value = 128 + 60 * math.sin(x / 9.0) * math.cos(y / 13.0) + 40 * (x - y) / SIZE + 15 * math.sin((x + 2 * y) / 4.0)
            data.append(max(0, min(255, round(value))))
    return bytes(data)


def subject_range(data, mask):
    levels = sorted(value for value, inside in zip(data, mask) if inside)
    return levels[int(0.95 * len(levels)) - 1] - levels[int(0.05 * len(levels))]


@pytest.mark.parametrize("ground", [WHITE, BLACK, MID_GRAY])
def test_a_plain_ground_is_found(ground):
    data, _ = heart_on(ground)
    assert subject.plain_ground(data, SIZE, SIZE) == ground


def test_a_full_frame_picture_has_no_plain_ground():
    assert subject.plain_ground(photo_like(), SIZE, SIZE) is None


@pytest.mark.parametrize("ground", [WHITE, BLACK, MID_GRAY])
def test_the_subject_keeps_its_tone_range_on_a_plain_ground(ground):
    data, mask = heart_on(ground)
    prepared = tone_prep.prepare(GrayImage(SIZE, SIZE, data)).data
    assert subject_range(prepared, mask) >= MIN_SUBJECT_RANGE


@pytest.mark.parametrize("ground", [WHITE, BLACK, MID_GRAY])
def test_one_width_styles_keep_the_subject_range_too(ground):
    data, mask = heart_on(ground)
    prepared = autotone.prepare(ConstantImage(SIZE, SIZE, data)).data
    assert subject_range(prepared, mask) >= MIN_ONE_WIDTH_RANGE


def test_a_full_frame_picture_prepares_exactly_as_before():
    data = photo_like()
    assert hashlib.sha256(tone_prep.prepare(GrayImage(SIZE, SIZE, data)).data).hexdigest() == PHOTO_VARIABLE_WIDTH_SHA
    assert hashlib.sha256(autotone.prepare(ConstantImage(SIZE, SIZE, data)).data).hexdigest() == PHOTO_ONE_WIDTH_SHA


def test_a_speck_on_a_blank_page_is_measured_with_the_page():
    data = bytearray([WHITE]) * (SIZE * SIZE)
    data[SIZE * 64 + 64] = BLACK
    assert subject.subject_levels(bytes(data), SIZE, SIZE) == bytes(data)


def test_the_ground_still_gets_the_stretch():
    """Only the measurement leaves the ground out: a white page stays white."""
    data, mask = heart_on(WHITE)
    prepared = tone_prep.prepare(GrayImage(SIZE, SIZE, data)).data
    assert prepared[0] == WHITE and prepared[-1] == WHITE
