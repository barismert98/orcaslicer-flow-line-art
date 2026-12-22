"""TSP line art: points placed by tone, joined into one self-avoiding line of constant width."""
from __future__ import annotations

from . import canvas, stipple, tour
from .art import ArtError, Line, Machine, Params
from .image import GrayImage

MAX_POINTS = 40000


def generate(params: Params, image: GrayImage | None, _machine: Machine, stop: stipple.Stop = stipple.never) -> Line:
    """The line, centered on the origin with y up."""
    if image is None:
        raise ArtError("Pick an image first.")
    dark, grid = canvas.darkness_grid(image, params)
    half = canvas.half_side(params)
    side = 2 * half
    closest = canvas.closest(params)
    wanted = stipple.estimate_points(dark, grid, side, closest)
    if wanted > MAX_POINTS:
        raise ArtError(f"This picture needs about {wanted} points. Use a smaller size or a larger detail spacing.")
    placed = canvas.keep_inside(stipple.place(dark, grid, side, closest, stop), half, params)
    points = tour.route(placed, side, params.line_width, stop)
    if len(points) < 2:
        raise ArtError("The picture is too light to draw. Raise the contrast, or turn Invert off.")
    return canvas.to_line(points, half, params)
