"""Finds the pixels automatic tone should measure: the subject, not a plain ground around it.

A gradient heart on a white page is mostly white page. Measured over every pixel, its
median is white and its range ends at white, so the stretch crushed the heart into one
dark blob. When the picture's border is one plain tone, that tone is taken for the
ground and left out of the measurement; the stretch itself still applies to every pixel.
"""
from __future__ import annotations

BORDER_SHARE = 0.02  # of the shorter side: the frame read to decide whether there is a plain ground
PLAIN_BORDER_SHARE = 0.9  # this much of the frame within the tolerance makes it a plain ground
GROUND_TOLERANCE = 12  # levels; covers JPEG noise and a faint vignette on a plain ground
MIN_SUBJECT_SHARE = 0.01  # fewer subject pixels than this is a blank page: measure everything


def _border(data: bytes, width: int, height: int) -> list:
    thickness = max(1, round(min(width, height) * BORDER_SHARE))
    rows = [data[y * width:(y + 1) * width] for y in range(height)]
    frame = []
    for y, row in enumerate(rows):
        if y < thickness or y >= height - thickness:
            frame.extend(row)
        else:
            frame.extend(row[:thickness])
            frame.extend(row[-thickness:])
    return frame


def plain_ground(data: bytes, width: int, height: int):
    """The ground's level when the border is one plain tone, else None."""
    frame = sorted(_border(data, width, height))
    level = frame[len(frame) // 2]
    near = sum(1 for value in frame if abs(value - level) <= GROUND_TOLERANCE)
    return level if near >= PLAIN_BORDER_SHARE * len(frame) else None


def subject_levels(data: bytes, width: int, height: int) -> bytes:
    """The levels to measure tone on: the subject's on a plain ground, every pixel's otherwise."""
    ground = plain_ground(data, width, height)
    if ground is None:
        return data
    subject = bytes(value for value in data if abs(value - ground) > GROUND_TOLERANCE)
    return subject if len(subject) >= MIN_SUBJECT_SHARE * len(data) else data
